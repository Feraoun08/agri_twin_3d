import logging
import threading
import time

from backend.agritwin.communication.mqtt_config import (
    load_mqtt_config,
)

from backend.agritwin.communication.mqtt_client import (
    MQTTClient,
)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)


def wait_until(condition, timeout=30, interval=0.25):

    start = time.monotonic()

    while time.monotonic() - start < timeout:

        if condition():
            return True

        time.sleep(interval)

    return False


def main():

    print("=" * 60)
    print("AGRITWIN - MQTT AUTOMATIC RECONNECTION TEST")
    print("=" * 60)

    config = load_mqtt_config("config/mqtt.yaml")

    client_config = config.__class__(
        enabled=config.enabled,
        broker=config.broker,
        client=config.client.__class__(
            client_id="agritwin_reconnection_test",
            reconnect_delay_seconds=2,
            max_reconnect_delay_seconds=5,
        ),
        qos=config.qos,
        queue=config.queue,
        topics=config.topics,
    )

    client = MQTTClient(client_config)

    received = threading.Event()
    messages = []

    topic = "agritwin/v1/test/reconnection"

    def on_message(received_topic, payload):

        messages.append(
            (received_topic, payload.decode("utf-8"))
        )

        print("\nReceived:", messages[-1])

        received.set()

    try:

        print("\n[1] INITIAL CONNECTION")

        client.set_message_handler(on_message)
        client.connect()

        assert client.is_connected

        client.subscribe(topic)

        print("Initial connection successful.")

        print("\n[2] READY FOR BROKER RESTART")

        print(
            "Now stop and restart Mosquitto from another "
            "PowerShell terminal."
        )

        input(
            "\nPress ENTER after Mosquitto has been restarted..."
        )

        print("\n[3] WAITING FOR AUTOMATIC RECONNECTION")

        reconnected = wait_until(
            lambda: client.is_connected,
            timeout=30,
        )

        assert reconnected, (
            "Client did not reconnect within 30 seconds."
        )

        print("Automatic reconnection successful.")

        print("\n[4] VERIFYING SUBSCRIPTION RESTORATION")

        time.sleep(1)

        received.clear()

        result = client.publish(
            topic,
            '{"message": "Received after reconnection"}',
            qos=1,
        )

        result.wait_for_publish(timeout=5)

        assert result.is_published()

        assert received.wait(timeout=10), (
            "Message was not received after reconnection. "
            "Subscription restoration may have failed."
        )

        assert messages[-1][1] == (
            '{"message": "Received after reconnection"}'
        )

        print("\nALL RECONNECTION TESTS PASSED.")

    finally:

        print("\n[5] CLEAN SHUTDOWN")

        client.disconnect()

        assert not client.is_connected

        print("Client disconnected successfully.")


if __name__ == "__main__":
    main()