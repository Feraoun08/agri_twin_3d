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


def main():

    print("=" * 60)
    print("AGRITWIN PHASE 3 - MQTT CLIENT TEST")
    print("=" * 60)

    config = load_mqtt_config("config/mqtt.yaml")

    # Give each test client a unique ID.
    subscriber_config = config.__class__(
        enabled=config.enabled,
        broker=config.broker,
        client=config.client.__class__(
            client_id="agritwin_test_subscriber",
            reconnect_delay_seconds=config.client.reconnect_delay_seconds,
            max_reconnect_delay_seconds=config.client.max_reconnect_delay_seconds,
        ),
        qos=config.qos,
        queue=config.queue,
        topics=config.topics,
    )

    publisher_config = config.__class__(
        enabled=config.enabled,
        broker=config.broker,
        client=config.client.__class__(
            client_id="agritwin_test_publisher",
            reconnect_delay_seconds=config.client.reconnect_delay_seconds,
            max_reconnect_delay_seconds=config.client.max_reconnect_delay_seconds,
        ),
        qos=config.qos,
        queue=config.queue,
        topics=config.topics,
    )

    subscriber = MQTTClient(subscriber_config)
    publisher = MQTTClient(publisher_config)

    received_messages = []
    message_received = threading.Event()

    def on_message(topic, payload):

        decoded_payload = payload.decode("utf-8")

        received_messages.append(
            {
                "topic": topic,
                "payload": decoded_payload,
            }
        )

        print("\nMESSAGE RECEIVED")
        print("Topic:", topic)
        print("Payload:", decoded_payload)

        message_received.set()

    try:

        print("\n[1] CONNECTING SUBSCRIBER")

        subscriber.set_message_handler(on_message)
        subscriber.connect()

        print("Subscriber connected:", subscriber.is_connected)

        print("\n[2] CONNECTING PUBLISHER")

        publisher.connect()

        print("Publisher connected:", publisher.is_connected)

        topic = (
            "agritwin/v1/test/mqtt_client"
        )

        print("\n[3] SUBSCRIBING")

        subscriber.subscribe(topic)

        # Allow the subscription to reach the broker.
        time.sleep(0.5)

        print("\n[4] PUBLISHING")

        result = publisher.publish(
            topic=topic,
            payload='{"message": "Hello from AgriTwin!"}',
            qos=1,
            retain=False,
        )

        result.wait_for_publish(timeout=5)

        if not result.is_published():
            raise TimeoutError(
                "Publisher did not complete message delivery."
            )

        print("Message submitted and published.")

        print("\n[5] WAITING FOR MESSAGE")

        if not message_received.wait(timeout=5):
            raise TimeoutError(
                "Subscriber did not receive the published message."
            )

        assert len(received_messages) == 1

        print("\n[6] CONNECTION STATUS")

        print("Subscriber:", subscriber.is_connected)
        print("Publisher:", publisher.is_connected)

        assert subscriber.is_connected
        assert publisher.is_connected

        print("\nALL MQTT CLIENT TESTS PASSED.")

    finally:

        print("\n[7] CLEAN SHUTDOWN")

        publisher.disconnect()
        subscriber.disconnect()

        print("Publisher connected:", publisher.is_connected)
        print("Subscriber connected:", subscriber.is_connected)

        print("\nTEST FINISHED.")


if __name__ == "__main__":
    main()