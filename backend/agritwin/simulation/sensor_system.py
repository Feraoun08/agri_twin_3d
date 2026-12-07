
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable

from backend.agritwin.simulation.domain import DeviceAvailability, Sensor
from backend.agritwin.simulation.environmental_model import ClimateReading


@dataclass(frozen=True)
class SensorReading:
    sensor_id: str
    sensor_type: str
    zone_id: str
    value: float
    unit: str
    simulation_time: datetime
    emitted_at: datetime


class VirtualSensorSystem:
    """
    Converts simulated environmental conditions into virtual sensor readings.

    Sensor faults, noise, drift and communication failures will be added
    in Stage 6. This stage produces clean baseline measurements.
    """

    def __init__(self):
        self._last_readings: dict[str, SensorReading] = {}

    @staticmethod
    def _validate_timestamp(value: datetime, name: str) -> None:
        if not isinstance(value, datetime):
            raise TypeError(f"{name} must be a datetime.")

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(f"{name} must be timezone-aware.")

    @staticmethod
    def _is_online(sensor: Sensor) -> bool:
        availability = getattr(
            sensor,
            "availability",
            DeviceAvailability.ONLINE,
        )
        return getattr(availability, "value", availability) == "ONLINE"

    @staticmethod
    def _resolve_value(
        sensor_type: str,
        climate: ClimateReading,
        additional_values: dict[str, float],
    ) -> float:
        normalized_type = sensor_type.lower()

        climate_values = {
            "air_temperature": climate.temperature_c,
            "temperature": climate.temperature_c,
            "relative_humidity": climate.relative_humidity_pct,
            "humidity": climate.relative_humidity_pct,
        }

        if normalized_type in climate_values:
            return float(climate_values[normalized_type])

        if normalized_type not in additional_values:
            raise ValueError(
                f"No simulated value supplied for sensor type "
                f"'{sensor_type}'. Provide it through additional_values."
            )

        try:
            value = float(additional_values[normalized_type])
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Invalid value supplied for sensor type '{sensor_type}'."
            ) from exc

        if not math.isfinite(value):
            raise ValueError(
                f"Sensor value for '{sensor_type}' must be finite."
            )

        return value

    def read_zone(
        self,
        zone_id: str,
        sensors: Iterable[Sensor],
        climate: ClimateReading,
        simulation_time: datetime,
        additional_values: dict[str, float] | None = None,
    ) -> list[SensorReading]:
        """
        Generate readings for online sensors belonging to one zone.

        additional_values can provide values for sensors such as:
        co2, light_intensity and soil_moisture.
        """
        self._validate_timestamp(simulation_time, "simulation_time")

        additional_values = additional_values or {}
        emitted_at = datetime.now(timezone.utc)

        normalized_additional = {
            str(key).lower(): value
            for key, value in additional_values.items()
        }

        readings: list[SensorReading] = []

        for sensor in sensors:
            if sensor.zone_id != zone_id:
                continue

            if not self._is_online(sensor):
                continue

            value = self._resolve_value(
                sensor.sensor_type,
                climate,
                normalized_additional,
            )

            reading = SensorReading(
                sensor_id=sensor.sensor_id,
                sensor_type=sensor.sensor_type,
                zone_id=sensor.zone_id,
                value=value,
                unit=sensor.unit,
                simulation_time=simulation_time,
                emitted_at=emitted_at,
            )

            self._last_readings[sensor.sensor_id] = reading
            readings.append(reading)

        return readings

    def get_latest_reading(
        self,
        sensor_id: str,
    ) -> SensorReading | None:
        return self._last_readings.get(sensor_id)

    def get_all_latest_readings(self) -> dict[str, SensorReading]:
        return dict(self._last_readings)
