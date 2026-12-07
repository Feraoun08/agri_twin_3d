
from __future__ import annotations

import random
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any

from backend.agritwin.simulation.domain import DeviceAvailability


SENSOR_FAULT_TYPES = {
    "STUCK",
    "BIAS",
    "DRIFT",
    "SPIKE",
    "NOISE",
    "OFFLINE",
    "DELAYED",
}

ACTUATOR_FAULT_TYPES = {
    "STUCK",
    "NO_RESPONSE",
    "DEGRADED",
    "DELAYED",
    "INTERMITTENT",
    "OFFLINE",
}


@dataclass
class FaultDefinition:
    fault_id: str
    target_type: str
    target_id: str
    fault_type: str
    severity: float
    start_time: datetime
    duration_seconds: float
    parameters: dict[str, Any]
    active: bool = False

    @property
    def end_time(self) -> datetime:
        return self.start_time + timedelta(
            seconds=self.duration_seconds
        )


@dataclass(frozen=True)
class FaultLifecycleEvent:
    fault_id: str
    target_type: str
    target_id: str
    fault_type: str
    event_type: str
    simulation_time: datetime
    severity: float
    parameters: dict[str, Any]


class FaultManager:
    """
    Schedules, activates and recovers sensor and actuator faults.

    All scheduling and lifecycle decisions use simulation timestamps.
    """

    def __init__(self, random_seed: int = 42):
        self.random = random.Random(random_seed)
        self.faults: dict[str, FaultDefinition] = {}

        self._last_sensor_values: dict[str, float] = {}
        self._drift_start_times: dict[str, datetime] = {}
        self._delayed_readings: list[tuple[datetime, Any]] = []

        # Preserve original actuator configuration while faults are applied.
        self._actuator_baselines: dict[str, dict[str, Any]] = {}

    @staticmethod
    def _validate_time(value: datetime, name: str) -> None:
        if not isinstance(value, datetime):
            raise TypeError(f"{name} must be a datetime.")

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(f"{name} must be timezone-aware.")

    def schedule_fault(
        self,
        fault_id: str,
        target_type: str,
        target_id: str,
        fault_type: str,
        start_time: datetime,
        duration_seconds: float,
        severity: float = 1.0,
        parameters: dict[str, Any] | None = None,
    ) -> FaultDefinition:
        """Register a fault for future activation."""

        if not fault_id or not target_id:
            raise ValueError("Fault ID and target ID cannot be empty.")

        if fault_id in self.faults:
            raise ValueError(f"Duplicate fault ID: {fault_id}")

        self._validate_time(start_time, "start_time")

        target_type = target_type.upper()
        fault_type = fault_type.upper()

        if target_type not in {"SENSOR", "ACTUATOR"}:
            raise ValueError("target_type must be SENSOR or ACTUATOR.")

        allowed_types = (
            SENSOR_FAULT_TYPES
            if target_type == "SENSOR"
            else ACTUATOR_FAULT_TYPES
        )

        if fault_type not in allowed_types:
            raise ValueError(
                f"{fault_type} is not supported for {target_type}."
            )

        duration = float(duration_seconds)
        severity = float(severity)

        if duration <= 0:
            raise ValueError("Fault duration must be positive.")

        if not 0 < severity <= 1:
            raise ValueError("Severity must be greater than 0 and at most 1.")

        fault = FaultDefinition(
            fault_id=fault_id,
            target_type=target_type,
            target_id=target_id,
            fault_type=fault_type,
            severity=severity,
            start_time=start_time,
            duration_seconds=duration,
            parameters=dict(parameters or {}),
        )

        self.faults[fault_id] = fault
        return fault

    def update(self, simulation_time: datetime) -> list[FaultLifecycleEvent]:
        """
        Activate scheduled faults and recover expired faults.

        Call once per simulation step.
        Returns lifecycle events generated during this update.
        """
        self._validate_time(simulation_time, "simulation_time")

        events: list[FaultLifecycleEvent] = []

        for fault in self.faults.values():
            should_be_active = (
                fault.start_time <= simulation_time < fault.end_time
            )

            if should_be_active and not fault.active:
                fault.active = True

                if fault.fault_type == "DRIFT":
                    self._drift_start_times[fault.fault_id] = simulation_time

                events.append(
                    FaultLifecycleEvent(
                        fault_id=fault.fault_id,
                        target_type=fault.target_type,
                        target_id=fault.target_id,
                        fault_type=fault.fault_type,
                        event_type="FAULT_ACTIVATED",
                        simulation_time=simulation_time,
                        severity=fault.severity,
                        parameters=dict(fault.parameters),
                    )
                )

            elif not should_be_active and fault.active:
                fault.active = False

                events.append(
                    FaultLifecycleEvent(
                        fault_id=fault.fault_id,
                        target_type=fault.target_type,
                        target_id=fault.target_id,
                        fault_type=fault.fault_type,
                        event_type="FAULT_RECOVERED",
                        simulation_time=simulation_time,
                        severity=fault.severity,
                        parameters=dict(fault.parameters),
                    )
                )

        return events

    def get_active_faults(
        self,
        target_type: str | None = None,
        target_id: str | None = None,
    ) -> list[FaultDefinition]:
        """Return active faults, optionally filtered by target."""
        return [
            fault
            for fault in self.faults.values()
            if fault.active
            and (target_type is None or fault.target_type == target_type.upper())
            and (target_id is None or fault.target_id == target_id)
        ]

    def process_sensor_reading(self, reading):
        """
        Apply active sensor faults to a SensorReading.

        Returns a modified reading, or None when the sensor is offline
        or the reading is being delayed.
        """
        active_faults = self.get_active_faults(
            target_type="SENSOR",
            target_id=reading.sensor_id,
        )

        value = float(reading.value)

        for fault in active_faults:
            params = fault.parameters
            fault_type = fault.fault_type

            if fault_type == "OFFLINE":
                return None

            if fault_type == "STUCK":
                if reading.sensor_id not in self._last_sensor_values:
                    self._last_sensor_values[reading.sensor_id] = value

                value = self._last_sensor_values[reading.sensor_id]

            elif fault_type == "BIAS":
                value += float(params.get("bias", 1.0)) * fault.severity

            elif fault_type == "DRIFT":
                started_at = self._drift_start_times.get(
                    fault.fault_id,
                    fault.start_time,
                )
                elapsed = max(
                    0.0,
                    (reading.simulation_time - started_at).total_seconds(),
                )
                drift_rate = float(params.get("drift_per_second", 0.001))
                value += drift_rate * elapsed * fault.severity

            elif fault_type == "SPIKE":
                probability = float(params.get("probability", 0.05))
                if not 0 <= probability <= 1:
                    raise ValueError("SPIKE probability must be between 0 and 1.")

                if self.random.random() < probability:
                    magnitude = float(params.get("magnitude", 5.0))
                    value += self.random.choice((-1.0, 1.0)) * magnitude * fault.severity

            elif fault_type == "NOISE":
                standard_deviation = float(
                    params.get("standard_deviation", 0.1)
                )
                if standard_deviation < 0:
                    raise ValueError("Noise standard deviation cannot be negative.")

                value += self.random.gauss(
                    0.0,
                    standard_deviation * fault.severity,
                )

            elif fault_type == "DELAYED":
                delay_seconds = float(params.get("delay_seconds", 10.0))
                if delay_seconds <= 0:
                    raise ValueError("Sensor delay must be positive.")

                delayed_reading = replace(reading, value=value)
                ready_at = reading.emitted_at + timedelta(
                    seconds=delay_seconds
                )

                self._delayed_readings.append(
                    (ready_at, delayed_reading)
                )
                return None

        if not isinstance(value, (int, float)):
            raise ValueError("Fault produced a non-numeric sensor value.")

        self._last_sensor_values[reading.sensor_id] = float(value)

        return replace(reading, value=float(value))

    def release_delayed_readings(
        self,
        current_time: datetime,
    ) -> list:
        """Release delayed readings whose delivery time has arrived."""
        self._validate_time(current_time, "current_time")

        ready: list = []
        waiting: list[tuple[datetime, Any]] = []

        for ready_at, reading in self._delayed_readings:
            if ready_at <= current_time:
                ready.append(
                    replace(reading, emitted_at=current_time)
                )
            else:
                waiting.append((ready_at, reading))

        self._delayed_readings = waiting
        return ready

    @staticmethod
    def _enum_value(value) -> str:
        return getattr(value, "value", value)

    def prepare_actuator_for_step(
        self,
        actuator,
        simulation_time: datetime,
    ) -> None:
        """
        Apply active actuator faults before ActuatorController.advance().

        Restores the actuator's baseline properties when faults recover.
        """
        self._validate_time(simulation_time, "simulation_time")

        actuator_id = actuator.actuator_id

        if actuator_id not in self._actuator_baselines:
            self._actuator_baselines[actuator_id] = {
                "max_rate_per_second": actuator.max_rate_per_second,
                "availability": actuator.availability,
                "fault_active": actuator.fault_active,
            }

        baseline = self._actuator_baselines[actuator_id]

        # Restore baseline first, then apply currently active faults.
        actuator.max_rate_per_second = baseline["max_rate_per_second"]
        actuator.availability = baseline["availability"]
        actuator.fault_active = baseline["fault_active"]

        active_faults = self.get_active_faults(
            target_type="ACTUATOR",
            target_id=actuator_id,
        )

        for fault in active_faults:
            params = fault.parameters
            fault_type = fault.fault_type

            if fault_type == "OFFLINE":
                actuator.availability = DeviceAvailability.OFFLINE
                actuator.fault_active = True

            elif fault_type in {"STUCK", "NO_RESPONSE"}:
                actuator.fault_active = True

            elif fault_type == "DEGRADED":
                factor = float(params.get("rate_factor", 0.25))

                if not 0 < factor <= 1:
                    raise ValueError(
                        "DEGRADED rate_factor must be greater than 0 and at most 1."
                    )

                actuator.max_rate_per_second = (
                    baseline["max_rate_per_second"] * factor
                )

            elif fault_type == "DELAYED":
                delay_seconds = float(params.get("delay_seconds", 10.0))

                if delay_seconds <= 0:
                    raise ValueError("Actuator delay must be positive.")

                elapsed = (
                    simulation_time - fault.start_time
                ).total_seconds()

                if elapsed < delay_seconds:
                    actuator.fault_active = True

            elif fault_type == "INTERMITTENT":
                probability = float(params.get("failure_probability", 0.5))

                if not 0 <= probability <= 1:
                    raise ValueError(
                        "INTERMITTENT failure_probability must be between 0 and 1."
                    )

                if self.random.random() < probability:
                    actuator.fault_active = True
