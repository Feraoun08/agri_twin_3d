from backend.agritwin.simulation.environmental_model import (
    EnvironmentalModel,
    ZoneClimateState,
)


model = EnvironmentalModel.from_yaml(
    "config/greenhouse_physics.yaml"
)

# Example initial conditions for one greenhouse zone.
state = ZoneClimateState(
    temperature_c=22.0,
    absolute_humidity_kg_per_m3=0.010,
)

weather = {
    "outdoor_temperature_c": 18.0,
    "outdoor_relative_humidity_pct": 65.0,
    "solar_radiation_w_m2": 150.0,
    "wind_speed_m_s": 2.0,
}

# These are actual actuator positions, not commands.
actual_actuators = {
    "window": 10.0,
    "ventilation_fan": 0.0,
    "heater": 0.0,
    "shade_screen": 0.0,
}

print("INITIAL STATE")
print(model.derive_reading(state))

for step_number in range(1, 11):
    state = model.step(
        state=state,
        weather=weather,
        actual_actuators=actual_actuators,
        zone_volume_m3=500.0,
        crop_transpiration_factor=1.0,
        timestep_seconds=60.0,
    )

    reading = model.derive_reading(state)

    print(
        f"Step {step_number:02d} | "
        f"Temperature: {reading.temperature_c:.2f} °C | "
        f"RH: {reading.relative_humidity_pct:.2f}% | "
        f"VPD: {reading.vpd_kpa:.3f} kPa"
    )