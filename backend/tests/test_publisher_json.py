import json
import time
import unittest

from backend.agritwin.communication.telemetry_publisher import (
    TelemetryPublisher,
)


class FakeMQTTClient:

    def __init__(self):
        self.is_connected = True
        self.published_messages = []

    def publish(
        self,
        topic,
        payload,
        qos=1,
        retain=False,
    ):
        self.published_messages.append({
            "topic": topic,
            "payload": payload,
            "qos": qos,
            "retain": retain,
        })


class TestPublisherJSON(unittest.TestCase):

    def setUp(self):
        self.client = FakeMQTTClient()

        self.publisher = TelemetryPublisher(
            mqtt_client=self.client,
            topic_builder=None,
            queue_max_size=10,
            qos=1,
        )

    def tearDown(self):
        self.publisher.stop(timeout=2)

    def test_json_message_is_queued(self):
        print("\n[TEST] JSON message enqueue")

        payload = {
            "command_id": "CMD_000001",
            "status": "ACCEPTED",
            "target_value": 75.0,
        }

        result = self.publisher.publish_json(
            topic="agritwin/v1/test/ack",
            payload=payload,
        )

        self.assertTrue(result)

        stats = self.publisher.get_statistics()

        self.assertEqual(stats["enqueued"], 1)
        self.assertEqual(stats["queue_size"], 1)

        print("PASS: JSON message queued.")

    def test_json_message_is_published(self):
        print("\n[TEST] Background JSON publishing")

        self.publisher.start()

        payload = {
            "command_id": "CMD_000002",
            "status": "ACCEPTED",
            "actual_value": 0.0,
        }

        result = self.publisher.publish_json(
            topic="agritwin/v1/test/ack",
            payload=payload,
        )

        self.assertTrue(result)

        deadline = time.time() + 3

        while time.time() < deadline:
            if self.client.published_messages:
                break
            time.sleep(0.05)

        self.assertEqual(
            len(self.client.published_messages),
            1,
        )

        message = self.client.published_messages[0]

        self.assertEqual(
            message["topic"],
            "agritwin/v1/test/ack",
        )

        received_payload = json.loads(message["payload"])

        self.assertEqual(
            received_payload["command_id"],
            "CMD_000002",
        )

        self.assertEqual(
            received_payload["status"],
            "ACCEPTED",
        )

        self.assertFalse(message["retain"])

        print("PASS: JSON message published.")

    def test_invalid_payload_is_rejected(self):
        print("\n[TEST] Invalid JSON payload")

        result = self.publisher.publish_json(
            topic="agritwin/v1/test/ack",
            payload={"value": float("nan")},
        )

        self.assertFalse(result)

        stats = self.publisher.get_statistics()

        self.assertEqual(stats["failed"], 1)
        self.assertEqual(stats["queue_size"], 0)

        print("PASS: Invalid JSON payload rejected.")

    def test_queue_overflow(self):
        print("\n[TEST] JSON queue overflow")

        publisher = TelemetryPublisher(
            mqtt_client=self.client,
            topic_builder=None,
            queue_max_size=1,
        )

        try:
            first = publisher.publish_json(
                "agritwin/v1/test/ack",
                {"command_id": "CMD_1"},
            )

            second = publisher.publish_json(
                "agritwin/v1/test/ack",
                {"command_id": "CMD_2"},
            )

            self.assertTrue(first)
            self.assertFalse(second)

            stats = publisher.get_statistics()

            self.assertEqual(stats["enqueued"], 1)
            self.assertEqual(stats["dropped"], 1)

            print("PASS: Queue overflow handled.")

        finally:
            publisher.stop(timeout=1)


if __name__ == "__main__":
    unittest.main(verbosity=2)