from __future__ import annotations

import json
import logging
import queue
import threading
from dataclasses import dataclass
from typing import Any

from .mqtt_client import MQTTClient
from .topics import TopicBuilder



logger = logging.getLogger(__name__)


@dataclass
class PublisherStatistics:
    enqueued: int = 0
    submitted: int = 0
    dropped: int = 0
    unsupported: int = 0
    failed: int = 0


@dataclass
class QueuedMessage:
    topic: str
    payload: str


class TelemetryPublisher:
    """
      Publishes AgriTwin outgoing messages through MQTT.

    Responsibilities:
    - Route telemetry records to their corresponding MQTT topics.
    - Serialize telemetry records into JSON.
    - Accept generic JSON messages such as command acknowledgements.
    - Buffer outgoing messages in a bounded queue.
    - Publish asynchronously using a background worker.
    - Track publishing statistics.

    This class does not interact with the simulation engine.
    """

    def __init__(
        self,
        mqtt_client: MQTTClient,
        topic_builder: TopicBuilder,
        queue_max_size: int = 1000,
        qos: int = 1,
    ) -> None:

        if queue_max_size <= 0:
            raise ValueError("queue_max_size must be positive.")

        if qos not in (0, 1, 2):
            raise ValueError("QoS must be 0, 1 or 2.")

        self.mqtt_client = mqtt_client
        self.topic_builder = topic_builder

        self.qos = qos

        self._queue: queue.Queue[QueuedMessage] = queue.Queue(
            maxsize=queue_max_size
        )

        self._stop_event = threading.Event()
        self._worker: threading.Thread | None = None

        self._statistics = PublisherStatistics()
        self._statistics_lock = threading.Lock()

    # =============================================================
    # Lifecycle
    # =============================================================

    @property
    def is_running(self) -> bool:
        return (
            self._worker is not None
            and self._worker.is_alive()
        )

    def start(self) -> None:
        """
        Start the background publishing worker.
        """

        if self.is_running:
            logger.info("Telemetry publisher is already running.")
            return

        if self._stop_event.is_set():
            raise RuntimeError(
                "Publisher has been stopped and cannot be restarted."
            )

        self._worker = threading.Thread(
            target=self._publish_loop,
            name="agritwin-telemetry-publisher",
            daemon=True,
        )

        self._worker.start()

        logger.info("Telemetry publisher started.")

    def stop(self, timeout: float = 5.0) -> None:
        """
        Stop the worker.

        The worker gets an opportunity to process queued messages
        before the timeout. Remaining messages are counted as dropped.
        """

        if timeout < 0:
            raise ValueError("timeout cannot be negative.")

        self._stop_event.set()

        if self._worker is not None:
            self._worker.join(timeout=timeout)

        if self._worker is not None and self._worker.is_alive():

            logger.warning(
                "Telemetry publisher did not stop within %.1f seconds.",
                timeout,
            )

            return

        discarded = 0

        while True:
            try:
                self._queue.get_nowait()
                self._queue.task_done()
                discarded += 1

            except queue.Empty:
                break

        if discarded:
            self._increment("dropped", discarded)

            logger.warning(
                "Discarded %s queued telemetry messages during shutdown.",
                discarded,
            )

        logger.info("Telemetry publisher stopped.")

    # =============================================================
    # Statistics
    # =============================================================

    def _increment(
        self,
        counter: str,
        amount: int = 1,
    ) -> None:

        with self._statistics_lock:
            current = getattr(self._statistics, counter)
            setattr(self._statistics, counter, current + amount)

    def get_statistics(self) -> dict[str, int]:

        with self._statistics_lock:
            return {
                "enqueued": self._statistics.enqueued,
                "submitted": self._statistics.submitted,
                "dropped": self._statistics.dropped,
                "unsupported": self._statistics.unsupported,
                "failed": self._statistics.failed,
                "queue_size": self._queue.qsize(),
            }

    # =============================================================
    # Topic routing
    # =============================================================

    def _resolve_topic(
        self,
        record: dict[str, Any],
    ) -> str | None:

        event_type = record.get("event_type")

        if isinstance(event_type, dict):
            event_type = event_type.get("value")

        farm_id = record.get("farm_id")
        greenhouse_id = record.get("greenhouse_id")
        zone_id = record.get("zone_id")
        device_id = record.get("device_id")

        if not farm_id or not greenhouse_id:
            raise ValueError(
                "Telemetry record is missing farm_id or greenhouse_id."
            )

        if event_type == "SENSOR_READING":

            if not zone_id or not device_id:
                raise ValueError(
                    "Sensor telemetry requires zone_id and device_id."
                )

            return self.topic_builder.sensor_telemetry(
                farm_id=farm_id,
                greenhouse_id=greenhouse_id,
                zone_id=zone_id,
                sensor_id=device_id,
            )

        if event_type == "ACTUATOR_STATE":

            if not zone_id or not device_id:
                raise ValueError(
                    "Actuator telemetry requires zone_id and device_id."
                )

            return self.topic_builder.actuator_state(
                farm_id=farm_id,
                greenhouse_id=greenhouse_id,
                zone_id=zone_id,
                actuator_id=device_id,
            )

        if event_type == "FAULT_EVENT":

            if not zone_id:
                raise ValueError(
                    "Fault telemetry requires zone_id."
                )

            return self.topic_builder.zone_faults(
                farm_id=farm_id,
                greenhouse_id=greenhouse_id,
                zone_id=zone_id,
            )

        if event_type == "SIMULATION_EVENT":

            return self.topic_builder.farm_events(
                farm_id=farm_id,
            )

        return None
        # =============================================================
    # Enqueue generic JSON messages
    # =============================================================

    def publish_json(
        self,
        topic: str,
        payload: dict[str, Any],
    ) -> bool:
        """
        Enqueue a JSON message for asynchronous MQTT publishing.

        Used for messages such as command acknowledgements.

        This method never waits for MQTT delivery.

        Returns:
            True if the message was successfully queued.
            False if the queue is full or the message is invalid.
        """

        try:
            if not isinstance(topic, str) or not topic.strip():
                raise ValueError("MQTT topic must be a non-empty string.")

            if not isinstance(payload, dict):
                raise ValueError("JSON payload must be a dictionary.")

            serialized_payload = json.dumps(
                payload,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            )

            message = QueuedMessage(
                topic=topic,
                payload=serialized_payload,
            )

            self._queue.put_nowait(message)
            self._increment("enqueued")

            return True

        except queue.Full:

            self._increment("dropped")

            logger.warning(
                "MQTT queue is full. Dropping outgoing message: %s",
                topic,
            )

            return False

        except (TypeError, ValueError):

            self._increment("failed")

            logger.exception(
                "Invalid outgoing JSON message: %s",
                topic,
            )

            return False

    # =============================================================
    # Enqueue telemetry
    # =============================================================

    def publish_records(
        self,
        records: list[dict[str, Any]],
    ) -> None:
        """
        Add telemetry records to the outgoing queue.

        This method does not wait for MQTT delivery.
        """

        for record in records:

            try:

                topic = self._resolve_topic(record)

                if topic is None:

                    self._increment("unsupported")

                    logger.warning(
                        "Unsupported telemetry event type: %s",
                        record.get("event_type"),
                    )

                    continue

                payload = json.dumps(
                    record,
                    ensure_ascii=False,
                    separators=(",", ":"),
                )

                message = QueuedMessage(
                    topic=topic,
                    payload=payload,
                )

                self._queue.put_nowait(message)

                self._increment("enqueued")

            except queue.Full:

                self._increment("dropped")

                logger.warning(
                    "Telemetry queue is full. Dropping newest message."
                )

            except Exception:

                self._increment("failed")

                logger.exception(
                    "Failed to enqueue telemetry record."
                )

    # =============================================================
    # Background publisher
    # =============================================================

    def _publish_loop(self) -> None:
        """
        Publish queued messages while the MQTT connection is available.

        The simulation thread never waits for broker availability.
        """

        while (
            not self._stop_event.is_set()
            or not self._queue.empty()
        ):

            if not self.mqtt_client.is_connected:

                if self._stop_event.wait(timeout=0.5):
                    break

                continue

            try:

                message = self._queue.get(timeout=0.5)

            except queue.Empty:
                continue

            try:

                if not self.mqtt_client.is_connected:
                    raise ConnectionError(
                        "MQTT disconnected before publishing."
                    )

                self.mqtt_client.publish(
                    topic=message.topic,
                    payload=message.payload,
                    qos=self.qos,
                    retain=False,
                )

                self._increment("submitted")

            except ConnectionError:

                # Preserve the message when the broker disconnects.
                try:
                    self._queue.put_nowait(message)

                except queue.Full:

                    self._increment("dropped")

                    logger.warning(
                        "Could not restore telemetry message "
                        "after disconnection. Queue is full."
                    )

                # Avoid repeatedly retrying during a disconnection.
                if self._stop_event.wait(timeout=0.5):
                    break

            except Exception:

                self._increment("failed")

                logger.exception(
                    "Failed to submit MQTT telemetry message: %s",
                    message.topic,
                )

            finally:
                self._queue.task_done()