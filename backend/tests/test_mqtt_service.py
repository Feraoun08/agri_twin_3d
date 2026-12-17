import json
import unittest
from unittest.mock import Mock, patch, call

from backend.agritwin.communication.mqtt_service import (
    MQTTCommunicationService,
)


class TestMQTTCommunicationService(unittest.TestCase):

    def setUp(self):
        self.engine = Mock()

        self.mqtt_client = Mock()
        self.mqtt_client.is_connected = True

        self.publisher = Mock()

        self.patches = [
            patch(
                "backend.agritwin.communication.mqtt_service.MQTTClient",
                return_value=self.mqtt_client,
            ),
            patch(
                "backend.agritwin.communication.mqtt_service.TelemetryPublisher",
                return_value=self.publisher,
            ),
        ]

        for patcher in self.patches:
            patcher.start()
            self.addCleanup(patcher.stop)

        self.service = MQTTCommunicationService(
            engine=self.engine,
            config_path="config/mqtt.yaml",
        )

    def test_start_connects_subscribes_and_starts_publisher(self):
        self.service.start()

        self.mqtt_client.set_message_handler.assert_called_once()

        self.mqtt_client.connect.assert_called_once()

        self.mqtt_client.subscribe.assert_called_once_with(
            topic=self.service.command_handler.subscription_topic,
            qos=self.service.config.qos,
        )

        self.publisher.start.assert_called_once()

        self.assertTrue(self.service.is_running)

    def test_start_is_idempotent(self):
        self.service.start()
        self.service.start()

        self.mqtt_client.connect.assert_called_once()
        self.publisher.start.assert_called_once()

    def test_incoming_message_reaches_command_handler(self):
        self.service.start()

        # Obtain the callback registered with MQTTClient.
        message_handler = (
            self.mqtt_client.set_message_handler.call_args.args[0]
        )

        topic = self.service.topic_builder.actuator_command(
            farm_id="FARM_01",
            greenhouse_id="GH_01",
            zone_id="GH_01_ZONE_01",
            actuator_id="GH_01_ZONE_01_WINDOW",
        )

        payload = {
            "command_id": "CMD_SERVICE_TEST_001",
            "actuator_id": "GH_01_ZONE_01_WINDOW",
            "target_value": 75.0,
        }

        message_handler(
            topic,
            json.dumps(payload).encode("utf-8"),
        )

        statistics = self.service.command_handler.get_statistics()

        self.assertEqual(statistics["received"], 1)
        self.assertEqual(statistics["accepted"], 1)

        command = self.service.command_handler.get_next_command()

        self.assertIsNotNone(command)
        self.assertEqual(
            command.command_id,
            "CMD_SERVICE_TEST_001",
        )
        self.assertEqual(command.target_value, 75.0)

        self.service.command_handler.command_completed()

    def test_stop_stops_publisher_and_disconnects_client(self):
        self.service.start()
        self.service.stop()

        self.publisher.stop.assert_called_once()

        self.mqtt_client.disconnect.assert_called_once()

        self.assertFalse(self.service.is_running)

    def test_repeated_stop_is_safe(self):
        self.service.start()

        self.service.stop()
        self.service.stop()

        self.publisher.stop.assert_called_once()
        self.mqtt_client.disconnect.assert_called_once()

    def test_statistics_report_service_state(self):
        self.service.start()

        statistics = self.service.get_statistics()

        self.assertTrue(statistics["service_running"])
        self.assertTrue(statistics["mqtt_connected"])

        self.assertIn("command_handler", statistics)
        self.assertIn("telemetry_publisher", statistics)


if __name__ == "__main__":
    unittest.main(verbosity=2)