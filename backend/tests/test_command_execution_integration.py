
"""
AgriTwin - MQTT Command Execution Integration Tests

Tests the integration of:
- CommandHandler
- SimulationAdapter
- FarmSimulationEngine
- ActuatorController
- MQTT acknowledgement generation

No MQTT broker is required.
The real simulation engine is used, while the publisher is replaced
with a lightweight test double that captures outgoing acknowledgements.
"""

import copy
import json
import unittest

from datetime import timedelta

from backend.agritwin.simulation.configuration import (
    load_project_configuration,
)

from backend.agritwin.simulation.farm_engine import (
    FarmSimulationEngine,
)

from backend.agritwin.communication.topics import TopicBuilder
from backend.agritwin.communication.mqtt_config import TopicConfig
from backend.agritwin.communication.command_handler import CommandHandler
from backend.agritwin.communication.simulation_adapter import SimulationAdapter


class FakePublisher:
    """Capture acknowledgements and telemetry without using a broker."""

    def __init__(self, topic_builder):
        self.topic_builder = topic_builder
        self.acknowledgements = []
        self.telemetry_records = []

    def publish_json(self, topic, payload):
        self.acknowledgements.append({
            "topic": topic,
            "payload": copy.deepcopy(payload),
        })
        return True

    def publish_records(self, records):
        self.telemetry_records.extend(records)


