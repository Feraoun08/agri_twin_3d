
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any



# Common validation helpers


def validate_id(value: str, field_name: str) -> None:
    """Ensure that an entity has a non-empty identifier."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string.")


def validate_aware_datetime(value: datetime, field_name: str) -> None:
    """Require a timezone-aware datetime."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field_name} must be timezone-aware (UTC recommended).")



# Enumerations


class DeviceAvailability(str, Enum):
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"


class ActuatorState(str, Enum):
    IDLE = "IDLE"
    OPENING = "OPENING"
    CLOSING = "CLOSING"
    RUNNING = "RUNNING"
    STOPPED = "STOPPED"
    FAULT = "FAULT"


class SimulationStatus(str, Enum):
    STOPPED = "STOPPED"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    ERROR = "ERROR"


class FaultType(str, Enum):
    # Sensor faults
    STUCK = "STUCK"
    BIAS = "BIAS"
    DRIFT = "DRIFT"
    SPIKE = "SPIKE"
    NOISE = "NOISE"
    DELAYED = "DELAYED"

    # Device availability fault
    OFFLINE = "OFFLINE"

    # Actuator faults
    NO_RESPONSE = "NO_RESPONSE"
    DEGRADED = "DEGRADED"
    INTERMITTENT = "INTERMITTENT"


class FaultTargetType(str, Enum):
    SENSOR = "SENSOR"
    ACTUATOR = "ACTUATOR"


class TelemetryEventType(str, Enum):
    SENSOR_READING = "SENSOR_READING"
    ACTUATOR_STATE = "ACTUATOR_STATE"
    FAULT_EVENT = "FAULT_EVENT"
    SIMULATION_EVENT = "SIMULATION_EVENT"


class DataSource(str, Enum):
    SIMULATOR = "SIMULATOR"
    HISTORICAL = "HISTORICAL"



# Agricultural domain entities


@dataclass
class Crop:
    crop_id: str
    name: str
    growth_stage: str | None = None
    parameters: dict[str, Any] = field(default_factory=dict)
    risk_thresholds: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        validate_id(self.crop_id, "crop_id")
        validate_id(self.name, "crop name")


@dataclass
class ClimateZone:
    zone_id: str
    name: str
    greenhouse_id: str
    crop_id: str
    volume_m3: float
    floor_area_m2: float

    # Initial environmental state
    indoor_temperature_c: float = 22.0
    absolute_humidity_g_m3: float = 10.0

    def __post_init__(self):
        validate_id(self.zone_id, "zone_id")
        validate_id(self.greenhouse_id, "greenhouse_id")
        validate_id(self.crop_id, "crop_id")

        if self.volume_m3 <= 0:
            raise ValueError("Zone volume must be greater than zero.")

        if self.floor_area_m2 <= 0:
            raise ValueError("Zone floor area must be greater than zero.")

        if self.absolute_humidity_g_m3 < 0:
            raise ValueError("Absolute humidity cannot be negative.")


@dataclass
class Greenhouse:
    greenhouse_id: str
    name: str
    farm_id: str
    zone_ids: list[str] = field(default_factory=list)
    weather_station_id: str | None = None

    def __post_init__(self):
        validate_id(self.greenhouse_id, "greenhouse_id")
        validate_id(self.farm_id, "farm_id")


@dataclass
class Farm:
    farm_id: str
    name: str
    greenhouse_ids: list[str] = field(default_factory=list)

    def __post_init__(self):
        validate_id(self.farm_id, "farm_id")
        validate_id(self.name, "farm name")


@dataclass
class WeatherStation:
    station_id: str
    name: str
    farm_id: str

    # Weather readings. None means unavailable, not zero.
    outdoor_temperature_c: float | None = None
    outdoor_relative_humidity_pct: float | None = None
    solar_radiation_w_m2: float | None = None
    wind_speed_m_s: float | None = None
    wind_direction_deg: float | None = None
    rainfall_mm: float | None = None

    def __post_init__(self):
        validate_id(self.station_id, "station_id")
        validate_id(self.farm_id, "farm_id")



# Virtual IoT devices


