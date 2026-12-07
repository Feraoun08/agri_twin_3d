
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from backend.agritwin.simulation.domain import (
    Actuator,
    Crop,
    Farm,
    Greenhouse,
    ClimateZone,
    Sensor,
    Simulation,
    WeatherStation,
)



# Configuration container


@dataclass
class ProjectConfiguration:
    simulation: Simulation

    farms: dict[str, Farm]
    greenhouses: dict[str, Greenhouse]
    zones: dict[str, ClimateZone]
    crops: dict[str, Crop]

    weather_stations: dict[str, WeatherStation]
    sensors: dict[str, Sensor]
    actuators: dict[str, Actuator]



# YAML loading helpers


def load_yaml_file(path: Path) -> dict[str, Any]:
    """Load a YAML file and ensure its root is a dictionary."""

    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file)

    if not isinstance(data, dict):
        raise ValueError(
            f"Configuration file must contain a YAML dictionary: {path}"
        )

    return data


def require_list(data: dict, key: str, source: str) -> list:
    value = data.get(key)

    if not isinstance(value, list):
        raise ValueError(
            f"'{key}' must be a list in {source}."
        )

    return value


def require_dict(data: dict, key: str, source: str) -> dict:
    value = data.get(key)

    if not isinstance(value, dict):
        raise ValueError(
            f"'{key}' must be a dictionary in {source}."
        )

    return value


def parse_datetime(value: Any) -> datetime:
    """Parse an ISO timestamp and require timezone information."""

    if isinstance(value, datetime):
        result = value
    elif isinstance(value, str):
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    else:
        raise ValueError("Simulation start_time must be an ISO datetime.")

    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError(
            "Simulation start_time must include a timezone, preferably UTC."
        )

    return result


def register_unique(
    collection: dict,
    identifier: str,
    item: Any,
    entity_type: str,
) -> None:
    """Register an entity and reject duplicate identifiers."""

    if identifier in collection:
        raise ValueError(
            f"Duplicate {entity_type} identifier: {identifier}"
        )

    collection[identifier] = item



# Main configuration loader


