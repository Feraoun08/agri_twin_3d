
from __future__ import annotations

from dataclasses import replace
import json
import logging
import socket
import threading
import time

from backend.agritwin.communication.mqtt_config import (
    load_mqtt_config,
)
from backend.agritwin.communication.mqtt_client import (
    MQTTClient,
)
from backend.agritwin.communication.telemetry_publisher import (
    TelemetryPublisher,
)
from backend.agritwin.communication.topics import (
    TopicBuilder,
)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

TOPIC = "agritwin/v1/test/reconnection"


def wait_until(condition, timeout=30, interval=0.25):

    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:

        if condition():
            return True

        time.sleep(interval)

    return condition()


def broker_is_reachable(host, port, timeout=1.0):

    try:
        with socket.create_connection(
            (host, port),
            timeout=timeout,
        ):
            return True

    except (OSError, TimeoutError):
        return False


def main():

    print("=" * 65)
    print("AGRITWIN - MQTT RECONNECTION AND QUEUE RECOVERY TEST")
    print("=" * 65)

    config = load_mqtt_config("config/mqtt.yaml")

    test_config = replace(
        config,
        broker=replace(
            config.broker,
            keepalive_seconds=5,
        ),
        client=replace(
            config.client,
            client_id="agritwin_reconnection_test",
            reconnect_delay_seconds=2,
            max_reconnect_delay_seconds=5,
        ),
    )

    client = MQTTClient(test_config)

    publisher = TelemetryPublisher(
        mqtt_client=client,
        topic_builder=TopicBuilder(config=test_config.topics),
        queue_max_size=test_config.queue.max_size,
        qos=test_config.qos,
    )

    messages = []
    messages_lock = threading.Lock()

    def on_message(topic, payload):

        try:
            decoded = json.loads(payload.decode("utf-8"))
        except Exception:
            decoded = payload.decode("utf-8", errors="replace")

        with messages_lock:
            messages.append((topic, decoded))

        print("\n[MQTT RECEIVED]", topic, decoded)

    def message_received(expected_message):

        with messages_lock:
            return any(
                topic == TOPIC and payload == expected_message
                for topic, payload in messages
            )

    try:

        # -------------------------------------------------
        # 1. INITIAL CONNECTION
        # -------------------------------------------------

        print("\n[1] INITIAL CONNECTION")

        client.set_message_handler(on_message)
        client.connect()

        assert client.is_connected, (
            "Initial MQTT connection failed."
        )

        client.subscribe(TOPIC)
        publisher.start()

        time.sleep(1)

        initial_message = {
            "message": "Initial communication successful"
        }

        client.publish(
            TOPIC,
            json.dumps(initial_message),
            qos=1,
        )

        assert wait_until(
            lambda: message_received(initial_message),
            timeout=10,
        ), "Initial MQTT message was not received."

        print("[PASS] Initial MQTT communication works.")

        # -------------------------------------------------
        # 2. STOP BROKER
        # -------------------------------------------------

        print("\n[2] BROKER DISCONNECTION")

        print("\nExecute in another PowerShell terminal:")
        print("docker compose stop mosquitto")

        input("\nPress ENTER after Mosquitto has stopped...")

        # First verify the broker is actually unreachable.
        print("\n[INFO] Checking broker availability...")

        broker_stopped = wait_until(
            lambda: not broker_is_reachable(
                test_config.broker.host,
                test_config.broker.port,
            ),
            timeout=15,
        )

        assert broker_stopped, (
            "Mosquitto is still reachable. "
            "The broker has not been confirmed offline."
        )

        print("[PASS] Broker TCP connection is unavailable.")

        # Now verify that Paho detects the lost MQTT connection.
        print("\n[INFO] Waiting for MQTT client disconnection...")

        disconnected = wait_until(
            lambda: not client.is_connected,
            timeout=45,
            interval=0.5,
        )

        print(f"[INFO] Broker reachable: "
              f"{broker_is_reachable(test_config.broker.host, test_config.broker.port)}")

        print(f"[INFO] MQTT client connected: {client.is_connected}")

        assert disconnected, (
            "Broker is confirmed offline, but MQTTClient "
            "did not detect the disconnection within 45 seconds. "
            "Inspect MQTTClient._on_disconnect() and its network loop."
        )

        print("[PASS] MQTT client detected broker disconnection.")

        # -------------------------------------------------
        # 3. QUEUE MESSAGE WHILE OFFLINE
        # -------------------------------------------------

        print("\n[3] QUEUE RECOVERY")

        recovery_message = {
            "message": "Delivered after broker recovery",
            "test": "MQTT_RECONNECTION",
        }

        queued = publisher.publish_json(
            TOPIC,
            recovery_message,
        )

        assert queued, (
            "Message could not be queued during disconnection."
        )

        assert publisher.get_statistics()["queue_size"] >= 1, (
            "Expected a pending message in the publisher queue."
        )

        print("[PASS] Message queued while broker was offline.")

        # -------------------------------------------------
        # 4. RESTART BROKER
        # -------------------------------------------------

        print("\n[4] BROKER RECONNECTION")

        print("\nExecute in the other PowerShell terminal:")
        print("docker compose start mosquitto")

        input("\nPress ENTER after Mosquitto has restarted...")

        broker_restarted = wait_until(
            lambda: broker_is_reachable(
                test_config.broker.host,
                test_config.broker.port,
            ),
            timeout=30,
        )

        assert broker_restarted, (
            "Mosquitto did not become reachable after restart."
        )

        print("[PASS] Broker TCP connection restored.")

        reconnected = wait_until(
            lambda: client.is_connected,
            timeout=45,
            interval=0.5,
        )

        assert reconnected, (
            "MQTT client did not reconnect automatically."
        )

        print("[PASS] MQTT client reconnected automatically.")

        # -------------------------------------------------
        # 5. VERIFY SUBSCRIPTION AND QUEUE RECOVERY
        # -------------------------------------------------

        print("\n[5] VERIFY MESSAGE DELIVERY")

        delivered = wait_until(
            lambda: message_received(recovery_message),
            timeout=30,
        )

        assert delivered, (
            "Queued message was not received after reconnection. "
            "Check subscription restoration and publisher queue."
        )

        print("[PASS] Subscription restored.")
        print("[PASS] Queued message delivered after recovery.")

        drained = wait_until(
            lambda: publisher.get_statistics()["queue_size"] == 0,
            timeout=15,
        )

        assert drained, "Publisher queue did not drain."

        statistics = publisher.get_statistics()

        print("\n========== PUBLISHER STATISTICS ==========")
        print(json.dumps(statistics, indent=2))

        assert statistics["dropped"] == 0, (
            "Messages were dropped during recovery."
        )

        assert statistics["failed"] == 0, (
            "Publishing failures occurred."
        )

        print("[PASS] No messages dropped.")
        print("[PASS] No publishing failures.")

        print("\n" + "=" * 65)
        print("ALL MQTT RECOVERY TESTS PASSED")
        print("=" * 65)

    finally:

        print("\n[6] CLEAN SHUTDOWN")

        publisher.stop(timeout=10)
        client.disconnect()

        assert not client.is_connected

        print("[PASS] Publisher stopped.")
        print("[PASS] MQTT client disconnected.")


if __name__ == "__main__":
    main()
