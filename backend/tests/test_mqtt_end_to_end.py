from __future__ import annotations

import json
import threading
import time
import uuid

from threading import Event, Lock

import paho.mqtt.client as mqtt

from backend.agritwin.simulation.configuration import (
    load_project_configuration,
)
from backend.agritwin.simulation.farm_engine import (
    FarmSimulationEngine,
)
from backend.agritwin.simulation.runtime import (
    SimulationRuntime,
)
from backend.agritwin.communication import (
    MQTTCommunicationService,
)


# =========================================================
# Configuration
# =========================================================

CONFIG_PATH = "config"
MQTT_CONFIG_PATH = "config/mqtt.yaml"

CONNECTION_TIMEOUT = 10
TELEMETRY_TIMEOUT = 20
ACK_TIMEOUT = 15
MOVEMENT_TIMEOUT = 20

TARGET_QOS = 1


# =========================================================
# Independent MQTT Client
# =========================================================

class IndependentMQTTClient:

    def __init__(self, host, port, client_id):

        self.connected_event = Event()

        self.received_messages = []
        self.lock = Lock()

        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=client_id,
            protocol=mqtt.MQTTv311,
        )

        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

        self.host = host
        self.port = port

    def _on_connect(
        self,
        client,
        userdata,
        flags,
        reason_code,
        properties,
    ):

        if reason_code == 0:
            self.connected_event.set()
            print("[MQTT CLIENT] Connected to broker.")
        else:
            print(
                f"[MQTT CLIENT] Connection rejected: {reason_code}"
            )

    def _on_disconnect(
        self,
        client,
        userdata,
        disconnect_flags,
        reason_code,
        properties,
    ):

        self.connected_event.clear()

        print(
            f"[MQTT CLIENT] Disconnected: {reason_code}"
        )

    def _on_message(self, client, userdata, message):

        try:
            payload = json.loads(
                message.payload.decode("utf-8")
            )
        except Exception:
            payload = message.payload.decode(
                "utf-8",
                errors="replace",
            )

        with self.lock:
            self.received_messages.append({
                "topic": message.topic,
                "payload": payload,
            })

    def connect(self):

        self.client.connect(
            self.host,
            self.port,
            keepalive=60,
        )

        self.client.loop_start()

        if not self.connected_event.wait(
            CONNECTION_TIMEOUT
        ):
            raise TimeoutError(
                "Independent MQTT client could not connect."
            )

    def subscribe(self, topic):

        result, _ = self.client.subscribe(
            topic,
            qos=TARGET_QOS,
        )

        if result != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(
                f"Subscription failed: {topic}"
            )

    def publish(self, topic, payload):

        result = self.client.publish(
            topic,
            json.dumps(payload),
            qos=TARGET_QOS,
            retain=False,
        )

        if result.rc != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(
                f"Publish failed: {result.rc}"
            )

        result.wait_for_publish(timeout=10)

    def get_messages(self):

        with self.lock:
            return list(self.received_messages)

    def disconnect(self):

        try:
            self.client.disconnect()
            self.client.loop_stop()
        except Exception:
            pass


# =========================================================
# Utility Functions
# =========================================================

def get_entity_id(entity, attribute):

    if isinstance(entity, str):
        return entity

    value = getattr(entity, attribute, None)

    if value is None:
        raise AttributeError(
            f"Cannot resolve {attribute} from {entity!r}"
        )

    return value


def get_attribute(entity, candidates):

    for name in candidates:

        if hasattr(entity, name):
            return getattr(entity, name)

    raise AttributeError(
        f"None of these attributes exist: {candidates}"
    )


def wait_for_message(client, topic, timeout):

    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:

        for message in client.get_messages():

            if message["topic"] == topic:
                return message["payload"]

        time.sleep(0.05)

    raise TimeoutError(
        f"No MQTT message received on topic: {topic}"
    )


# =========================================================
# Main Integration Test
# =========================================================

