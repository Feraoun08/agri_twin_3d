
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


# Physical constant: specific gas constant for water vapour (J/kg/K).
WATER_VAPOUR_GAS_CONSTANT = 461.5


def _require_finite(name: str, value: float) -> float:
    """Convert a numeric input to float and reject NaN or infinity."""
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be numeric.") from exc

    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite.")

    return result


@dataclass(frozen=True)
class ZonePhysicsParameters:
    # Thermal parameters
    thermal_capacity_j_per_k: float
    heat_transfer_coefficient_w_per_k: float
    solar_gain_efficiency: float
    solar_area_m2: float
    heater_power_w: float
    air_density_kg_per_m3: float
    air_specific_heat_j_per_kg_k: float

    # Ventilation parameters
    minimum_air_changes_per_hour: float
    window_air_changes_per_hour: float
    fan_air_changes_per_hour: float
    wind_air_changes_per_hour_per_m_s: float

    # Humidity parameters
    crop_transpiration_kg_per_second: float
    other_moisture_source_kg_per_second: float
    condensation_rate_per_second: float

    # Shading
    shade_effectiveness: float

    def __post_init__(self) -> None:
        positive_fields = (
            "thermal_capacity_j_per_k",
            "heat_transfer_coefficient_w_per_k",
            "solar_area_m2",
            "heater_power_w",
            "air_density_kg_per_m3",
            "air_specific_heat_j_per_kg_k",
        )

        nonnegative_fields = (
            "minimum_air_changes_per_hour",
            "window_air_changes_per_hour",
            "fan_air_changes_per_hour",
            "wind_air_changes_per_hour_per_m_s",
            "crop_transpiration_kg_per_second",
            "other_moisture_source_kg_per_second",
            "condensation_rate_per_second",
        )

        for name in positive_fields:
            value = _require_finite(name, getattr(self, name))
            if value <= 0:
                raise ValueError(f"{name} must be greater than zero.")

        for name in nonnegative_fields:
            value = _require_finite(name, getattr(self, name))
            if value < 0:
                raise ValueError(f"{name} cannot be negative.")

        if not 0 <= self.solar_gain_efficiency <= 1:
            raise ValueError("solar_gain_efficiency must be between 0 and 1.")

        if not 0 <= self.shade_effectiveness <= 1:
            raise ValueError("shade_effectiveness must be between 0 and 1.")


@dataclass
class ZoneClimateState:
    temperature_c: float
    absolute_humidity_kg_per_m3: float


@dataclass(frozen=True)
class ClimateReading:
    temperature_c: float
    absolute_humidity_kg_per_m3: float
    relative_humidity_pct: float
    vpd_kpa: float


