from __future__ import annotations

import logging
from typing import Any

from backend.agritwin.simulation.farm_engine import (
    FarmSimulationEngine,
)

from .command_handler import CommandHandler
from .telemetry_publisher import TelemetryPublisher


logger = logging.getLogger(__name__)


class SimulationAdapter:
    """
    Connects the simulation engine to MQTT communication.

    Responsibilities:
- Execute simulation steps.
- Process queued MQTT actuator commands.
- Publish command acknowledgements.
- Publish newly generated telemetry.
- Coordinate simulation reset with telemetry tracking.

    MQTT callbacks never modify the simulation directly.
    Commands are executed only from the simulation thread.
    """

    def __init__(
        self,
        engine: FarmSimulationEngine,
        publisher: TelemetryPublisher,
        command_handler: CommandHandler | None = None,
    ) -> None:

        self.engine = engine
        self.publisher = publisher
        self.command_handler = command_handler

        self._telemetry_cursor = 0
        self._last_event_id: str | None = None

    # =============================================================
    # Simulation integration
    # =============================================================

    def step(self, simulation: Any) -> None:
        """
        Execute queued commands, advance the simulation,
        and enqueue newly generated telemetry.

        Intended to be used as SimulationRuntime.step_callback.
        """

        simulation_time = getattr(
            simulation,
            "simulation_time",
            None,
        )

        self.process_pending_commands(
            simulation_time=simulation_time,
        )

        self.engine.step(simulation)

        self.publish_new_telemetry()

    def reset(self) -> None:
        """
        Reset the simulation engine and telemetry cursor.

        Intended to be used as SimulationRuntime.reset_callback.
        """

        self.engine.reset()

        self._telemetry_cursor = 0
        self._last_event_id = None

        logger.info("Simulation adapter reset completed.")

    # =============================================================
    # Command processing
    # =============================================================

    def process_pending_commands(
        self,
        simulation_time: Any,
    ) -> None:
        """
        Process commands queued by the MQTT network thread.

        All engine interactions happen here, on the simulation thread.
        """

        if self.command_handler is None:
            return

        while True:

            command = self.command_handler.get_next_command()

            if command is None:
                break

            try:

                self._execute_command(
                    command=command,
                    simulation_time=simulation_time,
                )

            except Exception:

                logger.exception(
                    "Unexpected error processing command %s.",
                    command.command_id,
                )

                self._publish_acknowledgement(
                    command=command,
                    status="REJECTED",
                    actual_value=None,
                    message="Internal error while processing command.",
                )

            finally:

                self.command_handler.command_completed()

    def _execute_command(
        self,
        command: Any,
        simulation_time: Any,
    ) -> None:
        """
        Validate command ownership and execute it through the engine.
        """

        actuator = self.engine.actuators_by_id.get(
            command.actuator_id
        )

        if actuator is None:

            self._publish_acknowledgement(
                command=command,
                status="REJECTED",
                actual_value=None,
                message="Unknown actuator ID.",
            )

            return

        zone_id = actuator.zone_id

        farm = self.engine.farm_by_zone.get(zone_id)
        greenhouse = self.engine.greenhouse_by_zone.get(zone_id)

        if (
            farm is None
            or greenhouse is None
            or zone_id != command.zone_id
            or farm.farm_id != command.farm_id
            or greenhouse.greenhouse_id != command.greenhouse_id
        ):

            self._publish_acknowledgement(
                command=command,
                status="REJECTED",
                actual_value=actuator.actual_value,
                message="Actuator does not belong to the specified location.",
            )

            logger.warning(
                "Command %s rejected because its MQTT location "
                "does not match actuator ownership.",
                command.command_id,
            )

            return

        try:
            result = self.engine.command_actuator(
                actuator_id=command.actuator_id,
                target_value=command.target_value,
                command_time=simulation_time,
            )

        except ValueError as exc:
            # Invalid actuator targets are expected command rejections.
            self._publish_acknowledgement(
                command=command,
                status="REJECTED",
                actual_value=actuator.actual_value,
                message=str(exc),
            )

            logger.warning(
                "Command %s rejected by actuator controller: %s",
                command.command_id,
                exc,
            )

            return

        status = (
            "ACCEPTED"
            if result.accepted
            else "REJECTED"
        )

        self._publish_acknowledgement(
            command=command,
            status=status,
            actual_value=result.actual_value,
            message=result.message,
        )

        logger.info(
            "Command %s: %s",
            command.command_id,
            status,
        )

    # =============================================================
    # Acknowledgements
    # =============================================================

    def _publish_acknowledgement(
        self,
        command: Any,
        status: str,
        actual_value: float | None,
        message: str,
    ) -> None:
        """
        Build and enqueue an actuator command acknowledgement.

        ACCEPTED means the target was accepted by the controller.
        It does not mean the actuator has reached that target.
        """

        topic = self.publisher.topic_builder.actuator_ack(
            farm_id=command.farm_id,
            greenhouse_id=command.greenhouse_id,
            zone_id=command.zone_id,
            actuator_id=command.actuator_id,
        )

        payload = {
            "command_id": command.command_id,
            "actuator_id": command.actuator_id,
            "status": status,
            "target_value": command.target_value,
            "actual_value": actual_value,
            "message": message,
        }

        queued = self.publisher.publish_json(
            topic=topic,
            payload=payload,
        )

        if not queued:

            logger.error(
                "Could not enqueue acknowledgement for command %s.",
                command.command_id,
            )

    # =============================================================
    # Incremental telemetry
    # =============================================================

    def publish_new_telemetry(self) -> None:
        """
        Publish only records generated since the previous call.

        Detects telemetry clearing, including cases where new
        records have already been generated after a clear.
        """

        records = self.engine.telemetry.get_json_records()

        if not records:

            self._telemetry_cursor = 0
            self._last_event_id = None

            return

        # Detect a telemetry reset or clear.
        if self._telemetry_cursor > 0:

            if len(records) < self._telemetry_cursor:

                self._telemetry_cursor = 0
                self._last_event_id = None

            elif self._last_event_id is not None:

                previous_record = records[
                    self._telemetry_cursor - 1
                ]

                if (
                    previous_record.get("event_id")
                    != self._last_event_id
                ):

                    self._telemetry_cursor = 0
                    self._last_event_id = None

        new_records = records[self._telemetry_cursor:]

        if not new_records:
            return

        # Records are attempted once.
        # Queue overflow is tracked by TelemetryPublisher.
        self._telemetry_cursor = len(records)

        self._last_event_id = records[-1].get("event_id")

        self.publisher.publish_records(new_records)

        logger.debug(
            "Processed %s new telemetry records.",
            len(new_records),
        )