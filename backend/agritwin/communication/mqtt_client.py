import logging
import threading
from typing import Callable, Optional

import paho.mqtt.client as mqtt

from .mqtt_config import MQTTConfig


logger = logging.getLogger(__name__)


MessageHandler = Callable[[str, bytes], None]


class MQTTClient:

    def __init__(self, config: MQTTConfig):

        self.config = config

        self._client: Optional[mqtt.Client] = None

        self._connected = threading.Event()
        self._connection_lock = threading.Lock()

        self._message_handler: Optional[MessageHandler] = None
        self._subscriptions: dict[str, int] = {}
        self._subscription_lock = threading.Lock()

        self._started = False

    @property
    def is_connected(self) -> bool:
        return self._connected.is_set()

    def set_message_handler(
        self,
        handler: MessageHandler,
    ) -> None:
        """
        Register a callback for incoming MQTT messages.

        The callback receives:
            topic: str
            payload: bytes

        Keep this callback lightweight. It runs on the
        Paho network thread.
        """

        self._message_handler = handler

    def _on_connect(
        self,
        client,
        userdata,
        flags,
        reason_code,
        properties,
    ):
        """
        Called whenever a broker connection is established.

        Previously registered subscriptions are restored after
        every successful connection.
        """

        if reason_code.is_failure:

            self._connected.clear()

            logger.error(
                "MQTT connection rejected: %s",
                reason_code,
            )

            return

        self._connected.set()

        logger.info(
            "Connected to MQTT broker %s:%s",
            self.config.broker.host,
            self.config.broker.port,
        )

        with self._subscription_lock:

            for topic, qos in self._subscriptions.items():

                result, _ = client.subscribe(
                    topic,
                    qos=qos,
                )

                if result != mqtt.MQTT_ERR_SUCCESS:

                    logger.error(
                        "Failed to restore subscription: %s",
                        topic,
                    )

                else:

                    logger.info(
                        "Restored MQTT subscription: %s",
                        topic,
                    )

    def _on_disconnect(
        self,
        client,
        userdata,
        disconnect_flags,
        reason_code,
        properties,
    ):
        """
        Called whenever the client disconnects.
        """

        self._connected.clear()

        logger.warning(
            "Disconnected from MQTT broker. Reason: %s",
            reason_code,
        )

    def _on_message(
        self,
        client,
        userdata,
        message,
    ):
        """
        Forward incoming messages to the registered handler.
        """

        if self._message_handler is None:
            return

        try:

            self._message_handler(
                message.topic,
                message.payload,
            )

        except Exception:

            logger.exception(
                "Error while processing MQTT message."
            )

    def connect(self, timeout: float = 10.0) -> None:
        """
        Connect to the MQTT broker and start the network loop.

        Automatic reconnection is handled by Paho after
        the initial connection has been established.
        """

        with self._connection_lock:

            if self._started:
                if self.is_connected:
                    logger.info("MQTT client is already connected.")
                    return

                raise RuntimeError(
                    "MQTT client has already been started."
                )

            if not self.config.enabled:
                logger.info("MQTT communication is disabled.")
                return

            protocol_map = {
                "3.1.1": mqtt.MQTTv311,
                "5.0": mqtt.MQTTv5,
            }

            protocol = protocol_map[self.config.broker.protocol]

            self._client = mqtt.Client(
                callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                client_id=self.config.client.client_id,
                protocol=protocol,
                clean_session=True if protocol == mqtt.MQTTv311 else None,
            )

            self._client.on_connect = self._on_connect
            self._client.on_disconnect = self._on_disconnect
            self._client.on_message = self._on_message

            self._client.reconnect_delay_set(
                min_delay=self.config.client.reconnect_delay_seconds,
                max_delay=self.config.client.max_reconnect_delay_seconds,
            )

            try:

                self._client.connect(
                    host=self.config.broker.host,
                    port=self.config.broker.port,
                    keepalive=self.config.broker.keepalive_seconds,
                )

                self._started = True

                self._client.loop_start()

            except Exception:

                self._client = None
                self._started = False

                raise

        if not self._connected.wait(timeout=timeout):

            self.disconnect()

            raise TimeoutError(
                "MQTT connection was not established within "
                f"{timeout} seconds."
            )

    def publish(
        self,
        topic: str,
        payload: str | bytes,
        qos: Optional[int] = None,
        retain: bool = False,
    ):
        """
        Publish a message.

        This method submits the message to Paho.
        It does not wait for broker delivery confirmation.
        """

        if not self.is_connected or self._client is None:
            raise ConnectionError(
                "Cannot publish: MQTT client is disconnected."
            )

        selected_qos = (
            self.config.qos if qos is None else qos
        )

        if selected_qos not in (0, 1, 2):
            raise ValueError("QoS must be 0, 1 or 2.")

        result = self._client.publish(
            topic=topic,
            payload=payload,
            qos=selected_qos,
            retain=retain,
        )

        if result.rc != mqtt.MQTT_ERR_SUCCESS:

            raise RuntimeError(
                f"MQTT publish failed with code {result.rc}."
            )

        return result

    def subscribe(
        self,
        topic: str,
        qos: Optional[int] = None,
    ) -> None:
        """
        Subscribe to an MQTT topic.
        """

        if not self.is_connected or self._client is None:
            raise ConnectionError(
                "Cannot subscribe: MQTT client is disconnected."
            )

        selected_qos = (
            self.config.qos if qos is None else qos
        )

        if selected_qos not in (0, 1, 2):
            raise ValueError("QoS must be 0, 1 or 2.")

        with self._subscription_lock:

            self._subscriptions[topic] = selected_qos

            result, _ = self._client.subscribe(
                topic,
                qos=selected_qos,
            )

            if result != mqtt.MQTT_ERR_SUCCESS:

                self._subscriptions.pop(topic, None)

                raise RuntimeError(
                    f"MQTT subscription failed with code {result}."
                )

        logger.info("Subscribed to MQTT topic: %s", topic)

    def disconnect(self) -> None:
        """
        Disconnect cleanly and stop the Paho network loop.
        """

        with self._connection_lock:

            if self._client is None:
                return

            client = self._client

            try:

                if self._started:
                    client.disconnect()
                    client.loop_stop()

            finally:

                self._connected.clear()
                self._client = None
                self._started = False

                logger.info("MQTT client stopped.")

    def wait_for_connection(self, timeout: Optional[float] = None) -> bool:
        """
        Wait until the MQTT connection is established.
        """

        return self._connected.wait(timeout=timeout)