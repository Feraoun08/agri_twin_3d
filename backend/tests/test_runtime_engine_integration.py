import time

from backend.agritwin.simulation.configuration import (
    load_project_configuration,
)
from backend.agritwin.simulation.farm_engine import (
    FarmSimulationEngine,
)
from backend.agritwin.simulation.runtime import (
    SimulationRuntime,
)
from backend.agritwin.simulation.domain import SimulationStatus


ZONE_ID = "GH01_ZONE_01"


def get_telemetry_count(engine):
    """
    Return the telemetry record count if exposed by the engine.
    """
    for name in (
        "telemetry_records",
        "_telemetry_records",
        "telemetry",
    ):
        value = getattr(engine, name, None)

        if isinstance(value, list):
            return len(value)

    return None


print("\n===================================================")
print("TEST 3 - RUNTIME AND FARM ENGINE INTEGRATION")
print("===================================================")

# ---------------------------------------------------
# 1. Initialize configuration and engine
# ---------------------------------------------------

config = load_project_configuration("config")
engine = FarmSimulationEngine(config)

simulation = config.simulation

initial_time = simulation.simulation_time
initial_step = simulation.step

initial_temperature = (
    engine.climate_states[ZONE_ID].temperature_c
)

initial_humidity = (
    engine.climate_states[ZONE_ID].absolute_humidity_kg_per_m3
)

initial_telemetry_count = get_telemetry_count(engine)

# ---------------------------------------------------
# 2. Connect runtime to farm engine
# ---------------------------------------------------

runtime = SimulationRuntime(
    simulation=simulation,
    step_callback=engine.step,
    reset_callback=engine.reset,
    stop_timeout_seconds=5.0,
)

print("\n[INFO] Runtime connected to FarmSimulationEngine.")

# ---------------------------------------------------
# 3. Start and pause runtime
# ---------------------------------------------------

runtime.start()

assert runtime.status == SimulationStatus.RUNNING

runtime.pause()

assert runtime.status == SimulationStatus.PAUSED

print("[PASS] Runtime started and paused successfully.")

# ---------------------------------------------------
# 4. Execute one controlled simulation step
# ---------------------------------------------------

runtime.advance_one_step()

assert runtime.step == initial_step + 1

expected_time = initial_time + (
    simulation.timestep_seconds
    * __import__("datetime").timedelta(seconds=1)
)

assert runtime.simulation_time == expected_time

print("[PASS] Runtime advanced exactly one simulation step.")
print(f"Simulation step: {runtime.step}")
print(f"Simulation time: {runtime.simulation_time}")

# ---------------------------------------------------
# 5. Verify farm engine execution
# ---------------------------------------------------

updated_temperature = (
    engine.climate_states[ZONE_ID].temperature_c
)

updated_humidity = (
    engine.climate_states[ZONE_ID].absolute_humidity_kg_per_m3
)

print("\n========== CLIMATE VERIFICATION ==========")

print(f"Initial temperature: {initial_temperature:.6f} °C")
print(f"Updated temperature: {updated_temperature:.6f} °C")

print(f"Initial absolute humidity: {initial_humidity:.8f}")
print(f"Updated absolute humidity: {updated_humidity:.8f}")

assert updated_temperature != initial_temperature
assert updated_humidity != initial_humidity

print("[PASS] Runtime callback executed the farm engine.")
print("[PASS] Greenhouse temperature was updated.")
print("[PASS] Greenhouse humidity was updated.")

# ---------------------------------------------------
# 6. Verify telemetry generation
# ---------------------------------------------------

updated_telemetry_count = get_telemetry_count(engine)

if (
    initial_telemetry_count is not None
    and updated_telemetry_count is not None
):
    print("\n========== TELEMETRY VERIFICATION ==========")

    print(f"Before: {initial_telemetry_count}")
    print(f"After:  {updated_telemetry_count}")

    assert updated_telemetry_count > initial_telemetry_count

    print("[PASS] Runtime execution generated telemetry.")
else:
    print(
        "[INFO] Telemetry collection is not exposed "
        "through a recognized public list attribute."
    )

# ---------------------------------------------------
# 7. Verify resume and pause
# ---------------------------------------------------

runtime.resume()

assert runtime.status == SimulationStatus.RUNNING

runtime.pause()

assert runtime.status == SimulationStatus.PAUSED

assert runtime.step == initial_step + 1

print("\n[PASS] Runtime resumed and paused successfully.")
print("[PASS] No unintended extra simulation step occurred.")

# ---------------------------------------------------
# 8. Stop runtime
# ---------------------------------------------------

runtime.stop()

assert runtime.status == SimulationStatus.STOPPED
assert not runtime.is_thread_alive

print("[PASS] Runtime stopped successfully.")
print("[PASS] Background worker terminated.")

# ---------------------------------------------------
# 9. Verify reset
# ---------------------------------------------------

runtime.reset()

assert runtime.status == SimulationStatus.STOPPED
assert runtime.step == 0
assert runtime.simulation_time == initial_time

reset_temperature = (
    engine.climate_states[ZONE_ID].temperature_c
)

reset_humidity = (
    engine.climate_states[ZONE_ID].absolute_humidity_kg_per_m3
)

assert abs(reset_temperature - initial_temperature) < 1e-9
assert abs(reset_humidity - initial_humidity) < 1e-9

print("\n========== RESET VERIFICATION ==========")

print(f"Restored step: {runtime.step}")
print(f"Restored time: {runtime.simulation_time}")
print(f"Restored temperature: {reset_temperature:.6f} °C")
print(f"Restored humidity: {reset_humidity:.8f}")

print("[PASS] Simulation clock was restored.")
print("[PASS] Greenhouse climate was restored.")
print("[PASS] Runtime reset completed successfully.")

# ---------------------------------------------------
# FINAL RESULT
# ---------------------------------------------------

print("\n===================================================")
print("TEST 3 COMPLETED SUCCESSFULLY")
print("===================================================")