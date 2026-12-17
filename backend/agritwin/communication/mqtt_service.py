from __future__ import annotations

import logging
import threading
from typing import Optional

from backend.agritwin.simulation.farm_engine import (
    FarmSimulationEngine,
)

from .command_handler import CommandHandler
from .mqtt_client import MQTTClient
from .mqtt_config import load_mqtt_config
from .simulation_adapter import SimulationAdapter
from .telemetry_publisher import TelemetryPublisher
from .topics import TopicBuilder


logger = logging.getLogger(__name__)


class MQTTCommunicationService:
    """
    Coordinates all MQTT communication components.

    Responsibilities:
    - Load MQTT configuration.
    - Initialize the MQTT client.
    - Initialize the command handler.
    - Initialize the telemetry publisher.
    - Connect to the MQTT broker.
    - Subscribe to actuator command topics.
    - Provide a SimulationAdapter for runtime integration.
    - Shut down communication components cleanly.

    Important:
    This service does not own the simulation runtime.

    The SimulationRuntime will call SimulationAdapter.step()
    through its normal simulation callback.
    """

    def __init__(
        self,
        engine: FarmSimulationEngine,
        config_path: str = "config/mqtt.yaml",
    ) -> None:

        self.config = load_mqtt_config(config_path)

        if not self.config.enabled:
            raise ValueError(
                "MQTT communication is disabled in the configuration."
            )

        # ---------------------------------------------------------
        # Topic configuration
        # ---------------------------------------------------------

        self.topic_builder = TopicBuilder(
            config=self.config.topics
        )

        # ---------------------------------------------------------
        # MQTT client
        # ---------------------------------------------------------

        self.mqtt_client = MQTTClient(
            config=self.config
        )

        # ---------------------------------------------------------
        # Incoming command handler
        # ---------------------------------------------------------

        self.command_handler = CommandHandler(
            topic_builder=self.topic_builder,
            queue_max_size=self.config.queue.max_size,
        )

        # ---------------------------------------------------------
        # Outgoing telemetry publisher
        # ---------------------------------------------------------

        self.telemetry_publisher = TelemetryPublisher(
            mqtt_client=self.mqtt_client,
            topic_builder=self.topic_builder,
            queue_max_size=self.config.queue.max_size,
            qos=self.config.qos,
        )

        # ---------------------------------------------------------
        # Simulation adapter
        # ---------------------------------------------------------

        self.adapter = SimulationAdapter(
            engine=engine,
            publisher=self.telemetry_publisher,
            command_handler=self.command_handler,
        )

        # ---------------------------------------------------------
        # Lifecycle state
        # ---------------------------------------------------------

        self._started = False
        self._accepting_commands = False

        self._lock = threading.RLock()

    # =============================================================
    # Properties
    # =============================================================

    @property
    def is_running(self) -> bool:
        return self._started

    # =============================================================
    # Incoming MQTT messages
    # =============================================================

    def _handle_message(
        self,
        topic: str,
        payload: bytes,
    ) -> None:
        """
        Forward incoming MQTT messages to CommandHandler.

        This method executes on the Paho network thread.

        It must remain lightweight and must never call
        the simulation engine.
        """

        if not self._accepting_commands:
            return

        self.command_handler.handle_message(
            topic=topic,
            payload=payload,
        )

    # =============================================================
    # Startup
    # =============================================================

    def start(
        self,
        connection_timeout: float = 10.0,
    ) -> None:
        """
        Start the complete MQTT communication subsystem.

        Startup sequence:
        1. Register incoming message callback.
        2. Connect to MQTT broker.
        3. Enable command reception.
        4. Subscribe to actuator commands.
        5. Start telemetry publisher worker.

        If startup fails, partially initialized resources
        are cleaned up.
        """

        with self._lock:

            if self._started:
                logger.info(
                    "MQTT communication service is already running."
                )
                return

            logger.info(
                "Starting AgriTwin MQTT communication service."
            )

            try:

                # Register callback before connecting.
                self.mqtt_client.set_message_handler(
                    self._handle_message
                )

                # Establish broker connection.
                self.mqtt_client.connect(
                    timeout=connection_timeout
                )

                # Enable incoming command processing.
                self._accepting_commands = True

                # Subscribe to all actuator command topics.
                self.mqtt_client.subscribe(
                    topic=self.command_handler.subscription_topic,
                    qos=self.config.qos,
                )

                # Start outgoing telemetry worker.
                self.telemetry_publisher.start()

                self._started = True

                logger.info(
                    "AgriTwin MQTT communication service started."
                )

                logger.info(
                    "Subscribed to: %s",
                    self.command_handler.subscription_topic,
                )

            except Exception:

                logger.exception(
                    "Failed to start MQTT communication service."
                )

                self._accepting_commands = False

                try:
                    self.telemetry_publisher.stop()
                except Exception:
                    logger.exception(
                        "Error stopping telemetry publisher after startup failure."
                    )

                try:
                    self.mqtt_client.disconnect()
                except Exception:
                    logger.exception(
                        "Error disconnecting MQTT client after startup failure."
                    )

                self._started = False

                raise

    # =============================================================
    # Shutdown
    # =============================================================

    def stop(
        self,
        publisher_timeout: float = 5.0,
    ) -> None:
        """
        Stop the MQTT communication subsystem.

        Shutdown sequence:
        1. Stop accepting new incoming commands.
        2. Allow the publisher to process queued messages.
        3. Disconnect MQTT client.
        4. Release lifecycle state.
        """

        with self._lock:

            if not self._started:
                logger.info(
                    "MQTT communication service is not running."
                )
                return

            logger.info(
                "Stopping AgriTwin MQTT communication service."
            )

            # Reject new messages before shutting down.
            self._accepting_commands = False

            try:

                # Give outgoing messages an opportunity to publish
                # while the broker connection is still available.
                self.telemetry_publisher.stop(
                    timeout=publisher_timeout
                )

            finally:

                try:
                    self.mqtt_client.disconnect()

                finally:

                    self._started = False

                    logger.info(
                        "AgriTwin MQTT communication service stopped."
                    )

    # =============================================================
    # Statistics
    # =============================================================

    def get_statistics(self) -> dict:

        return {
            "service_running": self._started,
            "mqtt_connected": self.mqtt_client.is_connected,
            "command_handler": (
                self.command_handler.get_statistics()
            ),
            "telemetry_publisher": (
                self.telemetry_publisher.get_statistics()
            ),
        }