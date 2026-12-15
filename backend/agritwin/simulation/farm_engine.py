"""
AgriTwin - Farm Simulation Engine

Integrates:
- Environmental simulation
- Virtual sensors
- Virtual actuators
- Fault injection and recovery
- Telemetry generation

The engine is independent of the API, database, MQTT and frontend.
"""

from __future__ import annotations

import copy
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.agritwin.simulation.domain import (
    FaultTargetType,
)

from backend.agritwin.simulation.environmental_model import (
    EnvironmentalModel,
    ZoneClimateState,
)

from backend.agritwin.simulation.sensor_system import (
    VirtualSensorSystem,
)

from backend.agritwin.simulation.actuator_controller import (
    ActuatorController,
)

from backend.agritwin.simulation.fault_manager import (
    FaultManager,
)

from backend.agritwin.simulation.telemetry import (
    TelemetryBuilder,
)


class FarmSimulationEngine:
    """
    Coordinates the simulation of all configured farms and greenhouses.

    One engine manages:
    - All configured greenhouses
    - All climate zones
    - All virtual sensors
    - All virtual actuators
    - All scheduled faults
    - All generated telemetry

    The engine receives a Simulation object from SimulationRuntime.
    """

    def __init__(
        self,
        configuration: Any,
        physics_config_path: str | Path = "config/greenhouse_physics.yaml",
    ) -> None:

        self.configuration = configuration
        self.physics_config_path = Path(physics_config_path)

        self.simulation = configuration.simulation

        self.timestep_seconds = float(
            self.simulation.timestep_seconds
        )

        self.random_seed = int(
            self.simulation.random_seed
        )

        if not math.isfinite(self.timestep_seconds):
            raise ValueError("Simulation timestep must be finite.")

        if self.timestep_seconds <= 0:
            raise ValueError("Simulation timestep must be positive.")

        # ---------------------------------------------------------
        # Configuration collections
        # ---------------------------------------------------------

        self.farms = self._to_list(configuration.farms)
        self.greenhouses = self._to_list(configuration.greenhouses)
        self.zones = self._to_list(configuration.zones)
        self.crops = self._to_list(configuration.crops)
        self.weather_stations = self._to_list(
            configuration.weather_stations
        )
        self.sensors = self._to_list(configuration.sensors)
        self.actuators = self._to_list(configuration.actuators)

        # ---------------------------------------------------------
        # Lookup dictionaries
        # ---------------------------------------------------------

        self.farms_by_id = {
            farm.farm_id: farm
            for farm in self.farms
        }

        self.greenhouses_by_id = {
            greenhouse.greenhouse_id: greenhouse
            for greenhouse in self.greenhouses
        }

        self.zones_by_id = {
            zone.zone_id: zone
            for zone in self.zones
        }

        self.crops_by_id = {
            crop.crop_id: crop
            for crop in self.crops
        }

        self.weather_by_id = {
            station.station_id: station
            for station in self.weather_stations
        }

        self.sensors_by_id = {
            sensor.sensor_id: sensor
            for sensor in self.sensors
        }

        self.actuators_by_id = {
            actuator.actuator_id: actuator
            for actuator in self.actuators
        }

        # ---------------------------------------------------------
        # Validate configuration relationships
        # ---------------------------------------------------------

        self._validate_configuration()

        # ---------------------------------------------------------
        # Group devices by zone
        # ---------------------------------------------------------

        self.sensors_by_zone: dict[str, list] = {
            zone.zone_id: []
            for zone in self.zones
        }

        self.actuators_by_zone: dict[str, list] = {
            zone.zone_id: []
            for zone in self.zones
        }

        for sensor in self.sensors:
            self.sensors_by_zone[sensor.zone_id].append(sensor)

        for actuator in self.actuators:
            self.actuators_by_zone[actuator.zone_id].append(actuator)

        # ---------------------------------------------------------
        # Zone relationships
        # ---------------------------------------------------------

        self.greenhouse_by_zone: dict[str, Any] = {}
        self.farm_by_zone: dict[str, Any] = {}
        self.crop_by_zone: dict[str, Any] = {}
        self.weather_station_by_zone: dict[str, Any] = {}

        self._build_zone_relationships()

        # ---------------------------------------------------------
        # Environmental models and climate states
        # ---------------------------------------------------------

        self.environmental_models: dict[str, EnvironmentalModel] = {}
        self.climate_states: dict[str, ZoneClimateState] = {}

        for zone in self.zones:

            model = EnvironmentalModel.from_yaml(
                self.physics_config_path,
                zone_id=zone.zone_id,
            )

            self.environmental_models[zone.zone_id] = model

            self.climate_states[zone.zone_id] = ZoneClimateState(
                temperature_c=float(zone.indoor_temperature_c),
                absolute_humidity_kg_per_m3=(
                    float(zone.absolute_humidity_g_m3) / 1000.0
                ),
            )

        # ---------------------------------------------------------
        # Simulation subsystems
        # ---------------------------------------------------------

        self.sensor_system = VirtualSensorSystem()

        self.actuator_controller = ActuatorController()

        self.fault_manager = FaultManager(
            random_seed=self.random_seed
        )

        self.telemetry = TelemetryBuilder()

        # ---------------------------------------------------------
        # Internal state
        # ---------------------------------------------------------

        self._current_simulation_time = self.simulation.simulation_time

        self._scheduled_faults: list[dict[str, Any]] = []

        # Preserve initial states for reset.
        self._initial_climate_states = copy.deepcopy(
            self.climate_states
        )

        self._initial_sensors = copy.deepcopy(self.sensors)

        self._initial_actuators = copy.deepcopy(self.actuators)

    # =============================================================
    # Configuration helpers
    # =============================================================

    @staticmethod
    def _to_list(collection: Any) -> list:

        if collection is None:
            return []

        if isinstance(collection, dict):
            return list(collection.values())

        return list(collection)

    @staticmethod
    def _enum_value(value: Any) -> str:

        if hasattr(value, "value"):
            return str(value.value).upper()

        return str(value).upper()

    def _validate_configuration(self) -> None:

        if not self.farms:
            raise ValueError("Configuration contains no farms.")

        if not self.greenhouses:
            raise ValueError("Configuration contains no greenhouses.")

        if not self.zones:
            raise ValueError("Configuration contains no climate zones.")

        for zone in self.zones:

            if zone.greenhouse_id not in self.greenhouses_by_id:
                raise ValueError(
                    f"Zone {zone.zone_id} references an unknown "
                    f"greenhouse: {zone.greenhouse_id}"
                )

            if zone.crop_id not in self.crops_by_id:
                raise ValueError(
                    f"Zone {zone.zone_id} references an unknown "
                    f"crop: {zone.crop_id}"
                )

            if float(zone.volume_m3) <= 0:
                raise ValueError(
                    f"Zone {zone.zone_id} has an invalid volume."
                )

        for sensor in self.sensors:

            if sensor.zone_id not in self.zones_by_id:
                raise ValueError(
                    f"Sensor {sensor.sensor_id} references an "
                    f"unknown zone: {sensor.zone_id}"
                )

        for actuator in self.actuators:

            if actuator.zone_id not in self.zones_by_id:
                raise ValueError(
                    f"Actuator {actuator.actuator_id} references "
                    f"an unknown zone: {actuator.zone_id}"
                )

    def _build_zone_relationships(self) -> None:

        for zone in self.zones:

            greenhouse = self.greenhouses_by_id[
                zone.greenhouse_id
            ]

            farm_id = getattr(
                greenhouse,
                "farm_id",
                None,
            )

            if farm_id is None:

                for farm in self.farms:

                    greenhouse_ids = getattr(
                        farm,
                        "greenhouse_ids",
                        [],
                    )

                    if greenhouse.greenhouse_id in greenhouse_ids:
                        farm_id = farm.farm_id
                        break

            if farm_id not in self.farms_by_id:
                raise ValueError(
                    f"Cannot determine farm for zone {zone.zone_id}."
                )

            self.greenhouse_by_zone[zone.zone_id] = greenhouse

            self.farm_by_zone[zone.zone_id] = (
                self.farms_by_id[farm_id]
            )

            self.crop_by_zone[zone.zone_id] = (
                self.crops_by_id[zone.crop_id]
            )

            weather_station_id = getattr(
                greenhouse,
                "weather_station_id",
                None,
            )

            if weather_station_id is None:

                farm = self.farm_by_zone[zone.zone_id]

                weather_station_id = getattr(
                    farm,
                    "weather_station_id",
                    None,
                )

            if weather_station_id not in self.weather_by_id:

                available_stations = [
                    station
                    for station in self.weather_stations
                    if getattr(station, "farm_id", None) == farm_id
                ]

                if len(available_stations) == 1:
                    weather_station = available_stations[0]

                else:
                    raise ValueError(
                        f"Cannot determine weather station for "
                        f"zone {zone.zone_id}."
                    )

            else:

                weather_station = self.weather_by_id[
                    weather_station_id
                ]

            self.weather_station_by_zone[zone.zone_id] = (
                weather_station
            )

    # =============================================================
    # Weather and actuator helpers
    # =============================================================

    def _get_weather(self, zone_id: str) -> dict[str, float]:

        station = self.weather_station_by_zone[zone_id]

        return {
            "outdoor_temperature_c": float(
                station.outdoor_temperature_c
            ),
            "outdoor_relative_humidity_pct": float(
                station.outdoor_relative_humidity_pct
            ),
            "solar_radiation_w_m2": float(
                station.solar_radiation_w_m2
            ),
            "wind_speed_m_s": float(
                station.wind_speed_m_s
            ),
        }

    @staticmethod
    def _normalize_actuator_type(actuator_type: Any) -> str:

        name = str(actuator_type).strip().lower()

        aliases = {
            "window": "window",
            "ventilation_window": "window",
            "ventilation_fan": "ventilation_fan",
            "fan": "ventilation_fan",
            "heater": "heater",
            "heating": "heater",
            "shade": "shade_screen",
            "shade_screen": "shade_screen",
            "screen": "shade_screen",
        }

        return aliases.get(name, name)

    def _get_actual_actuators(
        self,
        zone_id: str,
    ) -> dict[str, float]:

        values = {
            "window": 0.0,
            "ventilation_fan": 0.0,
            "heater": 0.0,
            "shade_screen": 0.0,
        }

        for actuator in self.actuators_by_zone[zone_id]:

            actuator_type = self._normalize_actuator_type(
                actuator.actuator_type
            )

            if actuator_type not in values:
                continue

            actual_value = float(actuator.actual_value)

            if not math.isfinite(actual_value):
                raise ValueError(
                    f"Actuator {actuator.actuator_id} "
                    "has a non-finite actual value."
                )

            values[actuator_type] = actual_value

        return values

    # =============================================================
    # Fault handling
    # =============================================================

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
    ):

        target_type = str(target_type).upper()

        if target_type == "SENSOR":

            if target_id not in self.sensors_by_id:
                raise ValueError(
                    f"Unknown sensor ID: {target_id}"
                )

        elif target_type == "ACTUATOR":

            if target_id not in self.actuators_by_id:
                raise ValueError(
                    f"Unknown actuator ID: {target_id}"
                )

        else:
            raise ValueError(
                "Target type must be SENSOR or ACTUATOR."
            )

        fault = self.fault_manager.schedule_fault(
            fault_id=fault_id,
            target_type=target_type,
            target_id=target_id,
            fault_type=fault_type,
            start_time=start_time,
            duration_seconds=duration_seconds,
            severity=severity,
            parameters=parameters,
        )

        self._scheduled_faults.append({
            "fault_id": fault_id,
            "target_type": target_type,
            "target_id": target_id,
            "fault_type": fault_type,
            "start_time": start_time,
            "duration_seconds": duration_seconds,
            "severity": severity,
            "parameters": copy.deepcopy(parameters or {}),
        })

        return fault

    def _get_fault_location(
        self,
        target_type: str,
        target_id: str,
    ) -> tuple[str, str, str]:

        target_type = str(target_type).upper()

        if target_type == "SENSOR":

            device = self.sensors_by_id[target_id]

        else:

            device = self.actuators_by_id[target_id]

        zone_id = device.zone_id

        farm = self.farm_by_zone[zone_id]
        greenhouse = self.greenhouse_by_zone[zone_id]

        return (
            farm.farm_id,
            greenhouse.greenhouse_id,
            zone_id,
        )

    def _record_fault_events(
        self,
        events: list,
        simulation: Any,
    ) -> None:

        for event in events:

            farm_id, greenhouse_id, zone_id = (
                self._get_fault_location(
                    event.target_type,
                    event.target_id,
                )
            )

            self.telemetry.build_fault_record(
                fault_event=event,
                simulation=simulation,
                farm_id=farm_id,
                greenhouse_id=greenhouse_id,
                zone_id=zone_id,
            )

    # =============================================================
    # Actuator control
    # =============================================================

    def command_actuator(
        self,
        actuator_id: str,
        target_value: float,
        command_time: datetime | None = None,
    ):

        if actuator_id not in self.actuators_by_id:
            raise ValueError(
                f"Unknown actuator ID: {actuator_id}"
            )

        actuator = self.actuators_by_id[actuator_id]

        if command_time is None:
            command_time = self._current_simulation_time

        return self.actuator_controller.command(
            actuator=actuator,
            target_value=target_value,
            command_time=command_time,
        )

    # =============================================================
    # Sensor processing
    # =============================================================

    def _process_sensor_readings(
        self,
        readings: list,
        simulation: Any,
    ) -> None:

        for reading in readings:

            processed_reading = (
                self.fault_manager.process_sensor_reading(
                    reading
                )
            )

            if processed_reading is None:
                continue

            sensor = self.sensors_by_id[
                processed_reading.sensor_id
            ]

            sensor.current_value = processed_reading.value

            sensor.last_reading_at = (
                processed_reading.simulation_time
            )

            zone_id = sensor.zone_id

            farm = self.farm_by_zone[zone_id]
            greenhouse = self.greenhouse_by_zone[zone_id]

            self.telemetry.build_sensor_record(
                reading=processed_reading,
                simulation=simulation,
                farm_id=farm.farm_id,
                greenhouse_id=greenhouse.greenhouse_id,
            )

    def _release_delayed_readings(
        self,
        simulation: Any,
    ) -> None:

        # FaultManager uses emitted_at (wall-clock time) for
        # delayed-reading readiness. Therefore, pass wall-clock UTC.
        current_time = datetime.now(timezone.utc)

        delayed_readings = (
            self.fault_manager.release_delayed_readings(
                current_time
            )
        )

        self._process_sensor_readings(
            delayed_readings,
            simulation,
        )

    # =============================================================
    # Main simulation step
    # =============================================================

    def step(self, simulation: Any) -> None:
        """
        Execute one complete farm simulation step.

        SimulationRuntime calls this method after advancing
        the simulation clock.
        """

        simulation_time = simulation.simulation_time

        self._current_simulation_time = simulation_time

        # ---------------------------------------------------------
        # 1. Update fault lifecycles
        # ---------------------------------------------------------

        fault_events = self.fault_manager.update(
            simulation_time
        )

        self._record_fault_events(
            fault_events,
            simulation,
        )

        # ---------------------------------------------------------
        # 2. Apply actuator faults
        # ---------------------------------------------------------

        for actuator in self.actuators:

            self.fault_manager.prepare_actuator_for_step(
                actuator,
                simulation_time,
            )

        # ---------------------------------------------------------
        # 3. Advance actual actuator positions
        # ---------------------------------------------------------

        self.actuator_controller.advance_all(
            actuators=self.actuators,
            timestep_seconds=self.timestep_seconds,
            simulation_time=simulation_time,
        )

        # ---------------------------------------------------------
        # 4-5. Update every climate zone
        # ---------------------------------------------------------

        for zone in self.zones:

            zone_id = zone.zone_id

            model = self.environmental_models[zone_id]

            state = self.climate_states[zone_id]

            weather = self._get_weather(zone_id)

            actual_actuators = self._get_actual_actuators(
                zone_id
            )

            crop = self.crop_by_zone[zone_id]

            transpiration_factor = float(
                crop.parameters.get(
                    "transpiration_factor",
                    1.0,
                )
            )

            if not math.isfinite(transpiration_factor):
                raise ValueError(
                    f"Invalid transpiration factor for "
                    f"zone {zone_id}."
                )

            updated_state = model.step(
                state=state,
                weather=weather,
                actual_actuators=actual_actuators,
                zone_volume_m3=float(zone.volume_m3),
                crop_transpiration_factor=transpiration_factor,
                timestep_seconds=self.timestep_seconds,
            )

            self.climate_states[zone_id] = updated_state

            # -----------------------------------------------------
            # 6. Derive climate readings
            # -----------------------------------------------------

            climate_reading = model.derive_reading(
                updated_state
            )

            # -----------------------------------------------------
            # 7. Generate virtual sensor readings
            # -----------------------------------------------------

            readings = self.sensor_system.read_zone(
                zone_id=zone_id,
                sensors=self.sensors_by_zone[zone_id],
                climate=climate_reading,
                simulation_time=simulation_time,
            )

            # -----------------------------------------------------
            # 8. Apply sensor faults and record valid readings
            # -----------------------------------------------------

            self._process_sensor_readings(
                readings,
                simulation,
            )

        # ---------------------------------------------------------
        # 9. Release delayed sensor readings
        # ---------------------------------------------------------

        self._release_delayed_readings(
            simulation
        )

        # ---------------------------------------------------------
        # 10. Record actuator telemetry
        # ---------------------------------------------------------

        for actuator in self.actuators:

            zone_id = actuator.zone_id

            farm = self.farm_by_zone[zone_id]

            greenhouse = self.greenhouse_by_zone[zone_id]

            self.telemetry.build_actuator_record(
                actuator=actuator,
                simulation=simulation,
                farm_id=farm.farm_id,
                greenhouse_id=greenhouse.greenhouse_id,
                simulation_time=simulation_time,
            )

    # =============================================================
    # Reset
    # =============================================================

    def reset(self) -> None:
        """
        Restore the engine to its initial state.

        SimulationRuntime resets its own Simulation object.
        This method resets the engine's internal components.
        """

        # Restore climate states.
        self.climate_states = copy.deepcopy(
            self._initial_climate_states
        )

        # Restore sensor properties.
        for sensor, initial_sensor in zip(
            self.sensors,
            self._initial_sensors,
        ):

            for key, value in vars(initial_sensor).items():
                setattr(sensor, key, copy.deepcopy(value))

        # Restore actuator properties.
        for actuator, initial_actuator in zip(
            self.actuators,
            self._initial_actuators,
        ):

            for key, value in vars(initial_actuator).items():
                setattr(actuator, key, copy.deepcopy(value))

        # Recreate sensor system.
        self.sensor_system = VirtualSensorSystem()

        # Recreate actuator controller.
        self.actuator_controller = ActuatorController()

        # Recreate fault manager.
        self.fault_manager = FaultManager(
            random_seed=self.random_seed
        )

        # Restore scheduled faults.
        for fault in self._scheduled_faults:

            self.fault_manager.schedule_fault(
                fault_id=fault["fault_id"],
                target_type=fault["target_type"],
                target_id=fault["target_id"],
                fault_type=fault["fault_type"],
                start_time=fault["start_time"],
                duration_seconds=fault["duration_seconds"],
                severity=fault["severity"],
                parameters=copy.deepcopy(
                    fault["parameters"]
                ),
            )

        # Clear telemetry.
        self.telemetry.clear()

        # Restore initial simulation time.
        self._current_simulation_time = (
            self.simulation.simulation_time
        )

    # =============================================================
    # Telemetry access
    # =============================================================

    def get_telemetry(self) -> list:
        """
        Return generated telemetry records.
        """

        return self.telemetry.get_records()

    def get_json_telemetry(self) -> list:
        """
        Return telemetry records in JSON-compatible form.
        """

        return self.telemetry.get_json_records()

    def get_telemetry_json_lines(self) -> str:
        """
        Return telemetry as JSON Lines.
        """

        return self.telemetry.to_json_lines()

    def clear_telemetry(self) -> None:

        self.telemetry.clear()

    # =============================================================
    # State inspection
    # =============================================================

    def get_zone_states(self) -> dict[str, dict[str, float]]:

        result = {}

        for zone_id, state in self.climate_states.items():

            model = self.environmental_models[zone_id]

            reading = model.derive_reading(state)

            result[zone_id] = {
                "temperature_c": state.temperature_c,
                "absolute_humidity_kg_per_m3": (
                    state.absolute_humidity_kg_per_m3
                ),
                "relative_humidity_pct": (
                    reading.relative_humidity_pct
                ),
            }

        return result

    def get_device_counts(self) -> dict[str, int]:

        return {
            "farms": len(self.farms),
            "greenhouses": len(self.greenhouses),
            "zones": len(self.zones),
            "crops": len(self.crops),
            "weather_stations": len(self.weather_stations),
            "sensors": len(self.sensors),
            "actuators": len(self.actuators),
        }