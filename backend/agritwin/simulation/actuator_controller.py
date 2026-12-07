
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone

from backend.agritwin.simulation.domain import (
    Actuator,
    ActuatorState,
)


@dataclass(frozen=True)
class ActuatorCommandResult:
    actuator_id: str
    accepted: bool
    commanded_value: float
    actual_value: float
    message: str


class ActuatorController:
    """
    Controls actuator commands and physical response dynamics.

    The environmental model must use actual_value, never commanded_value.
    """

    @staticmethod
    def _enum_value(value) -> str:
        return getattr(value, "value", value)

    @staticmethod
    def _validate_timestamp(timestamp: datetime) -> None:
        if not isinstance(timestamp, datetime):
            raise TypeError("Timestamp must be a datetime.")

        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError("Timestamp must be timezone-aware.")

    @staticmethod
    def _set_state(actuator: Actuator, state: ActuatorState) -> None:
        actuator.operational_state = state

    def command(
        self,
        actuator: Actuator,
        target_value: float,
        command_time: datetime | None = None,
    ) -> ActuatorCommandResult:
        """
        Request a new actuator target.

        The command does not immediately change actual_value.
        """
        if command_time is None:
            command_time = datetime.now(timezone.utc)

        self._validate_timestamp(command_time)

        try:
            target = float(target_value)
        except (TypeError, ValueError) as exc:
            raise ValueError("Target value must be numeric.") from exc

        if not math.isfinite(target):
            raise ValueError("Target value must be finite.")

        if not actuator.min_value <= target <= actuator.max_value:
            raise ValueError(
                f"Target must be between {actuator.min_value} "
                f"and {actuator.max_value} {actuator.unit}."
            )

        availability = self._enum_value(actuator.availability)

        if availability != "ONLINE":
            return ActuatorCommandResult(
                actuator_id=actuator.actuator_id,
                accepted=False,
                commanded_value=actuator.commanded_value,
                actual_value=actuator.actual_value,
                message="Command rejected: actuator is offline.",
            )

        if actuator.fault_active:
            self._set_state(actuator, ActuatorState.FAULT)

            return ActuatorCommandResult(
                actuator_id=actuator.actuator_id,
                accepted=False,
                commanded_value=actuator.commanded_value,
                actual_value=actuator.actual_value,
                message="Command rejected: actuator has an active fault.",
            )

        actuator.commanded_value = target
        actuator.last_command_at = command_time

        if target > actuator.actual_value:
            self._set_state(actuator, ActuatorState.OPENING)
        elif target < actuator.actual_value:
            self._set_state(actuator, ActuatorState.CLOSING)
        elif target > actuator.min_value:
            self._set_state(actuator, ActuatorState.RUNNING)
        else:
            self._set_state(actuator, ActuatorState.IDLE)

        return ActuatorCommandResult(
            actuator_id=actuator.actuator_id,
            accepted=True,
            commanded_value=actuator.commanded_value,
            actual_value=actuator.actual_value,
            message="Command accepted. Actuator response is in progress.",
        )

    def advance(
        self,
        actuator: Actuator,
        timestep_seconds: float,
        simulation_time: datetime | None = None,
    ) -> float:
        """
        Advance the actuator's actual position by one simulation timestep.

        Response is rate-limited:
        actual change <= max_rate_per_second * timestep_seconds
        """
        if simulation_time is None:
            simulation_time = datetime.now(timezone.utc)

        self._validate_timestamp(simulation_time)

        try:
            dt = float(timestep_seconds)
        except (TypeError, ValueError) as exc:
            raise ValueError("Timestep must be numeric.") from exc

        if not math.isfinite(dt) or dt <= 0:
            raise ValueError("Timestep must be finite and positive.")

        if self._enum_value(actuator.availability) != "ONLINE":
            self._set_state(actuator, ActuatorState.FAULT)
            return actuator.actual_value

        if actuator.fault_active:
            self._set_state(actuator, ActuatorState.FAULT)
            return actuator.actual_value

        actual = float(actuator.actual_value)
        target = float(actuator.commanded_value)
        maximum_rate = float(actuator.max_rate_per_second)

        if not all(math.isfinite(v) for v in (actual, target, maximum_rate)):
            raise ValueError("Actuator values must be finite.")

        if maximum_rate <= 0:
            raise ValueError("Actuator response rate must be positive.")

        if not actuator.min_value <= actual <= actuator.max_value:
            raise ValueError("Actual actuator value is outside its limits.")

        if not actuator.min_value <= target <= actuator.max_value:
            raise ValueError("Commanded actuator value is outside its limits.")

        maximum_change = maximum_rate * dt
        difference = target - actual

        if abs(difference) <= maximum_change:
            next_actual = target
        else:
            next_actual = actual + math.copysign(
                maximum_change,
                difference,
            )

        actuator.actual_value = next_actual

        if next_actual != actual:
            actuator.last_response_at = simulation_time

        if next_actual < target:
            self._set_state(actuator, ActuatorState.OPENING)
        elif next_actual > target:
            self._set_state(actuator, ActuatorState.CLOSING)
        elif next_actual > actuator.min_value:
            self._set_state(actuator, ActuatorState.RUNNING)
        else:
            self._set_state(actuator, ActuatorState.IDLE)

        return actuator.actual_value

    def advance_all(
        self,
        actuators: list[Actuator],
        timestep_seconds: float,
        simulation_time: datetime | None = None,
    ) -> dict[str, float]:
        """Advance all actuators and return their actual positions."""
        return {
            actuator.actuator_id: self.advance(
                actuator,
                timestep_seconds,
                simulation_time,
            )
            for actuator in actuators
        }
