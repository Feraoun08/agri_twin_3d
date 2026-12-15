from backend.agritwin.simulation.configuration import load_project_configuration
from backend.agritwin.simulation.farm_engine import FarmSimulationEngine


ACTUATOR_ID = "WINDOW_T01"
ZONE_ID = "GH01_ZONE_01"
TARGET_POSITION = 100.0
TEST_MOVEMENT_RATE = 0.5  # 30% movement during a 60-second step


def create_simulation():
    config = load_project_configuration("config")
    engine = FarmSimulationEngine(config)
    return config, engine


print("\n========== TEST 2: ACTUATOR CLIMATE EFFECT ==========")

# Create two independent simulations with identical initial conditions.
config_closed, engine_closed = create_simulation()
config_open, engine_open = create_simulation()

# Retrieve the corresponding actuators.
closed_actuator = engine_closed.actuators_by_id[ACTUATOR_ID]
open_actuator = engine_open.actuators_by_id[ACTUATOR_ID]

# Limit movement in the second simulation.
open_actuator.max_rate_per_second = TEST_MOVEMENT_RATE

# Record initial conditions.
initial_closed = engine_closed.climate_states[ZONE_ID]
initial_open = engine_open.climate_states[ZONE_ID]

assert initial_closed.temperature_c == initial_open.temperature_c
assert (
    initial_closed.absolute_humidity_kg_per_m3
    == initial_open.absolute_humidity_kg_per_m3
)

print("\nInitial climate:")
print(f"Temperature: {initial_closed.temperature_c:.4f} °C")
print(
    "Absolute humidity: "
    f"{initial_closed.absolute_humidity_kg_per_m3:.6f} kg/m³"
)

# Simulation A: Keep the window closed.
print("\n--- Simulation A: Window closed ---")
engine_closed.step(config_closed.simulation)

# Simulation B: Command the window to open.
print("\n--- Simulation B: Window commanded to 100% ---")
engine_open.command_actuator(ACTUATOR_ID, TARGET_POSITION)

engine_open.step(config_open.simulation)

# Inspect actual and commanded actuator positions.
print("\n========== ACTUATOR VERIFICATION ==========")

print(
    f"Closed simulation: "
    f"commanded={closed_actuator.commanded_value:.2f}% | "
    f"actual={closed_actuator.actual_value:.2f}%"
)

print(
    f"Opening simulation: "
    f"commanded={open_actuator.commanded_value:.2f}% | "
    f"actual={open_actuator.actual_value:.2f}%"
)

# Inspect resulting climate.
closed_state = engine_closed.climate_states[ZONE_ID]
open_state = engine_open.climate_states[ZONE_ID]

print("\n========== CLIMATE RESULTS ==========")

print("\nWindow closed:")
print(f"Temperature: {closed_state.temperature_c:.6f} °C")
print(
    "Absolute humidity: "
    f"{closed_state.absolute_humidity_kg_per_m3:.8f} kg/m³"
)

print("\nWindow opening:")
print(f"Temperature: {open_state.temperature_c:.6f} °C")
print(
    "Absolute humidity: "
    f"{open_state.absolute_humidity_kg_per_m3:.8f} kg/m³"
)

temperature_difference = (
    open_state.temperature_c - closed_state.temperature_c
)

humidity_difference = (
    open_state.absolute_humidity_kg_per_m3
    - closed_state.absolute_humidity_kg_per_m3
)

print("\n========== DIFFERENCES ==========")
print(f"Temperature difference: {temperature_difference:.8f} °C")
print(f"Humidity difference: {humidity_difference:.10f} kg/m³")

# Assertions.
assert open_actuator.commanded_value == TARGET_POSITION
assert abs(open_actuator.actual_value - 30.0) < 1e-6

assert closed_actuator.actual_value == 0.0

assert abs(temperature_difference) > 1e-8, (
    "Opening the window did not produce a measurable temperature effect."
)

assert abs(humidity_difference) > 1e-10, (
    "Opening the window did not produce a measurable humidity effect."
)

print("\n[PASS] The actuator command was registered.")
print("[PASS] Actual actuator movement was limited to 30%.")
print("[PASS] The closed simulation kept its window at 0%.")
print("[PASS] Window position affected greenhouse temperature.")
print("[PASS] Window position affected greenhouse humidity.")

print("\nTEST 2 COMPLETED SUCCESSFULLY")