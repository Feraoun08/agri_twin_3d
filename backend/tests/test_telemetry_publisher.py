import json
import time
import unittest
from backend.agritwin.communication.mqtt_config import TopicConfig

from backend.agritwin.communication.telemetry_publisher import (
    TelemetryPublisher,
)
from backend.agritwin.communication.topics import TopicBuilder


class FakeMQTTClient:

    def __init__(self, connected=True):
        self.is_connected = connected
        self.messages = []

    def publish(self, topic, payload, qos=1, retain=False):
        if not self.is_connected:
            raise ConnectionError("Disconnected")

        self.messages.append({
            "topic": topic,
            "payload": payload,
            "qos": qos,
            "retain": retain,
        })


def make_record(event_type, **overrides):

    record = {
        "schema_version": "1.0",
        "event_id": "test-event-001",
        "simulation_id": "SIM_AGRITWIN_001",
        "simulation_time": "2026-01-01T06:01:00+00:00",
        "emitted_at": "2026-01-01T06:01:00+00:00",
        "step": 1,
        "source": "SIMULATOR",
        "farm_id": "FARM_01",
        "greenhouse_id": "GH_01",
        "zone_id": "GH01_ZONE_01",
        "device_id": "SENSOR_T01",
        "event_type": event_type,
        "payload": {
            "value": 22.5,
            "unit": "°C",
        },
    }

    record.update(overrides)

    return record


class TestTelemetryPublisher(unittest.TestCase):

    def setUp(self):

        self.client = FakeMQTTClient()
        self.topics = TopicBuilder(
    config=TopicConfig(
        prefix="agritwin",
        version="v1",
    )
)



        self.publisher = TelemetryPublisher(
            mqtt_client=self.client,
            topic_builder=self.topics,
            queue_max_size=10,
            qos=1,
        )

    def tearDown(self):
        self.publisher.stop(timeout=0.1)

    # ---------------------------------------------------------
    # Topic routing
    # ---------------------------------------------------------

    def test_sensor_routing(self):

        record = make_record("SENSOR_READING")

        topic = self.publisher._resolve_topic(record)

        self.assertEqual(
            topic,
            "agritwin/v1/farms/FARM_01/greenhouses/GH_01/"
            "zones/GH01_ZONE_01/sensors/SENSOR_T01/telemetry",
        )

    def test_actuator_routing(self):

        record = make_record(
            "ACTUATOR_STATE",
            device_id="ACTUATOR_WINDOW_01",
        )

        topic = self.publisher._resolve_topic(record)

        self.assertTrue(topic.endswith(
            "/actuators/ACTUATOR_WINDOW_01/state"
        ))

    def test_fault_routing(self):

        record = make_record(
            "FAULT_EVENT",
            device_id="SENSOR_T01",
        )

        topic = self.publisher._resolve_topic(record)

        self.assertTrue(topic.endswith(
            "/zones/GH01_ZONE_01/faults"
        ))

    def test_simulation_routing(self):

        record = make_record(
            "SIMULATION_EVENT",
            zone_id=None,
            device_id=None,
        )

        topic = self.publisher._resolve_topic(record)

        self.assertEqual(
            topic,
            "agritwin/v1/farms/FARM_01/events",
        )

    # ---------------------------------------------------------
    # Serialization and queue
    # ---------------------------------------------------------

    def test_payload_preserves_telemetry_schema(self):

        record = make_record("SENSOR_READING")

        self.publisher.publish_records([record])

        message = self.publisher._queue.get_nowait()

        payload = json.loads(message.payload)

        self.assertEqual(payload["schema_version"], "1.0")
        self.assertEqual(payload["event_id"], "test-event-001")
        self.assertEqual(payload["event_type"], "SENSOR_READING")
        self.assertEqual(payload["source"], "SIMULATOR")
        self.assertEqual(payload["step"], 1)

        self.publisher._queue.task_done()

    def test_queue_overflow(self):

        publisher = TelemetryPublisher(
            mqtt_client=self.client,
            topic_builder=self.topics,
            queue_max_size=1,
        )

        try:

            records = [
                make_record(
                    "SENSOR_READING",
                    event_id=f"event-{index}",
                )
                for index in range(2)
            ]

            publisher.publish_records(records)

            stats = publisher.get_statistics()

            self.assertEqual(stats["enqueued"], 1)
            self.assertEqual(stats["dropped"], 1)
            self.assertEqual(stats["queue_size"], 1)

        finally:
            publisher.stop()

    def test_unsupported_event(self):

        record = make_record("UNKNOWN_EVENT")

        self.publisher.publish_records([record])

        stats = self.publisher.get_statistics()

        self.assertEqual(stats["unsupported"], 1)
        self.assertEqual(stats["enqueued"], 0)

    # ---------------------------------------------------------
    # Background publishing
    # ---------------------------------------------------------

    def test_background_publishing(self):

        self.publisher.start()

        self.publisher.publish_records([
            make_record("SENSOR_READING")
        ])

        deadline = time.monotonic() + 3

        while time.monotonic() < deadline:

            if self.client.messages:
                break

            time.sleep(0.05)

        self.assertEqual(len(self.client.messages), 1)

        message = self.client.messages[0]

        self.assertEqual(message["qos"], 1)
        self.assertFalse(message["retain"])

        stats = self.publisher.get_statistics()

        self.assertEqual(stats["submitted"], 1)

    def test_messages_buffered_while_disconnected(self):

        self.client.is_connected = False

        self.publisher.start()

        self.publisher.publish_records([
            make_record("SENSOR_READING")
        ])

        time.sleep(0.7)

        self.assertEqual(len(self.client.messages), 0)

        stats = self.publisher.get_statistics()

        self.assertEqual(stats["enqueued"], 1)
        self.assertEqual(stats["submitted"], 0)
        self.assertEqual(stats["queue_size"], 1)

        # Simulate broker recovery.
        self.client.is_connected = True

        deadline = time.monotonic() + 3

        while time.monotonic() < deadline:

            if self.client.messages:
                break

            time.sleep(0.05)

        self.assertEqual(len(self.client.messages), 1)

        stats = self.publisher.get_statistics()

        self.assertEqual(stats["submitted"], 1)

    def test_publisher_statistics(self):

        self.publisher.publish_records([
            make_record("SENSOR_READING")
        ])

        stats = self.publisher.get_statistics()

        self.assertEqual(stats["enqueued"], 1)
        self.assertEqual(stats["submitted"], 0)
        self.assertEqual(stats["dropped"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)