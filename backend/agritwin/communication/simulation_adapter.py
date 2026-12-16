from __future__ import annotations

import logging
from typing import Any

from backend.agritwin.simulation.farm_engine import (
    FarmSimulationEngine,
)

from .telemetry_publisher import TelemetryPublisher


logger = logging.getLogger(__name__)


class SimulationAdapter:
    """
    Connects FarmSimulationEngine telemetry to MQTT publishing.

    The adapter does not modify simulation physics, device behavior,
    fault management or runtime scheduling.
    """

    def __init__(
        self,
        engine: FarmSimulationEngine,
        publisher: TelemetryPublisher,
    ) -> None:

        self.engine = engine
        self.publisher = publisher

        self._telemetry_cursor = 0
        self._last_event_id: str | None = None

    # =============================================================
    # Simulation integration
    # =============================================================

    def step(self, simulation: Any) -> None:
        """
        Execute one engine step and enqueue newly generated telemetry.

        Intended to be used as SimulationRuntime.step_callback.
        """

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

        logger.info(
            "Simulation adapter reset completed."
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

                if previous_record.get("event_id") != self._last_event_id:

                    self._telemetry_cursor = 0
                    self._last_event_id = None

        new_records = records[self._telemetry_cursor:]

        if not new_records:
            return

        # Advance the cursor before enqueueing.
        # Records are attempted once; queue overflow is counted
        # by the publisher rather than causing repeated attempts.
        self._telemetry_cursor = len(records)

        self._last_event_id = records[-1].get("event_id")

        self.publisher.publish_records(new_records)

        logger.debug(
            "Processed %s new telemetry records.",
            len(new_records),
        )