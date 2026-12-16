import json
import unittest

from backend.agritwin.communication.command_handler import CommandHandler
from backend.agritwin.communication.mqtt_config import TopicConfig
from backend.agritwin.communication.topics import TopicBuilder


class TestCommandHandler(unittest.TestCase):

    def setUp(self):
        self.topics = TopicBuilder(
            config=TopicConfig(
                prefix="agritwin",
                version="v1",
            )
        )

        self.handler = CommandHandler(
            topic_builder=self.topics,
            queue_max_size=10,
            deduplication_limit=100,
        )

        self.topic = self.topics.actuator_command(
            farm_id="FARM_01",
            greenhouse_id="GH_01",
            zone_id="ZONE_01",
            actuator_id="GH_01_ZONE_01_WINDOW",
        )

        self.payload = {
            "command_id": "CMD_000001",
            "actuator_id": "GH_01_ZONE_01_WINDOW",
            "target_value": 75.0,
        }

    def send_command(self, payload=None, topic=None):
        if payload is None:
            payload = self.payload

        if topic is None:
            topic = self.topic

        return self.handler.handle_message(
            topic,
            json.dumps(payload).encode("utf-8"),
        )

    def test_valid_command_is_queued(self):
        print("\n[TEST] Valid command")

        self.send_command()

        command = self.handler.get_next_command()

        self.assertIsNotNone(command)
        self.assertEqual(command.command_id, "CMD_000001")
        self.assertEqual(command.farm_id, "FARM_01")
        self.assertEqual(command.greenhouse_id, "GH_01")
        self.assertEqual(command.zone_id, "ZONE_01")
        self.assertEqual(
            command.actuator_id,
            "GH_01_ZONE_01_WINDOW",
        )
        self.assertEqual(command.target_value, 75.0)

        self.handler.command_completed()

        print("PASS: Valid command received and queued.")

    def test_invalid_json_is_rejected(self):
        print("\n[TEST] Invalid JSON")

        self.handler.handle_message(
            self.topic,
            b"{invalid json",
        )

        self.assertIsNone(self.handler.get_next_command())

        stats = self.handler.get_statistics()
        self.assertEqual(stats["rejected"], 1)

        print("PASS: Invalid JSON rejected.")

    def test_missing_payload_field_is_rejected(self):
        print("\n[TEST] Missing payload field")

        invalid_payload = {
            "command_id": "CMD_000002",
            "actuator_id": "GH_01_ZONE_01_WINDOW",
        }

        self.send_command(payload=invalid_payload)

        self.assertIsNone(self.handler.get_next_command())

        stats = self.handler.get_statistics()
        self.assertEqual(stats["rejected"], 1)

        print("PASS: Incomplete command rejected.")

    def test_topic_payload_actuator_mismatch_is_rejected(self):
        print("\n[TEST] Topic/payload actuator mismatch")

        invalid_payload = {
            "command_id": "CMD_000003",
            "actuator_id": "GH_01_ZONE_01_FAN",
            "target_value": 50.0,
        }

        self.send_command(payload=invalid_payload)

        self.assertIsNone(self.handler.get_next_command())

        stats = self.handler.get_statistics()
        self.assertEqual(stats["rejected"], 1)

        print("PASS: Actuator mismatch rejected.")

    def test_non_finite_target_is_rejected(self):
        print("\n[TEST] Non-finite target")

        invalid_payload = {
            "command_id": "CMD_000004",
            "actuator_id": "GH_01_ZONE_01_WINDOW",
            "target_value": float("nan"),
        }

        self.send_command(payload=invalid_payload)

        self.assertIsNone(self.handler.get_next_command())

        stats = self.handler.get_statistics()
        self.assertEqual(stats["rejected"], 1)

        print("PASS: Non-finite target rejected.")

    def test_duplicate_command_id_is_ignored(self):
        print("\n[TEST] Duplicate command")

        self.send_command()
        self.send_command()

        command = self.handler.get_next_command()

        self.assertIsNotNone(command)
        self.assertEqual(command.command_id, "CMD_000001")

        self.handler.command_completed()

        self.assertIsNone(self.handler.get_next_command())

        stats = self.handler.get_statistics()

        self.assertEqual(stats["accepted"], 1)
        self.assertEqual(stats["duplicates"], 1)

        print("PASS: Duplicate command ignored.")

    def test_queue_overflow_is_handled(self):
        print("\n[TEST] Queue overflow")

        handler = CommandHandler(
            topic_builder=self.topics,
            queue_max_size=1,
            deduplication_limit=100,
        )

        second_payload = {
            "command_id": "CMD_000002",
            "actuator_id": "GH_01_ZONE_01_WINDOW",
            "target_value": 50.0,
        }

        handler.handle_message(
            self.topic,
            json.dumps(self.payload).encode("utf-8"),
        )

        handler.handle_message(
            self.topic,
            json.dumps(second_payload).encode("utf-8"),
        )

        command = handler.get_next_command()

        self.assertIsNotNone(command)
        self.assertEqual(command.command_id, "CMD_000001")

        handler.command_completed()

        stats = handler.get_statistics()

        self.assertEqual(stats["accepted"], 1)
        self.assertEqual(stats["queue_full"], 1)
        self.assertEqual(stats["rejected"], 1)

        print("PASS: Queue overflow handled without blocking.")

    def test_invalid_topic_is_rejected(self):
        print("\n[TEST] Invalid MQTT topic")

        invalid_topic = "agritwin/v1/invalid/topic"

        self.handler.handle_message(
            invalid_topic,
            json.dumps(self.payload).encode("utf-8"),
        )

        self.assertIsNone(self.handler.get_next_command())

        stats = self.handler.get_statistics()
        self.assertEqual(stats["rejected"], 1)

        print("PASS: Invalid MQTT topic rejected.")


if __name__ == "__main__":
    unittest.main(verbosity=2)