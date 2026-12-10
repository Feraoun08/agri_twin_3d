
"""
AgriTwin - Stage 8 Runtime Tests

Run from the project root:

python -m backend.test_runtime
"""

import threading
import time
import unittest

from datetime import datetime, timezone

from backend.agritwin.simulation.domain import (
    Simulation,
    SimulationStatus,
)

from backend.agritwin.simulation.runtime import (
    SimulationRuntime,
)


def create_simulation(
    timestep_seconds=1,
    speed_multiplier=1.0,
):
    return Simulation(
        simulation_id="SIM_TEST_001",
        name="AgriTwin Runtime Test",
        simulation_time=datetime(
            2026, 1, 1, 6, 0, 0,
            tzinfo=timezone.utc,
        ),
        timestep_seconds=timestep_seconds,
        speed_multiplier=speed_multiplier,
        random_seed=42,
    )


class TestSimulationRuntime(unittest.TestCase):

    def test_initial_state(self):

        simulation = create_simulation()
        runtime = SimulationRuntime(simulation)

        self.assertEqual(
            runtime.status,
            SimulationStatus.STOPPED,
        )

        self.assertEqual(runtime.step, 0)

        self.assertEqual(
            runtime.speed_multiplier,
            1.0,
        )

        print("PASS: Initial runtime state")

    def test_start_and_pause(self):

        simulation = create_simulation(
            timestep_seconds=1,
            speed_multiplier=10,
        )

        first_step = threading.Event()

        def on_step(sim):
            first_step.set()

        runtime = SimulationRuntime(
            simulation,
            step_callback=on_step,
        )

        runtime.start()

        self.assertEqual(
            runtime.status,
            SimulationStatus.RUNNING,
        )

        self.assertTrue(
            first_step.wait(timeout=2),
            "Simulation did not execute its first step.",
        )

        runtime.pause()

        self.assertEqual(
            runtime.status,
            SimulationStatus.PAUSED,
        )

        paused_step = runtime.step
        paused_time = runtime.simulation_time

        time.sleep(0.25)

        self.assertEqual(runtime.step, paused_step)
        self.assertEqual(runtime.simulation_time, paused_time)

        runtime.stop()

        print("PASS: Start and pause")

    def test_manual_step(self):

        simulation = create_simulation(
            timestep_seconds=60,
        )

        runtime = SimulationRuntime(simulation)

        runtime.start()
        runtime.pause()

        initial_time = runtime.simulation_time

        runtime.advance_one_step()

        self.assertEqual(runtime.step, 1)

        self.assertEqual(
            (runtime.simulation_time - initial_time).total_seconds(),
            60,
        )

        runtime.stop()

        print("PASS: Manual simulation step")

    def test_resume(self):

        simulation = create_simulation(
            timestep_seconds=1,
            speed_multiplier=10,
        )

        step_event = threading.Event()

        def on_step(sim):
            step_event.set()

        runtime = SimulationRuntime(
            simulation,
            step_callback=on_step,
        )

        runtime.start()

        self.assertTrue(step_event.wait(timeout=2))

        runtime.pause()

        paused_step = runtime.step

        step_event.clear()

        runtime.resume()

        self.assertEqual(
            runtime.status,
            SimulationStatus.RUNNING,
        )

        self.assertTrue(step_event.wait(timeout=2))

        self.assertGreater(runtime.step, paused_step)

        runtime.stop()

        print("PASS: Resume")

    def test_speed_management(self):

        simulation = create_simulation(
            timestep_seconds=60,
            speed_multiplier=1,
        )

        runtime = SimulationRuntime(simulation)

        runtime.set_speed(5)

        self.assertEqual(runtime.speed_multiplier, 5.0)

        self.assertEqual(
            runtime.wall_clock_step_interval,
            12.0,
        )

        runtime.set_speed(10)

        self.assertEqual(runtime.speed_multiplier, 10.0)

        self.assertEqual(
            runtime.wall_clock_step_interval,
            6.0,
        )

        with self.assertRaises(ValueError):
            runtime.set_speed(0)

        with self.assertRaises(ValueError):
            runtime.set_speed(float("nan"))

        print("PASS: Speed management and validation")

    def test_stop_preserves_state(self):

        simulation = create_simulation(
            timestep_seconds=1,
            speed_multiplier=10,
        )

        step_event = threading.Event()

        def on_step(sim):
            step_event.set()

        runtime = SimulationRuntime(
            simulation,
            step_callback=on_step,
        )

        runtime.start()

        self.assertTrue(step_event.wait(timeout=2))

        runtime.stop()

        stopped_step = runtime.step
        stopped_time = runtime.simulation_time

        self.assertEqual(
            runtime.status,
            SimulationStatus.STOPPED,
        )

        self.assertGreater(stopped_step, 0)

        self.assertFalse(runtime.is_thread_alive)

        self.assertEqual(runtime.step, stopped_step)
        self.assertEqual(runtime.simulation_time, stopped_time)

        print("PASS: Stop preserves simulation state")

    def test_reset(self):

        simulation = create_simulation(
            timestep_seconds=60,
            speed_multiplier=5,
        )

        reset_called = []

        runtime = SimulationRuntime(
            simulation,
            reset_callback=lambda: reset_called.append(True),
        )

        runtime.start()
        runtime.pause()

        runtime.advance_one_step()
        runtime.set_speed(10)

        runtime.reset()

        self.assertEqual(
            runtime.status,
            SimulationStatus.STOPPED,
        )

        self.assertEqual(runtime.step, 0)

        self.assertEqual(
            runtime.simulation_time,
            datetime(
                2026, 1, 1, 6, 0, 0,
                tzinfo=timezone.utc,
            ),
        )

        self.assertEqual(runtime.speed_multiplier, 5.0)

        self.assertEqual(reset_called, [True])

        print("PASS: Reset restores initial state")

    def test_reset_while_running_is_rejected(self):

        simulation = create_simulation(
            timestep_seconds=10,
            speed_multiplier=1,
        )

        runtime = SimulationRuntime(simulation)

        runtime.start()

        with self.assertRaises(RuntimeError):
            runtime.reset()

        runtime.stop()

        print("PASS: Reset while running is rejected")

    def test_invalid_lifecycle_transitions(self):

        simulation = create_simulation()
        runtime = SimulationRuntime(simulation)

        with self.assertRaises(RuntimeError):
            runtime.pause()

        with self.assertRaises(RuntimeError):
            runtime.resume()

        with self.assertRaises(RuntimeError):
            runtime.advance_one_step()

        runtime.start()

        with self.assertRaises(RuntimeError):
            runtime.start()

        runtime.stop()

        print("PASS: Invalid lifecycle transitions rejected")

    def test_callback_error_sets_error_state(self):

        simulation = create_simulation(
            timestep_seconds=1,
            speed_multiplier=10,
        )

        step_event = threading.Event()

        def failing_callback(sim):
            step_event.set()
            raise ValueError("Test simulation failure")

        runtime = SimulationRuntime(
            simulation,
            step_callback=failing_callback,
        )

        runtime.start()

        self.assertTrue(step_event.wait(timeout=2))

        deadline = time.monotonic() + 2

        while (
            runtime.status != SimulationStatus.ERROR
            and time.monotonic() < deadline
        ):
            time.sleep(0.01)

        self.assertEqual(
            runtime.status,
            SimulationStatus.ERROR,
        )

        self.assertIn(
            "Test simulation failure",
            runtime.last_error,
        )

        runtime.stop()

        print("PASS: Callback errors handled safely")


if __name__ == "__main__":

    print("=" * 65)
    print("AG RITWIN - STAGE 8 RUNTIME TESTS".replace("AG RITWIN", "AGRITWIN"))
    print("=" * 65)

    unittest.main(verbosity=2)
