
"""
AgriTwin - Simulation Runtime
Stage 8: Simulation Runtime and Time Management

Responsibilities:
- Manage simulation lifecycle.
- Advance simulation time independently of wall-clock time.
- Support real-time execution with configurable speed.
- Support controlled manual stepping while paused.
- Preserve deterministic random initialization.
- Handle execution errors safely.

The farm simulation engine will be connected through step_callback
during Stage 9.
"""

from __future__ import annotations

import math
import random
import threading

from datetime import timedelta
from typing import Callable

from backend.agritwin.simulation.domain import (
    Simulation,
    SimulationStatus,
)


StepCallback = Callable[[Simulation], None]
ResetCallback = Callable[[], None]


class SimulationRuntime:
    """
    Controls the execution lifecycle of an AgriTwin simulation.

    The runtime manages simulation time and calls step_callback
    once per simulation step.

    Environmental calculations and farm orchestration are deliberately
    kept outside this class.
    """

    def __init__(
        self,
        simulation: Simulation,
        step_callback: StepCallback | None = None,
        reset_callback: ResetCallback | None = None,
        stop_timeout_seconds: float = 5.0,
    ) -> None:

        if stop_timeout_seconds <= 0:
            raise ValueError("Stop timeout must be positive.")

        self.simulation = simulation

        self.step_callback = step_callback
        self.reset_callback = reset_callback

        self.stop_timeout_seconds = stop_timeout_seconds

        # Preserve the original configuration for reset.
        self._initial_simulation_time = simulation.simulation_time
        self._initial_speed = simulation.speed_multiplier
        self._initial_random_seed = simulation.random_seed

        # Reproducible random generator.
        self.random = random.Random(simulation.random_seed)

        # Thread synchronization.
        self._condition = threading.Condition(threading.RLock())
        self._thread: threading.Thread | None = None

        self._last_error: str | None = None

    # ---------------------------------------------------------
    # Properties
    # ---------------------------------------------------------

    @property
    def status(self) -> SimulationStatus:
        with self._condition:
            return self.simulation.status

    @property
    def simulation_time(self):
        with self._condition:
            return self.simulation.simulation_time

    @property
    def step(self) -> int:
        with self._condition:
            return self.simulation.step

    @property
    def speed_multiplier(self) -> float:
        with self._condition:
            return self.simulation.speed_multiplier

    @property
    def last_error(self) -> str | None:
        with self._condition:
            return self._last_error

    @property
    def is_thread_alive(self) -> bool:
        with self._condition:
            return (
                self._thread is not None
                and self._thread.is_alive()
            )

    @property
    def wall_clock_step_interval(self) -> float:
        """
        Real-world seconds required for one simulation step.
        """

        with self._condition:
            return (
                self.simulation.timestep_seconds
                / self.simulation.speed_multiplier
            )

    # ---------------------------------------------------------
    # Internal helpers
    # ---------------------------------------------------------

    def _set_status(self, status: SimulationStatus) -> None:
        self.simulation.status = status

    def _validate_speed(self, speed: float) -> None:

        if isinstance(speed, bool):
            raise ValueError("Simulation speed must be a number.")

        if not isinstance(speed, (int, float)):
            raise ValueError("Simulation speed must be numeric.")

        if not math.isfinite(speed) or speed <= 0:
            raise ValueError(
                "Simulation speed must be a finite positive number."
            )

    def _advance_one_step_locked(self) -> None:
        """
        Advance simulation time and execute one simulation step.

        Must be called while holding the runtime condition lock.
        """

        self.simulation.simulation_time += timedelta(
            seconds=self.simulation.timestep_seconds
        )

        self.simulation.step += 1

        try:

            if self.step_callback is not None:
                self.step_callback(self.simulation)

        except Exception as exc:

            self._last_error = (
                f"{type(exc).__name__}: {exc}"
            )

            self._set_status(SimulationStatus.ERROR)

            self._condition.notify_all()

            raise

    # ---------------------------------------------------------
    # Runtime lifecycle
    # ---------------------------------------------------------

    def start(self) -> None:
        """
        Start a new runtime execution.

        Starting from STOPPED continues from the current
        simulation state. Use reset() for a fresh execution.
        """

        with self._condition:

            if self.simulation.status == SimulationStatus.RUNNING:
                raise RuntimeError("Simulation is already running.")

            if self.simulation.status == SimulationStatus.PAUSED:
                raise RuntimeError(
                    "Simulation is paused. Use resume() instead."
                )

            if self.simulation.status == SimulationStatus.ERROR:
                raise RuntimeError(
                    "Simulation is in ERROR state. Reset it before restarting."
                )

            if (
                self._thread is not None
                and self._thread.is_alive()
            ):
                raise RuntimeError(
                    "Previous runtime thread is still active."
                )

            self._last_error = None

            self._set_status(SimulationStatus.RUNNING)

            self._thread = threading.Thread(
                target=self._run_loop,
                name=f"AgriTwin-{self.simulation.simulation_id}",
                daemon=True,
            )

            self._thread.start()

            self._condition.notify_all()

    def pause(self) -> None:
        """
        Pause the simulation.

        The condition lock ensures that an in-progress step
        finishes before pause() returns.
        """

        with self._condition:

            if self.simulation.status != SimulationStatus.RUNNING:
                raise RuntimeError(
                    "Only a running simulation can be paused."
                )

            self._set_status(SimulationStatus.PAUSED)

            self._condition.notify_all()

    def resume(self) -> None:
        """
        Resume execution from the current simulation state.
        """

        with self._condition:

            if self.simulation.status != SimulationStatus.PAUSED:
                raise RuntimeError(
                    "Only a paused simulation can be resumed."
                )

            if (
                self._thread is None
                or not self._thread.is_alive()
            ):
                raise RuntimeError(
                    "Runtime worker thread is not available."
                )

            self._set_status(SimulationStatus.RUNNING)

            self._condition.notify_all()

    def stop(self) -> None:
        """
        Stop the runtime worker.

        Simulation time and state are preserved.
        """

        with self._condition:

            if self.simulation.status != SimulationStatus.STOPPED:
                self._set_status(SimulationStatus.STOPPED)

            self._condition.notify_all()

            thread = self._thread

        if thread is not None and thread is not threading.current_thread():

            thread.join(timeout=self.stop_timeout_seconds)

            if thread.is_alive():
                raise RuntimeError(
                    "Runtime worker did not stop within the timeout."
                )

    
    def reset(self) -> None:
        """
        Restore the simulation to its initial state.

        Reset is rejected while running. If paused, the worker
        is explicitly stopped and awakened before it is joined.
        """

        with self._condition:

            if self.simulation.status == SimulationStatus.RUNNING:
                raise RuntimeError(
                    "Pause or stop the simulation before resetting."
                )

            # A paused worker is waiting on the condition.
            # Stop it and wake it so that it can exit.
            if self.simulation.status == SimulationStatus.PAUSED:
                self._set_status(SimulationStatus.STOPPED)
                self._condition.notify_all()

            thread = self._thread

        # Never join while holding the condition lock.
        if thread is not None and thread is not threading.current_thread():

            thread.join(timeout=self.stop_timeout_seconds)

            if thread.is_alive():
                raise RuntimeError(
                    "Cannot reset while runtime worker is active."
                )

        with self._condition:

            self.simulation.simulation_time = (
                self._initial_simulation_time
            )

            self.simulation.step = 0

            self.simulation.speed_multiplier = self._initial_speed

            self.random.seed(self._initial_random_seed)

            self._last_error = None

            if self.reset_callback is not None:
                self.reset_callback()

            self._set_status(SimulationStatus.STOPPED)

            self._thread = None

            self._condition.notify_all()



    # ---------------------------------------------------------
    # Speed management
    # ---------------------------------------------------------

    def set_speed(self, speed: float) -> None:
        """
        Change execution speed without changing the physical timestep.

        Examples:
            1.0  = normal speed
            5.0  = five times faster
            10.0 = ten times faster
        """

        self._validate_speed(speed)

        with self._condition:

            self.simulation.speed_multiplier = float(speed)

            self._condition.notify_all()

    # ---------------------------------------------------------
    # Manual execution
    # ---------------------------------------------------------

    def advance_one_step(self) -> None:
        """
        Execute exactly one step while the simulation is paused.

        Useful for deterministic testing and controlled execution.
        """

        with self._condition:

            if self.simulation.status != SimulationStatus.PAUSED:
                raise RuntimeError(
                    "Manual stepping is only allowed while paused."
                )

            self._advance_one_step_locked()

    # ---------------------------------------------------------
    # Background execution
    # ---------------------------------------------------------

    def _run_loop(self) -> None:
        """
        Execute simulation steps using wall-clock pacing.

        One simulation step advances simulation time by
        timestep_seconds.

        Wall-clock interval =
            timestep_seconds / speed_multiplier
        """

        try:

            while True:

                with self._condition:

                    # Wait until the simulation is running.
                    while (
                        self.simulation.status
                        == SimulationStatus.PAUSED
                    ):
                        self._condition.wait()

                    if self.simulation.status != SimulationStatus.RUNNING:
                        return

                    interval = (
                        self.simulation.timestep_seconds
                        / self.simulation.speed_multiplier
                    )

                    # Wait for the next simulation step.
                    notified = self._condition.wait(
                        timeout=interval
                    )

                    # A speed or lifecycle change occurred.
                    # Recalculate the interval instead of
                    # executing an early simulation step.
                    if notified:
                        continue

                    if (
                        self.simulation.status
                        != SimulationStatus.RUNNING
                    ):
                        continue

                    self._advance_one_step_locked()

        except Exception:
            # _advance_one_step_locked already records the error
            # and changes the runtime status to ERROR.
            return
