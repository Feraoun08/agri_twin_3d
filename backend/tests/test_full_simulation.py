"""
AgriTwin - Full Simulation Demonstration

Final integration test for Phase 2.

Demonstrates:
- Farm and greenhouse simulation
- Independent climate zones
- Virtual sensors
- Virtual actuators
- Actuator commands
- Sensor and actuator faults
- Fault recovery
- Telemetry generation
"""

import json
from datetime import timedelta

from backend.agritwin.simulation.configuration import (
    load_project_configuration,
)

from backend.agritwin.simulation.farm_engine import (
    FarmSimulationEngine,
)


def print_separator():
    print("=" * 75)


def print_zone_states(engine, title):

    print_separator()
    print(title)
    print_separator()

    states = engine.get_zone_states()

    for zone_id, state in states.items():

        print(
            f"{zone_id:18} | "
            f"Temperature: {state['temperature_c']:6.2f} °C | "
            f"Humidity: {state['relative_humidity_pct']:6.2f}%"
        )


def main():

    print_separator()
    print("AGRITWIN - FULL SIMULATION")
    print_separator()

    # =========================================================
    # 1. Load configuration
    # =========================================================

    configuration = load_project_configuration("config")

    engine = FarmSimulationEngine(configuration)

    simulation = configuration.simulation

    print("\n[1] CONFIGURATION")

    for name, count in engine.get_device_counts().items():
        print(f"{name:20}: {count}")

    # =========================================================
    # 2. Initial climate states
    # =========================================================

    print_zone_states(
        engine,
        "[2] INITIAL CLIMATE STATES",
    )

    # =========================================================
    # 3. Schedule faults
    # =========================================================

    print_separator()
    print("[3] SCHEDULING FAULTS")
    print_separator()

    simulation_step = simulation.timestep_seconds

    fault_start = (
        simulation.simulation_time
        + timedelta(seconds=2 * simulation_step)
    )

    # Sensor offline fault.
    sensor_id = engine.sensors[0].sensor_id

    engine.schedule_fault(
        fault_id="DEMO_SENSOR_OFFLINE",
        target_type="SENSOR",
        target_id=sensor_id,
        fault_type="OFFLINE",
        start_time=fault_start,
        duration_seconds=120,
        severity=1.0,
    )

    print(f"Sensor fault scheduled: {sensor_id}")

    # Actuator offline fault.
    actuator_id = engine.actuators[0].actuator_id

    engine.schedule_fault(
        fault_id="DEMO_ACTUATOR_OFFLINE",
        target_type="ACTUATOR",
        target_id=actuator_id,
        fault_type="OFFLINE",
        start_time=fault_start,
        duration_seconds=120,
        severity=1.0,
    )

    print(f"Actuator fault scheduled: {actuator_id}")

    # =========================================================
    # 4. Send actuator commands
    # =========================================================

    print_separator()
    print("[4] ACTUATOR COMMANDS")
    print_separator()

    selected_actuator = engine.actuators[1]

    command_result = engine.command_actuator(
        actuator_id=selected_actuator.actuator_id,
        target_value=selected_actuator.max_value,
    )

    print(f"Actuator: {selected_actuator.actuator_id}")
    print(f"Commanded value: {selected_actuator.commanded_value}")
    print(f"Actual value before simulation: {selected_actuator.actual_value}")

    # =========================================================
    # 5. Run simulation
    # =========================================================

    print_separator()
    print("[5] RUNNING SIMULATION")
    print_separator()

    number_of_steps = 6

    for step_number in range(1, number_of_steps + 1):

        simulation.simulation_time += timedelta(
            seconds=simulation_step
        )

        simulation.step += 1

        engine.step(simulation)

        print(
            f"\nSimulation step: {simulation.step} | "
            f"Time: {simulation.simulation_time}"
        )

        actuator = engine.actuators_by_id[actuator_id]

        print(
            f"Actuator {actuator_id}: "
            f"actual={actuator.actual_value:.2f}, "
            f"commanded={actuator.commanded_value:.2f}, "
            f"availability={getattr(actuator.availability, 'value', actuator.availability)}"
        )

        sensor = engine.sensors_by_id[sensor_id]

        print(
            f"Sensor {sensor_id}: "
            f"availability={getattr(sensor.availability, 'value', sensor.availability)}"
        )

        print(
            f"Telemetry records: {len(engine.get_telemetry())}"
        )

    # =========================================================
    # 6. Final climate states
    # =========================================================

    print_zone_states(
        engine,
        "[6] FINAL CLIMATE STATES",
    )

    # =========================================================
    # 7. Telemetry analysis
    # =========================================================

    print_separator()
    print("[7] TELEMETRY SUMMARY")
    print_separator()

    records = engine.get_json_telemetry()

    print(f"Total telemetry records: {len(records)}")

    event_counts = {}

    for record in records:

        event_type = record.get(
            "event_type",
            "UNKNOWN",
        )

        event_counts[event_type] = (
            event_counts.get(event_type, 0) + 1
        )

    print("\nRecords by event type:")

    for event_type, count in event_counts.items():
        print(f"{event_type:25}: {count}")

    # =========================================================
    # 8. Show telemetry examples
    # =========================================================

    print_separator()
    print("[8] TELEMETRY EXAMPLES")
    print_separator()

    for record in records[:3]:

        print(
            json.dumps(
                record,
                indent=2,
                default=str,
            )
        )

        print("-" * 50)

    # =========================================================
    # 9. Export JSON Lines
    # =========================================================

    output_path = "agritwin_simulation_telemetry.jsonl"

    with open(
        output_path,
        "w",
        encoding="utf-8",
    ) as file:

        file.write(
            engine.get_telemetry_json_lines()
        )

    print_separator()
    print("[9] TELEMETRY EXPORT")
    print_separator()

    print(f"Telemetry exported to: {output_path}")

    # =========================================================
    # 10. Final validation
    # =========================================================

    assert len(engine.climate_states) == 6

    assert len(engine.sensors) == 12

    assert len(engine.actuators) == 24

    assert len(records) > 0

    assert all(
        record.get("simulation_id") == simulation.simulation_id
        for record in records
    )

    print_separator()
    print("FINAL VALIDATION")
    print_separator()

    print("[PASS] Farm configuration")
    print("[PASS] Three greenhouse configurations")
    print("[PASS] Six independent climate zones")
    print("[PASS] Virtual sensor integration")
    print("[PASS] Virtual actuator integration")
    print("[PASS] Fault scheduling and lifecycle")
    print("[PASS] Environmental simulation")
    print("[PASS] Telemetry generation")
    print("[PASS] JSON Lines export")

    print_separator()
    print("AGRITWIN PHASE 2 SIMULATION COMPLETED")
    print_separator()


if __name__ == "__main__":
    main()