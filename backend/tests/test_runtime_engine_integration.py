from datetime import timedelta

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
from backend.agritwin.communication import (
    MQTTCommunicationService,
)


ZONE_ID = "GH01_ZONE_01"


def run_test():

    print("\n===================================================")
    print("TEST - RUNTIME, FARM ENGINE AND MQTT INTEGRATION")
    print("===================================================")

    config = load_project_configuration("config")
    engine = FarmSimulationEngine(config)

    simulation = config.simulation

    initial_time = simulation.simulation_time
    initial_step = simulation.step

    initial_temperature = (
        engine.climate_states[ZONE_ID].temperature_c
    )

    initial_humidity = (
        engine.climate_states[
            ZONE_ID
        ].absolute_humidity_kg_per_m3
    )

    service = MQTTCommunicationService(
        engine=engine,
        config_path="config/mqtt.yaml",
    )

    runtime = SimulationRuntime(
        simulation=simulation,
        step_callback=service.adapter.step,
        reset_callback=service.adapter.reset,
        stop_timeout_seconds=5.0,
    )

    try:

        # ---------------------------------------------------
        # 1. Start MQTT communication
        # ---------------------------------------------------

        service.start()

        assert service.is_running
        assert service.mqtt_client.is_connected

        print("\n[PASS] MQTT communication service started.")
        print("[INFO] MQTT broker connection established.")

        # ---------------------------------------------------
        # 2. Start and pause simulation runtime
        # ---------------------------------------------------

        runtime.start()

        assert runtime.status == SimulationStatus.RUNNING

        runtime.pause()

        assert runtime.status == SimulationStatus.PAUSED

        print("[PASS] Simulation runtime started and paused.")

        # ---------------------------------------------------
        # 3. Execute one controlled simulation step
        # ---------------------------------------------------

        runtime.advance_one_step()

        assert runtime.step == initial_step + 1

        expected_time = initial_time + timedelta(
            seconds=simulation.timestep_seconds
        )

        assert runtime.simulation_time == expected_time

        print("[PASS] Runtime advanced exactly one simulation step.")

        # ---------------------------------------------------
        # 4. Verify environmental simulation
        # ---------------------------------------------------

        updated_temperature = (
            engine.climate_states[ZONE_ID].temperature_c
        )

        updated_humidity = (
            engine.climate_states[
                ZONE_ID
            ].absolute_humidity_kg_per_m3
        )

        assert updated_temperature != initial_temperature
        assert updated_humidity != initial_humidity

        print("\n========== CLIMATE VERIFICATION ==========")

        print(
            f"Initial temperature: {initial_temperature:.6f} °C"
        )
        print(
            f"Updated temperature: {updated_temperature:.6f} °C"
        )

        print(
            f"Initial absolute humidity: {initial_humidity:.8f}"
        )
        print(
            f"Updated absolute humidity: {updated_humidity:.8f}"
        )

        print("[PASS] Farm engine executed through the adapter.")

        # ---------------------------------------------------
        # 5. Verify telemetry reached publisher queue
        # ---------------------------------------------------

        publisher_stats = (
            service.telemetry_publisher.get_statistics()
        )

        print("\n========== MQTT TELEMETRY ==========")
        print(publisher_stats)

        assert publisher_stats["enqueued"] > 0

        print("[PASS] Simulation telemetry entered MQTT queue.")

        # ---------------------------------------------------
        # 6. Verify runtime resume and pause
        # ---------------------------------------------------

        runtime.resume()

        assert runtime.status == SimulationStatus.RUNNING

        runtime.pause()

        assert runtime.status == SimulationStatus.PAUSED

        assert runtime.step == initial_step + 1

        print("[PASS] Runtime resumed and paused successfully.")

        # ---------------------------------------------------
        # 7. Stop runtime
        # ---------------------------------------------------

        runtime.stop()

        assert runtime.status == SimulationStatus.STOPPED
        assert not runtime.is_thread_alive

        print("[PASS] Runtime stopped successfully.")

        # ---------------------------------------------------
        # 8. Reset simulation
        # ---------------------------------------------------

        runtime.reset()

        assert runtime.status == SimulationStatus.STOPPED
        assert runtime.step == 0
        assert runtime.simulation_time == initial_time

        reset_temperature = (
            engine.climate_states[ZONE_ID].temperature_c
        )

        reset_humidity = (
            engine.climate_states[
                ZONE_ID
            ].absolute_humidity_kg_per_m3
        )

        assert abs(
            reset_temperature - initial_temperature
        ) < 1e-9

        assert abs(
            reset_humidity - initial_humidity
        ) < 1e-9

        print("[PASS] Simulation reset restored its initial state.")

    finally:

        # Runtime must stop before communication service.
        if runtime.is_thread_alive:
            runtime.stop()

        service.stop()

    # ---------------------------------------------------
    # 9. Verify clean MQTT shutdown
    # ---------------------------------------------------

    assert not service.is_running
    assert not service.mqtt_client.is_connected

    print("[PASS] MQTT communication service stopped.")
    print("[PASS] MQTT client disconnected.")

    print("\n===================================================")
    print("RUNTIME AND MQTT INTEGRATION COMPLETED SUCCESSFULLY")
    print("===================================================")


if __name__ == "__main__":
    run_test()