def run_test():

    print("\n===================================================")
    print("AGRITWIN - REAL MQTT END-TO-END TEST")
    print("===================================================")

    service = None
    runtime = None

    subscriber = None
    command_client = None

    try:

        # -------------------------------------------------
        # 1. Initialize simulation
        # -------------------------------------------------

        configuration = load_project_configuration(
            CONFIG_PATH
        )

        engine = FarmSimulationEngine(configuration)

        simulation = configuration.simulation

        service = MQTTCommunicationService(
            engine=engine,
            config_path=MQTT_CONFIG_PATH,
        )

        topic_builder = service.topic_builder

        print("\n[PASS] Simulation and MQTT service initialized.")

        # -------------------------------------------------
        # 2. Discover real devices dynamically
        # -------------------------------------------------

        sensor = next(
            iter(engine.sensors_by_id.values())
        )

        zone_id = sensor.zone_id

        actuator_candidates = []

        for actuator in engine.actuators_by_id.values():

            rate = actuator.max_rate_per_second

            min_value = get_attribute(
                actuator,
                ("min_value", "minimum_value", "min"),
            )

            max_value = get_attribute(
                actuator,
                ("max_value", "maximum_value", "max"),
            )

            current = actuator.actual_value

            distance = max(
                abs(max_value - current),
                abs(current - min_value),
            )

            max_step_change = (
                rate * engine.timestep_seconds
            )

            supports_gradual_movement = (
                max_step_change < distance
            )

            actuator_candidates.append((
                supports_gradual_movement,
                rate,
                actuator,
                min_value,
                max_value,
            ))

        actuator_candidates.sort(
            key=lambda item: (
                not item[0],
                item[1],
            )
        )

        (
            gradual_movement_supported,
            _,
            actuator,
            min_value,
            max_value,
        ) = actuator_candidates[0]

        actuator_zone_id = actuator.zone_id

        farm = engine.farm_by_zone[actuator_zone_id]
        greenhouse = engine.greenhouse_by_zone[
            actuator_zone_id
        ]

        farm_id = get_entity_id(farm, "farm_id")
        greenhouse_id = get_entity_id(
            greenhouse,
            "greenhouse_id",
        )

        sensor_topic = topic_builder.sensor_telemetry(
            farm_id=farm_id,
            greenhouse_id=get_entity_id(
                engine.farm_by_zone[zone_id],
                "greenhouse_id",
            ) if False else get_entity_id(
                engine.greenhouse_by_zone[zone_id],
                "greenhouse_id",
            ),
            zone_id=zone_id,
            sensor_id=sensor.sensor_id,
        )

        actuator_state_topic = topic_builder.actuator_state(
            farm_id=farm_id,
            greenhouse_id=greenhouse_id,
            zone_id=actuator_zone_id,
            actuator_id=actuator.actuator_id,
        )

        command_topic = topic_builder.actuator_command(
            farm_id=farm_id,
            greenhouse_id=greenhouse_id,
            zone_id=actuator_zone_id,
            actuator_id=actuator.actuator_id,
        )

        acknowledgement_topic = topic_builder.actuator_ack(
            farm_id=farm_id,
            greenhouse_id=greenhouse_id,
            zone_id=actuator_zone_id,
            actuator_id=actuator.actuator_id,
        )

        print("\n========== DEVICE DISCOVERY ==========")

        print(f"Sensor: {sensor.sensor_id}")
        print(f"Zone: {zone_id}")
        print(f"Actuator: {actuator.actuator_id}")
        print(f"Farm: {farm_id}")
        print(f"Greenhouse: {greenhouse_id}")

        print(
            f"Initial actuator position: "
            f"{actuator.actual_value}"
        )

        if not gradual_movement_supported:

            print(
                "[WARNING] Current actuator rate and simulation "
                "timestep do not guarantee multi-step movement."
            )

        # -------------------------------------------------
        # 3. Connect independent subscriber
        # -------------------------------------------------

        host = service.config.broker.host
        port = service.config.broker.port

        subscriber = IndependentMQTTClient(
            host=host,
            port=port,
            client_id=f"agritwin_subscriber_{uuid.uuid4().hex[:8]}",
        )

        subscriber.connect()

        subscriber.subscribe(sensor_topic)
        subscriber.subscribe(actuator_state_topic)
        subscriber.subscribe(acknowledgement_topic)

        print("\n[PASS] Independent subscriber connected.")
        print("[PASS] Telemetry and acknowledgement subscriptions ready.")

        # -------------------------------------------------
        # 4. Connect independent command publisher
        # -------------------------------------------------

        command_client = IndependentMQTTClient(
            host=host,
            port=port,
            client_id=f"agritwin_command_{uuid.uuid4().hex[:8]}",
        )

        command_client.connect()

        print("[PASS] Independent command client connected.")

        # -------------------------------------------------
        # 5. Start AgriTwin communication service
        # -------------------------------------------------

        service.start()

        assert service.is_running
        assert service.mqtt_client.is_connected

        print("[PASS] AgriTwin MQTT service connected.")

        # -------------------------------------------------
        # 6. Start simulation runtime
        # -------------------------------------------------

        runtime = SimulationRuntime(
            simulation=simulation,
            step_callback=service.adapter.step,
            reset_callback=service.adapter.reset,
            stop_timeout_seconds=5.0,
        )

        runtime.set_speed(
            max(
                1.0,
                simulation.timestep_seconds / 0.2,
            )
        )

        runtime.start()

        print("[PASS] Simulation runtime started.")

        # -------------------------------------------------
        # 7. Verify real sensor telemetry delivery
        # -------------------------------------------------

        sensor_message = wait_for_message(
            subscriber,
            sensor_topic,
            TELEMETRY_TIMEOUT,
        )

        assert isinstance(sensor_message, dict)

        print("\n========== TELEMETRY RECEIVED ==========")

        print(f"Topic: {sensor_topic}")
        print(
            json.dumps(
                sensor_message,
                indent=2,
            )
        )

        print(
            "[PASS] Independent subscriber received "
            "real simulation telemetry."
        )

        # -------------------------------------------------
        # 8. Prepare actuator command
        # -------------------------------------------------

        initial_position = actuator.actual_value

        if abs(max_value - initial_position) >= abs(
            initial_position - min_value
        ):
            target_value = max_value
        else:
            target_value = min_value

        command_id = (
            f"CMD_E2E_{uuid.uuid4().hex[:12]}"
        )

        command_payload = {
            "command_id": command_id,
            "actuator_id": actuator.actuator_id,
            "target_value": float(target_value),
        }

        print("\n========== SENDING ACTUATOR COMMAND ==========")

        print(f"Topic: {command_topic}")
        print(
            json.dumps(
                command_payload,
                indent=2,
            )
        )

        # -------------------------------------------------
        # 9. Publish command from independent client
        # -------------------------------------------------

        command_client.publish(
            command_topic,
            command_payload,
        )

        print("[PASS] Independent command published.")

        # -------------------------------------------------
        # 10. Receive acknowledgement
        # -------------------------------------------------

        acknowledgement = wait_for_message(
            subscriber,
            acknowledgement_topic,
            ACK_TIMEOUT,
        )

        print("\n========== COMMAND ACKNOWLEDGEMENT ==========")

        print(
            json.dumps(
                acknowledgement,
                indent=2,
            )
        )

        assert acknowledgement["command_id"] == command_id

        assert acknowledgement["status"] == "ACCEPTED"

        print("[PASS] Command acknowledgement received.")
        print("[PASS] Actuator command accepted.")

        # -------------------------------------------------
        # 11. Verify actuator movement
        # -------------------------------------------------

        print("\n========== ACTUATOR MOVEMENT ==========")

        deadline = time.monotonic() + MOVEMENT_TIMEOUT

        while time.monotonic() < deadline:

            if abs(actuator.actual_value - target_value) < 1e-6:
                break

            time.sleep(0.02)

        final_position = actuator.actual_value

        print(f"Initial position: {initial_position}")
        print(f"Target position: {target_value}")
        print(f"Final position: {final_position}")

        assert abs(final_position - target_value) < 1e-6, (
            "Actuator did not reach the requested target."
        )

        assert abs(final_position - initial_position) > 1e-6, (
            "Actuator position did not change."
        )

        print("[PASS] Actuator reached its requested position.")

        if gradual_movement_supported:
            print("[INFO] Configuration supports gradual movement.")
        else:
            print("[INFO] Actuator reached its target within one or more steps.")

        # -------------------------------------------------
        # 12. Verify actuator state telemetry
        # -------------------------------------------------

        state_message = wait_for_message(
            subscriber,
            actuator_state_topic,
            TELEMETRY_TIMEOUT,
        )

        print("\n========== ACTUATOR STATE TELEMETRY ==========")

        print(
            json.dumps(
                state_message,
                indent=2,
            )
        )

        print(
            "[PASS] Independent subscriber received "
            "actuator state telemetry."
        )

        # -------------------------------------------------
        # 13. Verify communication statistics
        # -------------------------------------------------

        print("\n========== MQTT STATISTICS ==========")

        print(
            json.dumps(
                service.get_statistics(),
                indent=2,
                default=str,
            )
        )

        print(
            "[PASS] MQTT communication statistics retrieved."
        )

        print("\n===================================================")
        print("AGRITWIN MQTT END-TO-END TEST COMPLETED")
        print("===================================================")

    finally:

        print("\n========== CLEANUP ==========")

        if runtime is not None:

            try:
                runtime.stop()
                print("[CLEANUP] Simulation runtime stopped.")
            except Exception as exc:
                print(
                    f"[CLEANUP] Runtime shutdown error: {exc}"
                )

        if service is not None:

            try:
                if service.is_running:
                    service.stop()

                print(
                    "[CLEANUP] AgriTwin MQTT service stopped."
                )

            except Exception as exc:
                print(
                    f"[CLEANUP] MQTT service shutdown error: {exc}"
                )

        if command_client is not None:
            command_client.disconnect()
            print(
                "[CLEANUP] Independent command client disconnected."
            )

        if subscriber is not None:
            subscriber.disconnect()
            print(
                "[CLEANUP] Independent subscriber disconnected."
            )


if __name__ == "__main__":
    run_test()