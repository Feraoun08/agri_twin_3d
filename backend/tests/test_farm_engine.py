"""
AgriTwin - Farm Simulation Engine Tests

Tests the integration of:
- Environmental models
- Virtual sensors
- Virtual actuators
- Fault manager
- Telemetry builder
- Simulation reset
"""

import copy
import math
import unittest

from datetime import timedelta

from backend.agritwin.simulation.configuration import (
    load_project_configuration,
)

from backend.agritwin.simulation.farm_engine import (
    FarmSimulationEngine,
)


class TestFarmSimulationEngine(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.configuration = load_project_configuration("config")

    def setUp(self):

        # Each test gets an independent configuration.
        self.configuration = copy.deepcopy(
            self.configuration
        )

        self.engine = FarmSimulationEngine(
            self.configuration
        )

        self.simulation = copy.deepcopy(
            self.configuration.simulation
        )

    # =========================================================
    # Helpers
    # =========================================================

    def advance_one_step(self):

        self.simulation.simulation_time += timedelta(
            seconds=self.simulation.timestep_seconds
        )

        self.simulation.step += 1

        self.engine.step(self.simulation)

    # =========================================================
    # Test 1: Initialization
    # =========================================================

    def test_initialization(self):

        counts = self.engine.get_device_counts()

        self.assertEqual(counts["farms"], 1)
        self.assertEqual(counts["greenhouses"], 3)
        self.assertEqual(counts["zones"], 6)
        self.assertEqual(counts["crops"], 3)
        self.assertEqual(counts["weather_stations"], 1)
        self.assertEqual(counts["sensors"], 12)
        self.assertEqual(counts["actuators"], 24)

        self.assertEqual(
            len(self.engine.climate_states),
            6,
        )

        print("\n[PASS] Engine initialization")

    # =========================================================
    # Test 2: Complete simulation step
    # =========================================================

    def test_simulation_step(self):

        initial_states = copy.deepcopy(
            self.engine.get_zone_states()
        )

        self.advance_one_step()

        updated_states = self.engine.get_zone_states()

        self.assertEqual(
            len(updated_states),
            6,
        )

        for zone_id, state in updated_states.items():

            self.assertTrue(
                math.isfinite(state["temperature_c"])
            )

            self.assertTrue(
                math.isfinite(
                    state["absolute_humidity_kg_per_m3"]
                )
            )

            self.assertTrue(
                math.isfinite(
                    state["relative_humidity_pct"]
                )
            )

            self.assertGreater(
                state["absolute_humidity_kg_per_m3"],
                0,
            )

            self.assertGreaterEqual(
                state["relative_humidity_pct"],
                0,
            )

            self.assertLessEqual(
                state["relative_humidity_pct"],
                100,
            )

        # Verify that the environmental simulation actually
        # updates at least one zone.
        changed = any(
            initial_states[zone_id] != updated_states[zone_id]
            for zone_id in updated_states
        )

        self.assertTrue(
            changed,
            "No climate state changed after simulation step."
        )

        print("\n[PASS] Complete simulation step")
        print("[INFO] All six zones updated successfully")

    # =========================================================
    # Test 3: Sensor and actuator telemetry
    # =========================================================

    def test_telemetry_generation(self):

        self.advance_one_step()

        records = self.engine.get_telemetry()

        # One step should produce:
        # 12 sensor records + 24 actuator records.
        self.assertEqual(
            len(records),
            36,
            f"Expected 36 records, received {len(records)}",
        )

        json_records = self.engine.get_json_telemetry()

        self.assertEqual(
            len(json_records),
            36,
        )

        print("\n[PASS] Telemetry generation")
        print(f"[INFO] Generated {len(records)} telemetry records")

    # =========================================================
    # Test 4: Actuator command and rate limiting
    # =========================================================

    def test_actuator_command_and_rate_limiting(self):

        actuator = self.engine.actuators[0]

        initial_actual = actuator.actual_value

        target = actuator.max_value

        result = self.engine.command_actuator(
            actuator_id=actuator.actuator_id,
            target_value=target,
        )

        self.assertEqual(
            actuator.commanded_value,
            target,
        )

        # A command must not immediately change actual position.
        self.assertEqual(
            actuator.actual_value,
            initial_actual,
        )

        self.advance_one_step()

        maximum_allowed_change = (
            actuator.max_rate_per_second
            * self.engine.timestep_seconds
        )

        actual_change = abs(
            actuator.actual_value - initial_actual
        )

        self.assertLessEqual(
            actual_change,
            maximum_allowed_change + 1e-9,
        )

        print("\n[PASS] Actuator command and rate limiting")
        print(f"[INFO] Actuator: {actuator.actuator_id}")
        print(f"[INFO] Initial position: {initial_actual}")
        print(f"[INFO] Commanded position: {target}")
        print(f"[INFO] Actual position: {actuator.actual_value}")

    # =========================================================
    # Test 5: Fault activation and recovery
    # =========================================================

    def test_actuator_fault_activation_and_recovery(self):

        actuator = self.engine.actuators[0]

        fault_start = (
            self.simulation.simulation_time
            + timedelta(
                seconds=self.simulation.timestep_seconds
            )
        )

        self.engine.schedule_fault(
            fault_id="TEST_ACTUATOR_OFFLINE",
            target_type="ACTUATOR",
            target_id=actuator.actuator_id,
            fault_type="OFFLINE",
            start_time=fault_start,
            duration_seconds=120,
            severity=1.0,
        )

        # First step: fault becomes active.
        self.advance_one_step()

        self.assertTrue(actuator.fault_active)

        self.assertEqual(
            str(getattr(actuator.availability, "value", actuator.availability)).upper(),
            "OFFLINE",
        )

        # Second step: fault remains active.
        self.advance_one_step()

        self.assertTrue(actuator.fault_active)

        # Third step: simulation time reaches the fault end.
        self.advance_one_step()

        self.assertFalse(actuator.fault_active)

        self.assertEqual(
            str(getattr(actuator.availability, "value", actuator.availability)).upper(),
            "ONLINE",
        )

        print("\n[PASS] Actuator fault activation and recovery")
        print(f"[INFO] Tested actuator: {actuator.actuator_id}")

    # =========================================================
    # Test 6: Invalid actuator ID
    # =========================================================

    def test_invalid_actuator_id(self):

        with self.assertRaises(ValueError):

            self.engine.command_actuator(
                actuator_id="UNKNOWN_ACTUATOR",
                target_value=50,
            )

        print("\n[PASS] Invalid actuator ID validation")

    # =========================================================
    # Test 7: Invalid sensor fault target
    # =========================================================

    def test_invalid_sensor_fault_target(self):

        with self.assertRaises(ValueError):

            self.engine.schedule_fault(
                fault_id="INVALID_SENSOR_FAULT",
                target_type="SENSOR",
                target_id="UNKNOWN_SENSOR",
                fault_type="BIAS",
                start_time=self.simulation.simulation_time,
                duration_seconds=60,
            )

        print("\n[PASS] Invalid sensor fault target validation")

    # =========================================================
    # Test 8: Reset
    # =========================================================

    def test_engine_reset(self):

        initial_states = copy.deepcopy(
            self.engine.get_zone_states()
        )

        initial_actuator_values = {
            actuator.actuator_id: actuator.actual_value
            for actuator in self.engine.actuators
        }

        # Modify simulation.
        actuator = self.engine.actuators[0]

        self.engine.command_actuator(
            actuator.actuator_id,
            actuator.max_value,
        )

        self.advance_one_step()

        self.assertGreater(
            len(self.engine.get_telemetry()),
            0,
        )

        # Reset engine.
        self.engine.reset()

        # Check climate states.
        self.assertEqual(
            self.engine.get_zone_states(),
            initial_states,
        )

        # Check actuator states.
        for actuator in self.engine.actuators:

            self.assertEqual(
                actuator.actual_value,
                initial_actuator_values[actuator.actuator_id],
            )

        # Telemetry must be empty.
        self.assertEqual(
            len(self.engine.get_telemetry()),
            0,
        )

        print("\n[PASS] Engine reset")

    # =========================================================
    # Test 9: Multiple consecutive simulation steps
    # =========================================================

    def test_multiple_simulation_steps(self):

        number_of_steps = 10

        for _ in range(number_of_steps):
            self.advance_one_step()

        self.assertEqual(
            self.simulation.step,
            number_of_steps,
        )

        states = self.engine.get_zone_states()

        self.assertEqual(
            len(states),
            6,
        )

        for zone_id, state in states.items():

            self.assertTrue(
                math.isfinite(state["temperature_c"])
            )

            self.assertTrue(
                math.isfinite(
                    state["relative_humidity_pct"]
                )
            )

        print("\n[PASS] Multiple consecutive simulation steps")
        print(f"[INFO] Executed {number_of_steps} steps")


if __name__ == "__main__":

    unittest.main(verbosity=2)