from backend.agritwin.simulation.configuration import load_project_configuration
from backend.agritwin.simulation.farm_engine import FarmSimulationEngine


def test_actuator_gradual_movement():
    print("\n" + "=" * 60)
    print("TEST 1 - MULTI-STEP ACTUATOR MOVEMENT")
    print("=" * 60)

    # Initialize a fresh simulation engine.
    config = load_project_configuration("config")
    engine = FarmSimulationEngine(config)

    actuator_id = "WINDOW_T01"
    actuator = engine.actuators_by_id[actuator_id]

    # Use a deliberately restrictive rate for this test only.
    actuator.max_rate_per_second = 0.5

    initial_value = actuator.actual_value
    target_value = 100.0
    max_change_per_step = (
        actuator.max_rate_per_second * engine.timestep_seconds
    )

    print(f"\nActuator: {actuator_id}")
    print(f"Initial position: {initial_value}%")
    print(f"Target position: {target_value}%")
    print(f"Maximum change per step: {max_change_per_step}%")

    # Issue the command.
    result = engine.command_actuator(actuator_id, target_value)
    print("\nCommand result:", result)

    previous_value = actuator.actual_value
    observed_values = []

    # Advance the real simulation engine.
    for step_number in range(1, 6):
        engine.step(config.simulation)

        current_value = actuator.actual_value
        observed_values.append(current_value)

        movement = current_value - previous_value

        print(
            f"Step {step_number}: "
            f"actual={current_value:.2f}% | "
            f"movement={movement:.2f}% | "
            f"commanded={actuator.commanded_value:.2f}%"
        )

        # Verify that the actuator never exceeds its movement rate.
        assert abs(movement) <= max_change_per_step + 1e-9, (
            f"Movement rate exceeded at step {step_number}: "
            f"{movement}% > {max_change_per_step}%"
        )

        previous_value = current_value

        if current_value == target_value:
            break

    # Verify gradual movement.
    assert len(observed_values) >= 2, (
        "Actuator reached its target without multiple simulation steps."
    )

    assert observed_values[0] < target_value, (
        "Actuator reached its target immediately."
    )

    assert all(
        observed_values[i] > observed_values[i - 1]
        for i in range(1, len(observed_values))
    ), "Actuator did not move progressively toward its target."

    assert actuator.actual_value == target_value, (
        "Actuator did not eventually reach its target."
    )

    print("\n[PASS] Actuator moved gradually across multiple steps.")
    print("[PASS] Movement respected the configured rate limit.")
    print("[PASS] Actuator eventually reached its target.")
    print("\nTEST 1 COMPLETED SUCCESSFULLY")


if __name__ == "__main__":
    test_actuator_gradual_movement()
