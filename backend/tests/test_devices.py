
from datetime import timedelta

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


# ------------------------------------------------------------
# 1. Load project configuration
# ------------------------------------------------------------

config = load_project_configuration("config")

zone = config.zones["GH01_ZONE_01"]

print("=" * 60)
print("STAGE 4 - VIRTUAL SENSOR SYSTEM")
print("=" * 60)

# ------------------------------------------------------------
# 2. Calculate the current environmental conditions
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

# ------------------------------------------------------------
# 3. Generate virtual sensor readings
# ------------------------------------------------------------

sensor_system = VirtualSensorSystem()

simulation_time = config.simulation.simulation_time

zone_sensors = list(config.sensors.values())

readings = sensor_system.read_zone(
    zone_id=zone.zone_id,
    sensors=zone_sensors,
    climate=climate,
    simulation_time=simulation_time,
)

for reading in readings:
    print(
        f"{reading.sensor_id} | "
        f"{reading.sensor_type} | "
        f"{reading.value:.2f} {reading.unit} | "
        f"Zone: {reading.zone_id}"
    )

print(f"\nGenerated readings: {len(readings)}")

# ------------------------------------------------------------
# 4. Test actuator command and response
# ------------------------------------------------------------

print("\n" + "=" * 60)
print("STAGE 5 - ACTUATOR DYNAMICS")
print("=" * 60)

actuator_controller = ActuatorController()

window = next(
    actuator
    for actuator in config.actuators.values()
    if actuator.zone_id == zone.zone_id
    and actuator.actuator_type == "window"
)

print("Selected actuator:", window.actuator_id)
print("Initial actual value:", window.actual_value)

command_result = actuator_controller.command(
    actuator=window,
    target_value=80.0,
    command_time=simulation_time,
)

print("\nCommand result:")
print(command_result)

# Advance the actuator by ten seconds, five times.
for step in range(1, 6):
    simulation_time += timedelta(seconds=10)

    actual_value = actuator_controller.advance(
        actuator=window,
        timestep_seconds=10.0,
        simulation_time=simulation_time,
    )

    print(
        f"Step {step} | "
        f"Commanded: {window.commanded_value:.1f}% | "
        f"Actual: {actual_value:.1f}% | "
        f"State: {window.operational_state.value}"
    )

print("\nFinal actuator state:")
print("Commanded:", window.commanded_value)
print("Actual:", window.actual_value)
print("Operational state:", window.operational_state)
print("\nDevice tests completed.")
