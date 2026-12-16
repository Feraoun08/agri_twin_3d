from __future__ import annotations

import json
import logging
import math
import queue
import threading

from collections import deque
from dataclasses import dataclass
from typing import Any

from .topics import TopicBuilder


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ActuatorCommand:
    """
    Validated command received through MQTT.

    This object is transferred to the simulation thread.
    """

    command_id: str
    farm_id: str
    greenhouse_id: str
    zone_id: str
    actuator_id: str
    target_value: float


@dataclass
class CommandHandlerStatistics:
    received: int = 0
    accepted: int = 0
    rejected: int = 0
    duplicates: int = 0
    queue_full: int = 0


class CommandHandler:
    """
    Receives and validates MQTT actuator commands.

    Responsibilities:
    - Parse incoming MQTT messages.
    - Validate the command topic.
    - Validate the JSON payload.
    - Detect duplicate command IDs.
    - Place valid commands in a bounded queue.

    Important:
    This class never calls the simulation engine.

    Commands are executed later by SimulationAdapter,
    on the simulation thread.
    """

    def __init__(
        self,
        topic_builder: TopicBuilder,
        queue_max_size: int = 1000,
        deduplication_limit: int = 10000,
    ) -> None:

        if queue_max_size <= 0:
            raise ValueError("queue_max_size must be positive.")

        if deduplication_limit <= 0:
            raise ValueError(
                "deduplication_limit must be positive."
            )

        self.topic_builder = topic_builder

        self._queue: queue.Queue[ActuatorCommand] = queue.Queue(
            maxsize=queue_max_size
        )

        self._deduplication_limit = deduplication_limit

        self._processed_ids: set[str] = set()
        self._processed_order: deque[str] = deque()

        self._lock = threading.Lock()

        self._statistics = CommandHandlerStatistics()

    # =============================================================
    # MQTT subscription
    # =============================================================

    @property
    def subscription_topic(self) -> str:
        """
        Wildcard subscription for actuator commands.

        Example:
        agritwin/v1/farms/+/greenhouses/+/zones/+/actuators/+/command
        """

        return (
            f"{self.topic_builder.root}"
            "/farms/+/greenhouses/+/zones/+/actuators/+/command"
        )

    # =============================================================
    # Statistics
    # =============================================================

    def get_statistics(self) -> dict[str, int]:

        with self._lock:

            return {
                "received": self._statistics.received,
                "accepted": self._statistics.accepted,
                "rejected": self._statistics.rejected,
                "duplicates": self._statistics.duplicates,
                "queue_full": self._statistics.queue_full,
                "queue_size": self._queue.qsize(),
                "deduplication_cache_size": len(
                    self._processed_ids
                ),
            }

    # =============================================================
    # Topic validation
    # =============================================================

    def _parse_topic(
        self,
        topic: str,
    ) -> tuple[str, str, str, str]:

        parts = topic.split("/")

        expected_prefix = [
            self.topic_builder.config.prefix,
            self.topic_builder.config.version,
            "farms",
        ]

        if parts[:3] != expected_prefix:
            raise ValueError("Invalid MQTT command topic prefix.")

        if len(parts) != 11:
            raise ValueError("Invalid MQTT command topic structure.")

        if parts[4] != "greenhouses":
            raise ValueError("Invalid greenhouse topic segment.")

        if parts[6] != "zones":
            raise ValueError("Invalid zone topic segment.")

        if parts[8] != "actuators":
            raise ValueError("Invalid actuator topic segment.")

        if parts[10] != "command":
            raise ValueError("Invalid command topic suffix.")

        farm_id = parts[3]
        greenhouse_id = parts[5]
        zone_id = parts[7]
        actuator_id = parts[9]

        # Validate individual topic components.
        self.topic_builder._id(farm_id, "farm_id")
        self.topic_builder._id(greenhouse_id, "greenhouse_id")
        self.topic_builder._id(zone_id, "zone_id")
        self.topic_builder._id(actuator_id, "actuator_id")

        return (
            farm_id,
            greenhouse_id,
            zone_id,
            actuator_id,
        )

    # =============================================================
    # Payload validation
    # =============================================================

    @staticmethod
    def _validate_payload(
        payload: bytes,
        topic_actuator_id: str,
    ) -> tuple[str, float]:

        try:

            data: Any = json.loads(payload.decode("utf-8"))

        except (UnicodeDecodeError, json.JSONDecodeError) as exc:

            raise ValueError(
                "Command payload must contain valid UTF-8 JSON."
            ) from exc

        if not isinstance(data, dict):
            raise ValueError("Command payload must be a JSON object.")

        required_fields = {
            "command_id",
            "actuator_id",
            "target_value",
        }

        if set(data.keys()) != required_fields:

            raise ValueError(
                "Command payload must contain exactly: "
                "command_id, actuator_id and target_value."
            )

        command_id = data["command_id"]

        if (
            not isinstance(command_id, str)
            or not command_id.strip()
            or len(command_id) > 128
        ):

            raise ValueError(
                "command_id must be a non-empty string "
                "of at most 128 characters."
            )

        actuator_id = data["actuator_id"]

        if (
            not isinstance(actuator_id, str)
            or not actuator_id.strip()
        ):

            raise ValueError(
                "actuator_id must be a non-empty string."
            )

        if actuator_id != topic_actuator_id:

            raise ValueError(
                "Payload actuator_id does not match MQTT topic."
            )

        target_value = data["target_value"]

        if isinstance(target_value, bool):
            raise ValueError("target_value must be numeric.")

        try:
            target_value = float(target_value)

        except (TypeError, ValueError) as exc:

            raise ValueError(
                "target_value must be numeric."
            ) from exc

        if not math.isfinite(target_value):

            raise ValueError(
                "target_value must be finite."
            )

        return command_id.strip(), target_value

    # =============================================================
    # Duplicate detection
    # =============================================================

    def _remember_command(self, command_id: str) -> None:

        self._processed_ids.add(command_id)
        self._processed_order.append(command_id)

        while len(self._processed_order) > self._deduplication_limit:

            expired_id = self._processed_order.popleft()

            self._processed_ids.discard(expired_id)

    # =============================================================
    # Incoming MQTT callback
    # =============================================================

    def handle_message(
        self,
        topic: str,
        payload: bytes,
    ) -> None:
        """
        Process an incoming MQTT message.

        This method runs on the Paho network thread.

        It performs validation and queue insertion only.
        It never accesses the simulation engine.
        """

        with self._lock:
            self._statistics.received += 1

        try:

            (
                farm_id,
                greenhouse_id,
                zone_id,
                actuator_id,
            ) = self._parse_topic(topic)

            command_id, target_value = self._validate_payload(
                payload,
                topic_actuator_id=actuator_id,
            )

        except (ValueError, TypeError) as exc:

            with self._lock:
                self._statistics.rejected += 1

            logger.warning(
                "Rejected MQTT command: %s",
                exc,
            )

            return

        command = ActuatorCommand(
            command_id=command_id,
            farm_id=farm_id,
            greenhouse_id=greenhouse_id,
            zone_id=zone_id,
            actuator_id=actuator_id,
            target_value=target_value,
        )

        with self._lock:

            if command_id in self._processed_ids:

                self._statistics.duplicates += 1

                logger.warning(
                    "Duplicate MQTT command ignored: %s",
                    command_id,
                )

                return

            try:

                self._queue.put_nowait(command)

            except queue.Full:

                self._statistics.queue_full += 1
                self._statistics.rejected += 1

                logger.warning(
                    "Command queue is full. Command rejected: %s",
                    command_id,
                )

                return

            self._remember_command(command_id)

            self._statistics.accepted += 1

        logger.info(
            "Command queued: %s -> %s = %.2f",
            command_id,
            actuator_id,
            target_value,
        )

    # =============================================================
    # Simulation-thread interface
    # =============================================================

    def get_next_command(
        self,
    ) -> ActuatorCommand | None:
        """
        Retrieve one command without blocking.
        """

        try:
            return self._queue.get_nowait()

        except queue.Empty:
            return None

    def command_completed(self) -> None:
        """
        Mark a dequeued command as completed.

        Must be called after simulation-thread processing.
        """

        self._queue.task_done()