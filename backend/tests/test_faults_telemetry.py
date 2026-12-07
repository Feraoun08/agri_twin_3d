
from datetime import timedelta
import json

from backend.agritwin.simulation.configuration import (
    load_project_configuration,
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


# ------------------------------------------------------------
# 1. Load configuration
# ------------------------------------------------------------

config = load_project_configuration("config")

simulation = config.simulation
simulation_time = simulation.simulation_time

zone = config.zones["GH01_ZONE_01"]
greenhouse = config.greenhouses["GH_01"]
farm_id = greenhouse.farm_id
greenhouse_id = greenhouse.greenhouse_id

print("=" * 65)
print("STAGE 6 - FAULT INJECTION AND RECOVERY")
print("=" * 65)


# ------------------------------------------------------------
# 2. Generate a clean sensor reading
# ------------------------------------------------------------

environment_model = EnvironmentalModel.from_yaml(
    "config/greenhouse_physics.yaml",
    zone_id=zone.zone_id,
)

state = ZoneClimateState(
    temperature_c=zone.indoor_temperature_c,
    absolute_humidity_kg_per_m3=(
        zone.absolute_humidity_g_m3 / 1000.0
    ),
)

climate = environment_model.derive_reading(state)

sensor_system = VirtualSensorSystem()

sensor = next(
    item
    for item in config.sensors.values()
    if item.zone_id == zone.zone_id
    and item.sensor_type == "air_temperature"
)

clean_readings = sensor_system.read_zone(
    zone_id=zone.zone_id,
    sensors=[sensor],
    climate=climate,
    simulation_time=simulation_time,
)

clean_reading = clean_readings[0]

print("\nOriginal sensor value:")
print(f"{clean_reading.value:.2f} {clean_reading.unit}")


# ------------------------------------------------------------
# 3. Schedule and activate a sensor BIAS fault
# ------------------------------------------------------------

fault_manager = FaultManager(random_seed=42)

fault_manager.schedule_fault(
    fault_id="FAULT_SENSOR_001",
    target_type="SENSOR",
    target_id=sensor.sensor_id,
    fault_type="BIAS",
    start_time=simulation_time,
    duration_seconds=120,
    severity=1.0,
    parameters={
        "bias": 2.0,
    },
)

activation_events = fault_manager.update(simulation_time)

faulty_reading = fault_manager.process_sensor_reading(
    clean_reading
)

print("\nSensor fault:")
print("Activation events:", len(activation_events))
print("Faulty sensor value:")
print(f"{faulty_reading.value:.2f} {faulty_reading.unit}")


# ------------------------------------------------------------
# 4. Schedule an actuator STUCK fault
# ------------------------------------------------------------

actuator = next(
    item
    for item in config.actuators.values()
    if item.zone_id == zone.zone_id
    and item.actuator_type == "window"
)

actuator_controller = ActuatorController()

actuator_controller.command(
    actuator=actuator,
    target_value=80.0,
    command_time=simulation_time,
)

fault_manager.schedule_fault(
    fault_id="FAULT_ACTUATOR_001",
    target_type="ACTUATOR",
    target_id=actuator.actuator_id,
    fault_type="STUCK",
    start_time=simulation_time,
    duration_seconds=60,
    severity=1.0,
)

activation_events += fault_manager.update(simulation_time)

fault_manager.prepare_actuator_for_step(
    actuator,
    simulation_time,
)

initial_actual_value = actuator.actual_value

actual_value = actuator_controller.advance(
    actuator=actuator,
    timestep_seconds=10.0,
    simulation_time=simulation_time + timedelta(seconds=10),
)

print("\nActuator fault:")
print("Commanded value:", actuator.commanded_value)
print("Actual before fault response:", initial_actual_value)
print("Actual after attempted movement:", actual_value)
print("Fault active:", actuator.fault_active)


# ------------------------------------------------------------
# 5. Generate telemetry records
# ------------------------------------------------------------

print("\n" + "=" * 65)
print("STAGE 7 - VERSIONED TELEMETRY")
print("=" * 65)

telemetry = TelemetryBuilder()

# Sensor telemetry
telemetry.build_sensor_record(
    reading=faulty_reading,
    simulation=simulation,
    farm_id=farm_id,
    greenhouse_id=greenhouse_id,
)

# Actuator telemetry
telemetry.build_actuator_record(
    actuator=actuator,
    simulation=simulation,
    farm_id=farm_id,
    greenhouse_id=greenhouse_id,
    simulation_time=simulation_time,
)

# Fault activation telemetry
for event in activation_events:
    telemetry.build_fault_record(
        fault_event=event,
        simulation=simulation,
        farm_id=farm_id,
        greenhouse_id=greenhouse_id,
        zone_id=zone.zone_id,
    )

# Simulation event telemetry
telemetry.build_simulation_event(
    simulation=simulation,
    simulation_time=simulation_time,
    farm_id=farm_id,
    greenhouse_id=greenhouse_id,
    event_name="FAULT_TEST_STARTED",
    details={
        "zone_id": zone.zone_id,
        "test": "sensor_bias_and_actuator_stuck",
    },
)

records = telemetry.get_records()

print("\nGenerated telemetry records:", len(records))

for record in records:
    event_type = getattr(
        record.event_type,
        "value",
        record.event_type,
    )

    print(
        f"{event_type} | "
        f"Device: {record.device_id} | "
        f"Step: {record.step}"
    )


# ------------------------------------------------------------
# 6. Test recovery
# ------------------------------------------------------------

recovery_time = simulation_time + timedelta(seconds=60)

recovery_events = fault_manager.update(recovery_time)

fault_manager.prepare_actuator_for_step(
    actuator,
    recovery_time,
)

recovered_actual_value = actuator_controller.advance(
    actuator=actuator,
    timestep_seconds=10.0,
    simulation_time=recovery_time,
)

print("\nRecovery:")
for event in recovery_events:
    print(event.event_type, "|", event.fault_id)

print("Actuator fault active:", actuator.fault_active)
print("Actuator actual after recovery:", recovered_actual_value)

for event in recovery_events:
    telemetry.build_fault_record(
        fault_event=event,
        simulation=simulation,
        farm_id=farm_id,
        greenhouse_id=greenhouse_id,
        zone_id=zone.zone_id,
    )


# ------------------------------------------------------------
# 7. Serialize telemetry into JSON
# ------------------------------------------------------------

json_lines = telemetry.to_json_lines()

decoded_records = [
    json.loads(line)
    for line in json_lines.splitlines()
    if line.strip()
]

print("\nJSON serialization:")
print("Valid JSON records:", len(decoded_records))
print("Schema version:", decoded_records[0]["schema_version"])

print("\nFirst JSON telemetry record:")
print(json.dumps(decoded_records[0], indent=2, ensure_ascii=False))

print("\nFault and telemetry tests completed.")