class EnvironmentalModel:
    """
    Lumped-parameter greenhouse climate model.

    The model advances one independent climate zone by one timestep.
    Actuator inputs represent ACTUAL positions, not commanded positions.
    """

    def __init__(self, parameters: ZonePhysicsParameters):
        self.parameters = parameters

    @classmethod
    def from_yaml(
        cls,
        config_path: str | Path = "config/greenhouse_physics.yaml",
        zone_id: str | None = None,
    ) -> "EnvironmentalModel":
        path = Path(config_path)

        if not path.exists():
            raise FileNotFoundError(
                f"Physics configuration not found: {path.resolve()}"
            )

        with path.open("r", encoding="utf-8") as file:
            config = yaml.safe_load(file)

        if not isinstance(config, dict):
            raise ValueError("Physics configuration must be a YAML mapping.")

        values = config.get("default_zone_physics")
        if not isinstance(values, dict):
            raise ValueError("Missing default_zone_physics configuration.")

        values = {
            **values.get("thermal", {}),
            **values.get("ventilation", {}),
            **values.get("humidity", {}),
            **values.get("shading", {}),
        }

        overrides = config.get("zone_overrides", {})
        if not isinstance(overrides, dict):
            raise ValueError("zone_overrides must be a YAML mapping.")

        if zone_id and zone_id in overrides:
            zone_override = overrides[zone_id]

            if not isinstance(zone_override, dict):
                raise ValueError(
                    f"Physics override for {zone_id} must be a mapping."
                )

            for section in (
                "thermal",
                "ventilation",
                "humidity",
                "shading",
            ):
                section_values = zone_override.get(section, {})
                if not isinstance(section_values, dict):
                    raise ValueError(
                        f"Invalid {section} override for {zone_id}."
                    )
                values.update(section_values)

        try:
            parameters = ZonePhysicsParameters(**values)
        except TypeError as exc:
            raise ValueError(
                f"Invalid or missing physics parameter: {exc}"
            ) from exc

        return cls(parameters)

    @staticmethod
    def saturation_vapour_pressure_kpa(temperature_c: float) -> float:
        """
        Magnus approximation.

        Returns saturation vapour pressure in kPa.
        """
        temperature_c = _require_finite("temperature_c", temperature_c)

        return 0.61094 * math.exp(
            (17.625 * temperature_c) / (temperature_c + 243.04)
        )

    @classmethod
    def saturation_absolute_humidity_kg_per_m3(
        cls,
        temperature_c: float,
    ) -> float:
        """Convert saturation vapour pressure into kg of water per m³."""
        saturation_kpa = cls.saturation_vapour_pressure_kpa(temperature_c)
        temperature_k = temperature_c + 273.15

        if temperature_k <= 0:
            raise ValueError("Temperature must be above absolute zero.")

        saturation_pa = saturation_kpa * 1000.0

        return saturation_pa / (
            WATER_VAPOUR_GAS_CONSTANT * temperature_k
        )

    @classmethod
    def derive_reading(
        cls,
        state: ZoneClimateState,
    ) -> ClimateReading:
        """Derive RH and VPD from temperature and absolute humidity."""
        temperature = _require_finite(
            "temperature_c", state.temperature_c
        )
        absolute_humidity = _require_finite(
            "absolute_humidity_kg_per_m3",
            state.absolute_humidity_kg_per_m3,
        )

        if temperature <= -243.04:
            raise ValueError("Temperature is outside the Magnus model range.")

        if absolute_humidity < 0:
            raise ValueError("Absolute humidity cannot be negative.")

        temperature_k = temperature + 273.15
        saturation_kpa = cls.saturation_vapour_pressure_kpa(temperature)

        actual_vapour_pressure_pa = (
            absolute_humidity
            * WATER_VAPOUR_GAS_CONSTANT
            * temperature_k
        )

        actual_vapour_pressure_kpa = actual_vapour_pressure_pa / 1000.0

        relative_humidity = (
            actual_vapour_pressure_kpa / saturation_kpa
        ) * 100.0

        vpd = saturation_kpa - actual_vapour_pressure_kpa

        return ClimateReading(
            temperature_c=temperature,
            absolute_humidity_kg_per_m3=absolute_humidity,
            relative_humidity_pct=relative_humidity,
            vpd_kpa=vpd,
        )

    @staticmethod
    def _actuator_fraction(
        actuator_values: dict[str, float],
        actuator_type: str,
    ) -> float:
        """Read an actual actuator percentage and convert it to 0..1."""
        value = _require_finite(
            f"{actuator_type} actual value",
            actuator_values.get(actuator_type, 0.0),
        )

        if not 0 <= value <= 100:
            raise ValueError(
                f"{actuator_type} actual value must be between 0 and 100."
            )

        return value / 100.0

    def _calculate_air_changes_per_second(
        self,
        wind_speed_m_s: float,
        window_fraction: float,
        fan_fraction: float,
    ) -> float:
        p = self.parameters

        air_changes_per_hour = (
            p.minimum_air_changes_per_hour
            + p.window_air_changes_per_hour * window_fraction
            + p.fan_air_changes_per_hour * fan_fraction
            + p.wind_air_changes_per_hour_per_m_s * wind_speed_m_s
        )

        return air_changes_per_hour / 3600.0

    def _validate_timestep_stability(
        self,
        timestep_seconds: float,
        zone_volume_m3: float,
        ventilation_rate_per_second: float,
    ) -> None:
        """
        Conservative explicit-Euler stability check.

        The timestep must not exceed the limit for either the thermal
        or humidity equation.
        """
        p = self.parameters

        thermal_coefficient = (
            p.heat_transfer_coefficient_w_per_k
            + (
                p.air_density_kg_per_m3
                * p.air_specific_heat_j_per_kg_k
                * zone_volume_m3
                * ventilation_rate_per_second
            )
        ) / p.thermal_capacity_j_per_k

        thermal_limit = timestep_seconds * thermal_coefficient

        humidity_coefficient = (
            ventilation_rate_per_second
            + p.condensation_rate_per_second
        )

        humidity_limit = timestep_seconds * humidity_coefficient

        if thermal_limit > 1.0:
            raise ValueError(
                "Timestep is too large for the thermal model. "
                f"Stability factor={thermal_limit:.4f}; maximum is 1.0."
            )

        if humidity_limit > 1.0:
            raise ValueError(
                "Timestep is too large for the humidity model. "
                f"Stability factor={humidity_limit:.4f}; maximum is 1.0."
            )

    def step(
        self,
        state: ZoneClimateState,
        weather: dict[str, float],
        actual_actuators: dict[str, float],
        zone_volume_m3: float,
        crop_transpiration_factor: float,
        timestep_seconds: float,
    ) -> ZoneClimateState:
        """
        Advance one climate zone by one simulation timestep.

        Expected weather keys:
          outdoor_temperature_c
          outdoor_relative_humidity_pct
          solar_radiation_w_m2
          wind_speed_m_s

        Expected actuator keys (values are actual percentages):
          window, ventilation_fan, heater, shade_screen
        """
        p = self.parameters

        dt = _require_finite("timestep_seconds", timestep_seconds)
        volume = _require_finite("zone_volume_m3", zone_volume_m3)
        transpiration_factor = _require_finite(
            "crop_transpiration_factor",
            crop_transpiration_factor,
        )

        if dt <= 0:
            raise ValueError("Timestep must be greater than zero.")

        if volume <= 0:
            raise ValueError("Zone volume must be greater than zero.")

        if transpiration_factor < 0:
            raise ValueError("Crop transpiration factor cannot be negative.")

        indoor_temperature = _require_finite(
            "indoor temperature", state.temperature_c
        )
        indoor_humidity = _require_finite(
            "indoor absolute humidity",
            state.absolute_humidity_kg_per_m3,
        )

        if indoor_temperature <= -243.04:
            raise ValueError("Indoor temperature is outside the model range.")

        if indoor_humidity < 0:
            raise ValueError("Indoor absolute humidity cannot be negative.")

        outdoor_temperature = _require_finite(
            "outdoor_temperature_c",
            weather["outdoor_temperature_c"],
        )
        outdoor_rh = _require_finite(
            "outdoor_relative_humidity_pct",
            weather["outdoor_relative_humidity_pct"],
        )
        solar_radiation = _require_finite(
            "solar_radiation_w_m2",
            weather["solar_radiation_w_m2"],
        )
        wind_speed = _require_finite(
            "wind_speed_m_s",
            weather["wind_speed_m_s"],
        )

        if not 0 <= outdoor_rh <= 100:
            raise ValueError("Outdoor relative humidity must be 0..100%.")

        if solar_radiation < 0 or wind_speed < 0:
            raise ValueError("Solar radiation and wind speed cannot be negative.")

        window = self._actuator_fraction(actual_actuators, "window")
        fan = self._actuator_fraction(
            actual_actuators, "ventilation_fan"
        )
        heater = self._actuator_fraction(actual_actuators, "heater")
        shade = self._actuator_fraction(
            actual_actuators, "shade_screen"
        )

        ventilation_rate = self._calculate_air_changes_per_second(
            wind_speed,
            window,
            fan,
        )

        self._validate_timestep_stability(
            dt,
            volume,
            ventilation_rate,
        )

        # ------------------------------------------------------------
        # 1. Temperature model
        # ------------------------------------------------------------

        heat_transfer_w = (
            p.heat_transfer_coefficient_w_per_k
            * (outdoor_temperature - indoor_temperature)
        )

        solar_gain_w = (
            p.solar_gain_efficiency
            * p.solar_area_m2
            * solar_radiation
            * (1.0 - p.shade_effectiveness * shade)
        )

        heater_gain_w = p.heater_power_w * heater

        ventilation_heat_loss_w = (
            p.air_density_kg_per_m3
            * p.air_specific_heat_j_per_kg_k
            * volume
            * ventilation_rate
            * (indoor_temperature - outdoor_temperature)
        )

        net_heat_w = (
            heat_transfer_w
            + solar_gain_w
            + heater_gain_w
            - ventilation_heat_loss_w
        )

        temperature_rate_c_per_second = (
            net_heat_w / p.thermal_capacity_j_per_k
        )

        next_temperature = (
            indoor_temperature + temperature_rate_c_per_second * dt
        )

        # ------------------------------------------------------------
        # 2. Humidity model
        # ------------------------------------------------------------

        outdoor_saturation_kpa = self.saturation_vapour_pressure_kpa(
            outdoor_temperature
        )

        outdoor_temperature_k = outdoor_temperature + 273.15

        outdoor_absolute_humidity = (
            outdoor_rh / 100.0
            * outdoor_saturation_kpa
            * 1000.0
            / (
                WATER_VAPOUR_GAS_CONSTANT
                * outdoor_temperature_k
            )
        )

        crop_moisture_source = (
            p.crop_transpiration_kg_per_second
            * transpiration_factor
        )

        total_moisture_source = (
            crop_moisture_source
            + p.other_moisture_source_kg_per_second
        )

        moisture_from_crops_per_m3_per_second = (
            total_moisture_source / volume
        )

        ventilation_moisture_loss = (
            ventilation_rate
            * (indoor_humidity - outdoor_absolute_humidity)
        )

        saturation_humidity = (
            self.saturation_absolute_humidity_kg_per_m3(
                indoor_temperature
            )
        )

        condensation_loss = (
            p.condensation_rate_per_second
            * max(indoor_humidity - saturation_humidity, 0.0)
        )

        humidity_rate = (
            moisture_from_crops_per_m3_per_second
            - ventilation_moisture_loss
            - condensation_loss
        )

        next_humidity = indoor_humidity + humidity_rate * dt

        if not math.isfinite(next_temperature):
            raise ArithmeticError("Temperature calculation became non-finite.")

        if not math.isfinite(next_humidity) or next_humidity < 0:
            raise ArithmeticError(
                "Humidity calculation produced an invalid state."
            )

        return ZoneClimateState(
            temperature_c=next_temperature,
            absolute_humidity_kg_per_m3=next_humidity,
        )