def load_project_configuration(
    config_dir: str | Path = "config",
) -> ProjectConfiguration:
    """
    Load and validate the complete AgriTwin configuration.

    The function creates domain objects from YAML files.
    It does not start the simulation.
    """

    config_path = Path(config_dir)

    
    # 1. Load configuration files
    

    simulation_data = load_yaml_file(
        config_path / "simulation.yaml"
    )

    crops_data = load_yaml_file(
        config_path / "crops.yaml"
    )

    farms_data = load_yaml_file(
        config_path / "farms.yaml"
    )

    device_types_data = load_yaml_file(
        config_path / "device_types.yaml"
    )

    weather_data = load_yaml_file(
        config_path / "weather" / "default_weather.yaml"
    )

    
    # 2. Build simulation configuration
    

    simulation_settings = require_dict(
        simulation_data,
        "simulation",
        "simulation.yaml",
    )

    simulation = Simulation(
        simulation_id=simulation_settings["simulation_id"],
        name=simulation_settings["name"],
        simulation_time=parse_datetime(
            simulation_settings["start_time"]
        ),
        timestep_seconds=int(
            simulation_settings.get("timestep_seconds", 60)
        ),
        speed_multiplier=float(
            simulation_settings.get("speed_multiplier", 1.0)
        ),
        random_seed=int(
            simulation_settings.get("random_seed", 42)
        ),
    )

    
    # 3. Build crops
    

    crops: dict[str, Crop] = {}

    for crop_data in require_list(
        crops_data,
        "crops",
        "crops.yaml",
    ):
        if not isinstance(crop_data, dict):
            raise ValueError("Each crop entry must be a dictionary.")

        crop = Crop(
            crop_id=crop_data["crop_id"],
            name=crop_data["name"],
            growth_stage=crop_data.get("growth_stage"),
            parameters=crop_data.get("parameters", {}),
            risk_thresholds=crop_data.get("risk_thresholds", {}),
        )

        register_unique(
            crops,
            crop.crop_id,
            crop,
            "crop",
        )

    
    # 4. Build device type definitions
    

    sensor_types = device_types_data.get("sensor_types", [])
    actuator_types = require_dict(
        device_types_data,
        "actuator_types",
        "device_types.yaml",
    )

    if not isinstance(sensor_types, list):
        raise ValueError("'sensor_types' must be a list.")

    
    # 5. Build weather station
    

    weather_settings = require_dict(
        weather_data,
        "weather",
        "default_weather.yaml",
    )

    weather_conditions = require_dict(
        weather_settings,
        "initial_conditions",
        "default_weather.yaml",
    )

    weather_station = WeatherStation(
        station_id=weather_settings["station_id"],
        name=weather_settings["name"],
        farm_id=weather_settings["farm_id"],
        outdoor_temperature_c=weather_conditions.get(
            "outdoor_temperature_c"
        ),
        outdoor_relative_humidity_pct=weather_conditions.get(
            "outdoor_relative_humidity_pct"
        ),
        solar_radiation_w_m2=weather_conditions.get(
            "solar_radiation_w_m2"
        ),
        wind_speed_m_s=weather_conditions.get(
            "wind_speed_m_s"
        ),
        wind_direction_deg=weather_conditions.get(
            "wind_direction_deg"
        ),
        rainfall_mm=weather_conditions.get(
            "rainfall_mm"
        ),
    )

    weather_stations = {
        weather_station.station_id: weather_station
    }

    
    # 6. Prepare entity collections
    

    farms: dict[str, Farm] = {}
    greenhouses: dict[str, Greenhouse] = {}
    zones: dict[str, ClimateZone] = {}

    sensors: dict[str, Sensor] = {}
    actuators: dict[str, Actuator] = {}

    all_device_ids: set[str] = set()

    
    # 7. Build farms, greenhouses and climate zones
    

    for farm_data in require_list(
        farms_data,
        "farms",
        "farms.yaml",
    ):
        if not isinstance(farm_data, dict):
            raise ValueError("Each farm entry must be a dictionary.")

        farm = Farm(
            farm_id=farm_data["farm_id"],
            name=farm_data["name"],
        )

        register_unique(
            farms,
            farm.farm_id,
            farm,
            "farm",
        )

        greenhouse_entries = require_list(
            farm_data,
            "greenhouses",
            f"farm {farm.farm_id}",
        )

        for greenhouse_data in greenhouse_entries:

            greenhouse = Greenhouse(
                greenhouse_id=greenhouse_data["greenhouse_id"],
                name=greenhouse_data["name"],
                farm_id=farm.farm_id,
                weather_station_id=greenhouse_data.get(
                    "weather_station_id"
                ),
            )

            register_unique(
                greenhouses,
                greenhouse.greenhouse_id,
                greenhouse,
                "greenhouse",
            )

            farm.greenhouse_ids.append(
                greenhouse.greenhouse_id
            )

            # ------------------------------------------------
            # Build zones
            # ------------------------------------------------

            zone_entries = require_list(
                greenhouse_data,
                "zones",
                f"greenhouse {greenhouse.greenhouse_id}",
            )

            for zone_data in zone_entries:

                initial_conditions = zone_data.get(
                    "initial_conditions", {}
                )

                zone = ClimateZone(
                    zone_id=zone_data["zone_id"],
                    name=zone_data["name"],
                    greenhouse_id=greenhouse.greenhouse_id,
                    crop_id=zone_data["crop_id"],
                    volume_m3=float(zone_data["volume_m3"]),
                    floor_area_m2=float(zone_data["floor_area_m2"]),
                    indoor_temperature_c=float(
                        initial_conditions.get(
                            "indoor_temperature_c", 22.0
                        )
                    ),
                    absolute_humidity_g_m3=float(
                        initial_conditions.get(
                            "absolute_humidity_g_m3", 10.0
                        )
                    ),
                )

                register_unique(
                    zones,
                    zone.zone_id,
                    zone,
                    "zone",
                )

                greenhouse.zone_ids.append(zone.zone_id)

                # --------------------------------------------
                # Build sensors
                # --------------------------------------------

                for sensor_data in zone_data.get("sensors", []):

                    sensor_type = sensor_data["sensor_type"]

                    if sensor_type not in sensor_types:
                        raise ValueError(
                            f"Unsupported sensor type '{sensor_type}' "
                            f"in zone {zone.zone_id}."
                        )

                    sensor = Sensor(
                        sensor_id=sensor_data["sensor_id"],
                        sensor_type=sensor_type,
                        unit=sensor_data["unit"],
                        zone_id=zone.zone_id,
                    )

                    if sensor.sensor_id in all_device_ids:
                        raise ValueError(
                            f"Duplicate device ID: {sensor.sensor_id}"
                        )

                    all_device_ids.add(sensor.sensor_id)

                    register_unique(
                        sensors,
                        sensor.sensor_id,
                        sensor,
                        "sensor",
                    )

                # --------------------------------------------
                # Build actuators
                # --------------------------------------------

                for actuator_data in zone_data.get("actuators", []):

                    actuator_type = actuator_data["actuator_type"]

                    if actuator_type not in actuator_types:
                        raise ValueError(
                            f"Unsupported actuator type "
                            f"'{actuator_type}' in zone {zone.zone_id}."
                        )

                    type_settings = actuator_types[actuator_type]

                    actuator = Actuator(
                        actuator_id=actuator_data["actuator_id"],
                        actuator_type=actuator_type,
                        unit=type_settings["unit"],
                        zone_id=zone.zone_id,
                        min_value=float(type_settings["min_value"]),
                        max_value=float(type_settings["max_value"]),
                        max_rate_per_second=float(
                            type_settings["max_rate_per_second"]
                        ),
                        commanded_value=float(
                            actuator_data.get("commanded_value", 0)
                        ),
                        actual_value=float(
                            actuator_data.get("actual_value", 0)
                        ),
                    )

                    if actuator.actuator_id in all_device_ids:
                        raise ValueError(
                            f"Duplicate device ID: {actuator.actuator_id}"
                        )

                    all_device_ids.add(actuator.actuator_id)

                    register_unique(
                        actuators,
                        actuator.actuator_id,
                        actuator,
                        "actuator",
                    )

    
    # 8. Validate entity relationships
    

    for zone in zones.values():
        if zone.crop_id not in crops:
            raise ValueError(
                f"Zone '{zone.zone_id}' references unknown crop "
                f"'{zone.crop_id}'."
            )

    for greenhouse in greenhouses.values():

        if greenhouse.farm_id not in farms:
            raise ValueError(
                f"Greenhouse '{greenhouse.greenhouse_id}' "
                f"references unknown farm '{greenhouse.farm_id}'."
            )

        if greenhouse.weather_station_id is not None:
            if greenhouse.weather_station_id not in weather_stations:
                raise ValueError(
                    f"Greenhouse '{greenhouse.greenhouse_id}' "
                    f"references unknown weather station "
                    f"'{greenhouse.weather_station_id}'."
                )

    for station in weather_stations.values():
        if station.farm_id not in farms:
            raise ValueError(
                f"Weather station '{station.station_id}' "
                f"references unknown farm '{station.farm_id}'."
            )

    
    # 9. Return complete project configuration
    

    return ProjectConfiguration(
        simulation=simulation,
        farms=farms,
        greenhouses=greenhouses,
        zones=zones,
        crops=crops,
        weather_stations=weather_stations,
        sensors=sensors,
        actuators=actuators,
    )