class TestCommandExecutionIntegration(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.base_configuration = load_project_configuration("config")

    def setUp(self):
        self.configuration = copy.deepcopy(
            self.base_configuration
        )

        self.engine = FarmSimulationEngine(
            self.configuration
        )

        self.simulation = copy.deepcopy(
            self.configuration.simulation
        )

        self.topic_builder = TopicBuilder(
            config=TopicConfig(
                prefix="agritwin",
                version="v1",
            )
        )

        self.command_handler = CommandHandler(
            topic_builder=self.topic_builder,
            queue_max_size=100,
        )

        self.publisher = FakePublisher(
            topic_builder=self.topic_builder
        )

        self.adapter = SimulationAdapter(
            engine=self.engine,
            publisher=self.publisher,
            command_handler=self.command_handler,
        )

    def advance_adapter_one_step(self):
        """Mimic the simulation runtime advancing one step."""

        self.simulation.simulation_time += timedelta(
            seconds=self.simulation.timestep_seconds
        )

        self.simulation.step += 1

        self.adapter.step(self.simulation)

    def submit_command(
        self,
        command_id,
        actuator_id,
        target_value,
        farm_id,
        greenhouse_id,
        zone_id,
    ):
        topic = self.topic_builder.actuator_command(
            farm_id=farm_id,
            greenhouse_id=greenhouse_id,
            zone_id=zone_id,
            actuator_id=actuator_id,
        )

        payload = {
            "command_id": command_id,
            "actuator_id": actuator_id,
            "target_value": target_value,
        }

        self.command_handler.handle_message(
            topic,
            json.dumps(payload).encode("utf-8"),
        )

        return topic

    def get_actuator_location(self, actuator_id):
        actuator = self.engine.actuators_by_id[actuator_id]
        zone_id = actuator.zone_id

        farm = self.engine.farm_by_zone[zone_id]
        greenhouse = self.engine.greenhouse_by_zone[zone_id]

        return actuator, farm.farm_id, greenhouse.greenhouse_id, zone_id

    def test_accepted_command_moves_actuator_gradually(self):

        print("\n[TEST] Accepted command and gradual actuator movement")

        actuator_id = "WINDOW_T01"

        (
            actuator,
            farm_id,
            greenhouse_id,
            zone_id,
        ) = self.get_actuator_location(actuator_id)

        # Establish a predictable starting position.
        actuator.actual_value = actuator.min_value
        actuator.commanded_value = actuator.min_value

        # Restrict movement so that it cannot reach the target in one step.
        actuator.max_rate_per_second = 0.1

        initial_value = actuator.actual_value
        target_value = actuator.max_value

        self.assertGreater(
            target_value,
            initial_value,
            "The selected actuator must have a positive movement range.",
        )

        # Submit the command.
        self.submit_command(
            command_id="CMD_INTEGRATION_001",
            actuator_id=actuator_id,
            target_value=target_value,
            farm_id=farm_id,
            greenhouse_id=greenhouse_id,
            zone_id=zone_id,
        )

        # Receiving a command must not immediately move the actuator.
        self.assertEqual(
            actuator.actual_value,
            initial_value,
        )

        # The adapter processes the command and advances the engine.
        self.advance_adapter_one_step()

        # The command should be accepted.
        self.assertEqual(
            actuator.commanded_value,
            target_value,
        )

        # The actual position should have started moving,
        # but must not have reached the target immediately.
        self.assertGreater(
            actuator.actual_value,
            initial_value,
        )

        self.assertLess(
            actuator.actual_value,
            target_value,
        )

        # Verify that an acknowledgement was generated.
        self.assertEqual(
            len(self.publisher.acknowledgements),
            1,
        )

        acknowledgement = self.publisher.acknowledgements[0]

        self.assertEqual(
            acknowledgement["payload"]["command_id"],
            "CMD_INTEGRATION_001",
        )

        self.assertEqual(
            acknowledgement["payload"]["actuator_id"],
            actuator_id,
        )

        self.assertEqual(
            acknowledgement["payload"]["status"],
            "ACCEPTED",
        )

        self.assertEqual(
            acknowledgement["payload"]["target_value"],
            target_value,
        )

        print("[PASS] Command accepted")
        print("[PASS] Acknowledgement generated")
        print("[PASS] Actual actuator position did not jump to target")

        # Continue advancing the actual engine.
        previous_value = actuator.actual_value
        movement_values = []

        for _ in range(100):
            self.advance_adapter_one_step()

            current_value = actuator.actual_value
            movement_values.append(current_value - previous_value)

            self.assertLessEqual(
                abs(current_value - previous_value),
                actuator.max_rate_per_second
                * self.engine.timestep_seconds
                + 1e-9,
                "Actuator movement exceeded its configured rate.",
            )

            previous_value = current_value

            if current_value == target_value:
                break

        self.assertEqual(
            actuator.actual_value,
            target_value,
            "Actuator did not eventually reach its target.",
        )

        self.assertTrue(
            any(movement > 0 for movement in movement_values),
            "No progressive actuator movement was observed.",
        )

        print("[PASS] Actuator moved progressively")
        print("[PASS] Movement respected the rate limit")
        print("[PASS] Actuator eventually reached its target")

    def test_out_of_range_command_is_rejected(self):

        print("\n[TEST] Out-of-range command rejection")

        actuator_id = "WINDOW_T01"

        (
            actuator,
            farm_id,
            greenhouse_id,
            zone_id,
        ) = self.get_actuator_location(actuator_id)

        initial_value = actuator.actual_value

        invalid_target = actuator.max_value + 1

        self.submit_command(
            command_id="CMD_INTEGRATION_002",
            actuator_id=actuator_id,
            target_value=invalid_target,
            farm_id=farm_id,
            greenhouse_id=greenhouse_id,
            zone_id=zone_id,
        )

        self.advance_adapter_one_step()

        self.assertEqual(
            actuator.actual_value,
            initial_value,
        )

        self.assertEqual(
            len(self.publisher.acknowledgements),
            1,
        )

        acknowledgement = self.publisher.acknowledgements[0]["payload"]

        self.assertEqual(
            acknowledgement["command_id"],
            "CMD_INTEGRATION_002",
        )

        self.assertEqual(
            acknowledgement["status"],
            "REJECTED",
        )

        print("[PASS] Out-of-range command rejected")
        print("[PASS] Rejection acknowledgement generated")
        print("[PASS] Actuator position remained unchanged")

    def test_command_with_wrong_ownership_is_rejected(self):

        print("\n[TEST] Command ownership validation")

        actuator_id = "WINDOW_T01"

        (
            actuator,
            farm_id,
            greenhouse_id,
            zone_id,
        ) = self.get_actuator_location(actuator_id)

        initial_commanded_value = actuator.commanded_value

        self.submit_command(
            command_id="CMD_INTEGRATION_003",
            actuator_id=actuator_id,
            target_value=actuator.max_value,
            farm_id=farm_id,
            greenhouse_id="WRONG_GREENHOUSE",
            zone_id=zone_id,
        )

        self.advance_adapter_one_step()

        self.assertEqual(
            actuator.commanded_value,
            initial_commanded_value,
            "An ownership mismatch must not change the actuator command.",
        )

        self.assertEqual(
            len(self.publisher.acknowledgements),
            1,
        )

        acknowledgement = self.publisher.acknowledgements[0]["payload"]

        self.assertEqual(
            acknowledgement["command_id"],
            "CMD_INTEGRATION_003",
        )

        self.assertEqual(
            acknowledgement["status"],
            "REJECTED",
        )

        print("[PASS] Ownership mismatch rejected")
        print("[PASS] Actuator command remained unchanged")


if __name__ == "__main__":
    unittest.main(verbosity=2)