@dataclass
class Sensor:
    sensor_id: str
    sensor_type: str
    unit: str
    zone_id: str

    availability: DeviceAvailability = DeviceAvailability.ONLINE
    current_value: float | None = None
    last_reading_at: datetime | None = None
    fault_active: bool = False

    def __post_init__(self):
        validate_id(self.sensor_id, "sensor_id")
        validate_id(self.sensor_type, "sensor_type")
        validate_id(self.unit, "unit")
        validate_id(self.zone_id, "zone_id")

        if self.last_reading_at is not None:
            validate_aware_datetime(
                self.last_reading_at, "last_reading_at"
            )


@dataclass
class Actuator:
    actuator_id: str
    actuator_type: str
    unit: str
    zone_id: str

    min_value: float = 0.0
    max_value: float = 100.0
    max_rate_per_second: float = 1.0

    commanded_value: float = 0.0
    actual_value: float = 0.0

    availability: DeviceAvailability = DeviceAvailability.ONLINE
    operational_state: ActuatorState = ActuatorState.IDLE
    fault_active: bool = False

    last_command_at: datetime | None = None
    last_response_at: datetime | None = None

    def __post_init__(self):
        validate_id(self.actuator_id, "actuator_id")
        validate_id(self.actuator_type, "actuator_type")
        validate_id(self.unit, "unit")
        validate_id(self.zone_id, "zone_id")

        if self.min_value >= self.max_value:
            raise ValueError("min_value must be smaller than max_value.")

        if self.max_rate_per_second <= 0:
            raise ValueError("Actuator response rate must be positive.")

        if not self.min_value <= self.commanded_value <= self.max_value:
            raise ValueError("Commanded value is outside actuator limits.")

        if not self.min_value <= self.actual_value <= self.max_value:
            raise ValueError("Actual value is outside actuator limits.")

        if self.last_command_at is not None:
            validate_aware_datetime(self.last_command_at, "last_command_at")

        if self.last_response_at is not None:
            validate_aware_datetime(self.last_response_at, "last_response_at")



# Simulation and fault management entities


@dataclass
class Simulation:
    simulation_id: str
    name: str
    simulation_time: datetime

    status: SimulationStatus = SimulationStatus.STOPPED
    step: int = 0
    timestep_seconds: int = 60
    speed_multiplier: float = 1.0
    random_seed: int = 42

    def __post_init__(self):
        validate_id(self.simulation_id, "simulation_id")
        validate_id(self.name, "simulation name")
        validate_aware_datetime(self.simulation_time, "simulation_time")

        if self.timestep_seconds <= 0:
            raise ValueError("Simulation timestep must be positive.")

        if self.speed_multiplier <= 0:
            raise ValueError("Simulation speed must be positive.")

        if self.step < 0:
            raise ValueError("Simulation step cannot be negative.")


@dataclass
class DeviceFault:
    fault_id: str
    target_device_id: str
    target_type: FaultTargetType
    fault_type: FaultType
    severity: float
    start_time: datetime
    duration_seconds: float
    parameters: dict[str, Any] = field(default_factory=dict)
    active: bool = False

    def __post_init__(self):
        validate_id(self.fault_id, "fault_id")
        validate_id(self.target_device_id, "target_device_id")
        validate_aware_datetime(self.start_time, "start_time")

        if self.severity < 0:
            raise ValueError("Fault severity cannot be negative.")

        if self.duration_seconds <= 0:
            raise ValueError("Fault duration must be positive.")



# Versioned telemetry record



# Versioned telemetry record

@dataclass
class TelemetryRecord:
    schema_version: str
    event_id: str
    simulation_id: str
    simulation_time: datetime
    emitted_at: datetime
    step: int
    source: DataSource
    farm_id: str
    greenhouse_id: str
    zone_id: str | None
    event_type: TelemetryEventType
    payload: dict[str, Any]

    device_id: str | None = None

    def __post_init__(self):
        validate_id(self.schema_version, "schema_version")
        validate_id(self.event_id, "event_id")
        validate_id(self.simulation_id, "simulation_id")
        validate_id(self.farm_id, "farm_id")
        validate_id(self.greenhouse_id, "greenhouse_id")

        if self.zone_id is not None:
            validate_id(self.zone_id, "zone_id")

        if self.device_id is not None:
            validate_id(self.device_id, "device_id")

        validate_aware_datetime(self.simulation_time, "simulation_time")
        validate_aware_datetime(self.emitted_at, "emitted_at")

        if self.step < 0:
            raise ValueError("Telemetry step cannot be negative.")

        if not isinstance(self.payload, dict):
            raise ValueError("Telemetry payload must be a dictionary.")
