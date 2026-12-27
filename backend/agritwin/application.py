"""Application composition and thread-safe operational interface for AgriTwin."""

from __future__ import annotations

import logging
import math
import queue
import threading
import uuid

from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from backend.agritwin.simulation.configuration import (
    load_project_configuration,
)
from backend.agritwin.simulation.farm_engine import (
    FarmSimulationEngine,
)
from backend.agritwin.simulation.runtime import (
    SimulationRuntime,
)


logger = logging.getLogger(__name__)



# Application exceptions


class ApplicationError(Exception):
    """Base application-layer exception."""


class ResourceNotFoundError(ApplicationError):
    """Raised when a requested resource does not exist."""


class ServiceUnavailableError(ApplicationError):
    """Raised when the application is not operational."""


class CommandQueueFullError(ApplicationError):
    """Raised when the actuator command queue is full."""



# AgriTwin application


class AgriTwinApplication:
    """
    Owns the configured simulation engine, runtime, optional MQTT
    service and application-level actuator command queue.

    Responsibilities:
        - Compose the simulation and communication layers.
        - Manage application startup and shutdown.
        - Expose safe runtime controls.
        - Provide dynamic topology discovery.
        - Accept HTTP actuator commands.
        - Execute HTTP commands on the simulation thread.
        - Track command execution status.
        - Expose MQTT and application health information.

    Thread-safety:
        HTTP and MQTT network threads never directly modify
        simulation state.

        HTTP commands are placed into a bounded queue and
        executed from the simulation runtime callback.
    """

    def __init__(
        self,
        config_dir: str | Path = "config",
        physics_config_path: str | Path | None = None,
        mqtt_config_path: str | Path | None = None,
        command_queue_size: int = 1000,
        command_history_size: int = 2000,
        mqtt_connection_timeout: float = 10.0,
    ) -> None:

        # -----------------------------------------------------
        # Validate application settings
        # -----------------------------------------------------

        if (
            isinstance(command_queue_size, bool)
            or not isinstance(command_queue_size, int)
            or command_queue_size <= 0
        ):
            raise ValueError(
                "Command queue size must be a positive integer."
            )

        if (
            isinstance(command_history_size, bool)
            or not isinstance(command_history_size, int)
            or command_history_size <= 0
        ):
            raise ValueError(
                "Command history size must be a positive integer."
            )

        if (
            isinstance(mqtt_connection_timeout, bool)
            or not isinstance(mqtt_connection_timeout, (int, float))
            or not math.isfinite(mqtt_connection_timeout)
            or mqtt_connection_timeout <= 0
        ):
            raise ValueError(
                "MQTT connection timeout must be a finite positive number."
            )

        # -----------------------------------------------------
        # Resolve configuration paths
        # -----------------------------------------------------

        self.config_dir = Path(config_dir).resolve()

        self.physics_config_path = Path(
            physics_config_path
            or self.config_dir / "greenhouse_physics.yaml"
        ).resolve()

        self.mqtt_config_path = Path(
            mqtt_config_path
            or self.config_dir / "mqtt.yaml"
        ).resolve()

        self.mqtt_connection_timeout = float(
            mqtt_connection_timeout
        )

        # -----------------------------------------------------
        # Thread synchronization
        # -----------------------------------------------------

        # Protects simulation state, topology reads and command
        # history.
        self._state_lock = threading.RLock()

        # Serializes application startup, shutdown and runtime
        # control operations.
        self._lifecycle_lock = threading.RLock()

        # -----------------------------------------------------
        # Application lifecycle state
        # -----------------------------------------------------

        self._started = False
        self._closed = False

        # -----------------------------------------------------
        # HTTP actuator command management
        # -----------------------------------------------------

        self._command_queue: queue.Queue[dict[str, Any]] = (
            queue.Queue(maxsize=command_queue_size)
        )

        self._command_history_limit = command_history_size

        self._commands: OrderedDict[
            str, dict[str, Any]
        ] = OrderedDict()

        # -----------------------------------------------------
        # Load project configuration
        # -----------------------------------------------------

        self.configuration = load_project_configuration(
            self.config_dir
        )

        # -----------------------------------------------------
        # Construct simulation engine
        # -----------------------------------------------------

        self.engine = FarmSimulationEngine(
            self.configuration,
            physics_config_path=self.physics_config_path,
        )

        # -----------------------------------------------------
        # Optional MQTT initialization
        # -----------------------------------------------------

        self.mqtt_service = None
        self.adapter = None

        mqtt_enabled = self._load_mqtt_enabled()

        if mqtt_enabled:

            # Import MQTT only when enabled.
            # This allows the application to operate without
            # creating network resources when MQTT is disabled.

            from backend.agritwin.communication.mqtt_service import (
                MQTTCommunicationService,
            )

            self.mqtt_service = MQTTCommunicationService(
                engine=self.engine,
                config_path=str(self.mqtt_config_path),
            )

            self.adapter = self.mqtt_service.adapter

        # -----------------------------------------------------
        # Construct simulation runtime
        # -----------------------------------------------------

        self.runtime = SimulationRuntime(
            simulation=self.configuration.simulation,
            step_callback=self._simulation_step,
            reset_callback=self._simulation_reset,
        )

        logger.info(
            "AgriTwin application composed. MQTT enabled=%s",
            mqtt_enabled,
        )

    # =========================================================
    # Configuration
    # =========================================================

    def _load_mqtt_enabled(self) -> bool:
        """
        Read and validate the MQTT enabled setting.

        Missing MQTT configuration means MQTT is disabled.
        The enabled setting must be a real YAML boolean.
        """

        if not self.mqtt_config_path.exists():
            logger.info(
                "MQTT configuration not found. MQTT disabled."
            )
            return False

        with self.mqtt_config_path.open(
            "r",
            encoding="utf-8",
        ) as stream:

            mqtt_data = yaml.safe_load(stream)

        if mqtt_data is None:
            mqtt_data = {}

        if not isinstance(mqtt_data, dict):
            raise ValueError(
                "MQTT configuration must contain a YAML mapping."
            )

        mqtt_section = mqtt_data.get("mqtt", {})

        if not isinstance(mqtt_section, dict):
            raise ValueError(
                "The 'mqtt' configuration section must be a mapping."
            )

        mqtt_enabled = mqtt_section.get("enabled", False)

        if not isinstance(mqtt_enabled, bool):
            raise ValueError(
                "'mqtt.enabled' must be a YAML boolean."
            )

        return mqtt_enabled

    # =========================================================
    # Application lifecycle
    # =========================================================

    @property
    def is_started(self) -> bool:
        with self._lifecycle_lock:
            return self._started

    @property
    def is_closed(self) -> bool:
        with self._lifecycle_lock:
            return self._closed

    def start(self) -> None:
        """
        Start application-level services.

        This does not automatically start the simulation.
        Simulation execution remains controlled through runtime
        operations.
        """

        with self._lifecycle_lock:

            if self._closed:
                raise ServiceUnavailableError(
                    "Application has already been shut down. "
                    "Create a new instance."
                )

            if self._started:
                return

            try:

                if self.mqtt_service is not None:

                    self.mqtt_service.start(
                        connection_timeout=self.mqtt_connection_timeout
                    )

                self._started = True

                logger.info(
                    "AgriTwin application started."
                )

            except Exception:

                logger.exception(
                    "AgriTwin application startup failed."
                )

                # MQTT service instances may not be reusable after
                # their publisher has been stopped. Close this
                # application instance after a failed startup.

                if self.mqtt_service is not None:

                    try:
                        self.mqtt_service.stop()

                    except Exception:
                        logger.exception(
                            "MQTT cleanup after startup failure failed."
                        )

                self._started = False
                self._closed = True

                raise

    def shutdown(self) -> None:
        """
        Stop the simulation runtime and MQTT service.

        Both cleanup operations are attempted even if one fails.
        """

        with self._lifecycle_lock:

            if self._closed:
                return

            shutdown_error: Exception | None = None

            # Stop the simulation runtime.
            try:

                self.runtime.stop()

            except Exception as exc:

                shutdown_error = exc

                logger.exception(
                    "Simulation runtime shutdown failed."
                )

            # Stop MQTT independently.
            try:

                if self.mqtt_service is not None:
                    self.mqtt_service.stop()

            except Exception as exc:

                if shutdown_error is None:
                    shutdown_error = exc

                logger.exception(
                    "MQTT service shutdown failed."
                )

            finally:

                self._started = False
                self._closed = True

                logger.info(
                    "AgriTwin application shut down."
                )

            if shutdown_error is not None:
                raise shutdown_error

    close = shutdown

    def _require_started(self) -> None:
        """
        Ensure that application operations are only executed
        while the application is running.
        """

        if not self._started or self._closed:
            raise ServiceUnavailableError(
                "Application is not running."
            )

    # =========================================================
    # Simulation callbacks
    # =========================================================

    def _simulation_step(self, simulation: Any) -> None:
        """
        Runtime callback executed for every simulation step.

        HTTP commands are processed before the engine advances.

        When MQTT is enabled, SimulationAdapter handles MQTT
        commands, engine stepping and telemetry publishing.
        """

        with self._state_lock:

            # Process HTTP actuator commands.
            self._process_api_commands(
                simulation.simulation_time
            )

            # Process MQTT commands and telemetry if enabled.
            if self.adapter is not None:

                self.adapter.step(simulation)

            else:

                self.engine.step(simulation)

    def _simulation_reset(self) -> None:
        """
        Runtime reset callback.

        Reset the simulation engine and clear queued API commands.
        Pending commands are marked CANCELLED.
        """

        with self._state_lock:

            if self.adapter is not None:

                # Adapter reset also resets the underlying engine
                # and its telemetry cursor.
                self.adapter.reset()

            else:

                self.engine.reset()

            # Cancel all commands that have not been executed.
            while True:

                try:

                    pending = self._command_queue.get_nowait()

                except queue.Empty:

                    break

                else:

                    record = self._commands.get(
                        pending["command_id"]
                    )

                    if record is not None:

                        record.update(
                            status="CANCELLED",
                            message=(
                                "Simulation was reset before execution."
                            ),
                            updated_at=self._now(),
                        )

                    self._command_queue.task_done()

            self._trim_command_history()

            logger.info(
                "Application simulation reset completed."
            )

    # =========================================================
    # Time utilities
    # =========================================================

    @staticmethod
    def _now() -> str:
        """Return the current UTC wall-clock timestamp."""

        return datetime.now(timezone.utc).isoformat()

    # =========================================================
    # HTTP actuator command processing
    # =========================================================

    def _process_api_commands(
        self,
        simulation_time: datetime,
    ) -> None:
        """
        Drain and execute queued HTTP actuator commands.

        This method is called exclusively from the simulation
        step callback.
        """

        while True:

            try:

                command = self._command_queue.get_nowait()

            except queue.Empty:

                return

            try:

                actuator = self.engine.actuators_by_id.get(
                    command["actuator_id"]
                )

                if actuator is None:

                    self._update_command(
                        command["command_id"],
                        "REJECTED",
                        "Unknown actuator ID.",
                    )

                    continue

                result = self.engine.command_actuator(
                    actuator_id=command["actuator_id"],
                    target_value=command["target_value"],
                    command_time=simulation_time,
                )

                self._update_command(
                    command["command_id"],
                    (
                        "ACCEPTED"
                        if result.accepted
                        else "REJECTED"
                    ),
                    result.message,
                    actual_value=result.actual_value,
                    commanded_value=result.commanded_value,
                )

            except (ValueError, KeyError) as exc:

                self._update_command(
                    command["command_id"],
                    "REJECTED",
                    str(exc),
                )

            except Exception:

                logger.exception(
                    "Unexpected API actuator command failure."
                )

                self._update_command(
                    command["command_id"],
                    "FAILED",
                    "Internal command execution error.",
                )

            finally:

                self._command_queue.task_done()

    def _update_command(
        self,
        command_id: str,
        status: str,
        message: str,
        **extra: Any,
    ) -> None:
        """
        Update command execution information.

        Completed records are eligible for history trimming.
        Pending commands are never removed.
        """

        record = self._commands.get(command_id)

        if record is not None:

            record.update(
                status=status,
                message=message,
                updated_at=self._now(),
                **extra,
            )

            self._trim_command_history()

    def _trim_command_history(self) -> None:
        """
        Keep command history bounded without deleting pending
        commands.

        If every record is pending, the history can temporarily
        exceed its configured limit. The bounded command queue
        limits how many pending commands can accumulate.
        """

        while len(self._commands) > self._command_history_limit:

            removable_id = next(
                (
                    command_id
                    for command_id, record in self._commands.items()
                    if record["status"] != "PENDING"
                ),
                None,
            )

            if removable_id is None:

                # Do not delete a command that is waiting
                # for execution.
                break

            self._commands.pop(removable_id, None)

    # =========================================================
    # Runtime controls
    # =========================================================

    def runtime_status(self) -> dict[str, Any]:
        """
        Return the current simulation runtime state.
        """

        simulation = self.configuration.simulation

        return {
            "simulation_id": simulation.simulation_id,
            "name": simulation.name,
            "status": self.runtime.status.value,
            "simulation_time": (
                self.runtime.simulation_time.isoformat()
            ),
            "step": self.runtime.step,
            "timestep_seconds": simulation.timestep_seconds,
            "speed_multiplier": self.runtime.speed_multiplier,
            "last_error": self.runtime.last_error,
            "worker_alive": self.runtime.is_thread_alive,
        }

    def start_simulation(self) -> None:

        with self._lifecycle_lock:

            self._require_started()
            self.runtime.start()

    def pause_simulation(self) -> None:

        with self._lifecycle_lock:

            self._require_started()
            self.runtime.pause()

    def resume_simulation(self) -> None:

        with self._lifecycle_lock:

            self._require_started()
            self.runtime.resume()

    def stop_simulation(self) -> None:

        with self._lifecycle_lock:

            self._require_started()
            self.runtime.stop()

    def reset_simulation(self) -> None:

        with self._lifecycle_lock:

            self._require_started()

            self.runtime.reset()

            with self._state_lock:

                # Defensive cancellation of any remaining
                # pending history records.
                for record in self._commands.values():

                    if record["status"] == "PENDING":

                        record.update(
                            status="CANCELLED",
                            message="Simulation reset.",
                            updated_at=self._now(),
                        )

                self._trim_command_history()

    def set_speed(self, speed: float) -> float:

        with self._lifecycle_lock:

            self._require_started()

            self.runtime.set_speed(speed)

            return self.runtime.speed_multiplier

    def advance_one_step(self) -> dict[str, Any]:

        with self._lifecycle_lock:

            self._require_started()

            self.runtime.advance_one_step()

            return self.runtime_status()

    # =========================================================
    # Dynamic topology discovery
    # =========================================================

    def list_farms(self) -> list[dict[str, Any]]:

        with self._state_lock:

            return [
                self._farm_dict(farm)
                for farm in self.engine.farms
            ]

    def get_farm(
        self,
        farm_id: str,
    ) -> dict[str, Any]:

        with self._state_lock:

            farm = self.engine.farms_by_id.get(farm_id)

            if farm is None:

                raise ResourceNotFoundError(
                    f"Farm '{farm_id}' was not found."
                )

            return self._farm_dict(farm)

    def list_greenhouses(
        self,
        farm_id: str,
    ) -> list[dict[str, Any]]:

        with self._state_lock:

            farm = self.engine.farms_by_id.get(farm_id)

            if farm is None:

                raise ResourceNotFoundError(
                    f"Farm '{farm_id}' was not found."
                )

            return [
                self._greenhouse_dict(
                    self.engine.greenhouses_by_id[greenhouse_id]
                )
                for greenhouse_id in farm.greenhouse_ids
                if greenhouse_id in self.engine.greenhouses_by_id
            ]

    def list_zones(
        self,
        greenhouse_id: str,
    ) -> list[dict[str, Any]]:

        with self._state_lock:

            greenhouse = self.engine.greenhouses_by_id.get(
                greenhouse_id
            )

            if greenhouse is None:

                raise ResourceNotFoundError(
                    f"Greenhouse '{greenhouse_id}' was not found."
                )

            return [
                self._zone_dict(
                    self.engine.zones_by_id[zone_id]
                )
                for zone_id in greenhouse.zone_ids
                if zone_id in self.engine.zones_by_id
            ]

    def list_zone_devices(
        self,
        zone_id: str,
    ) -> dict[str, Any]:

        with self._state_lock:

            zone = self.engine.zones_by_id.get(zone_id)

            if zone is None:

                raise ResourceNotFoundError(
                    f"Zone '{zone_id}' was not found."
                )

            return {
                "zone_id": zone_id,
                "sensors": [
                    self._sensor_dict(sensor)
                    for sensor in self.engine.sensors_by_zone.get(
                        zone_id,
                        [],
                    )
                ],
                "actuators": [
                    self._actuator_dict(actuator)
                    for actuator in self.engine.actuators_by_zone.get(
                        zone_id,
                        [],
                    )
                ],
            }

    def list_greenhouses_all(self) -> list[dict[str, Any]]:

        with self._state_lock:

            return [
                self._greenhouse_dict(item)
                for item in self.engine.greenhouses
            ]

    def list_zones_all(self) -> list[dict[str, Any]]:

        with self._state_lock:

            return [
                self._zone_dict(item)
                for item in self.engine.zones
            ]

    # =========================================================
    # Topology serialization
    # =========================================================

    @staticmethod
    def _farm_dict(farm: Any) -> dict[str, Any]:

        return {
            "farm_id": farm.farm_id,
            "name": farm.name,
            "greenhouse_ids": list(farm.greenhouse_ids),
        }

    @staticmethod
    def _greenhouse_dict(
        item: Any,
    ) -> dict[str, Any]:

        return {
            "greenhouse_id": item.greenhouse_id,
            "name": item.name,
            "farm_id": item.farm_id,
            "zone_ids": list(item.zone_ids),
            "weather_station_id": item.weather_station_id,
        }

    def _zone_dict(
        self,
        item: Any,
    ) -> dict[str, Any]:

        state = self.engine.get_zone_states().get(
            item.zone_id,
            {},
        )

        crop = self.engine.crops_by_id[item.crop_id]

        return {
            "zone_id": item.zone_id,
            "name": item.name,
            "greenhouse_id": item.greenhouse_id,
            "crop_id": item.crop_id,
            "crop_name": crop.name,
            "volume_m3": item.volume_m3,
            "floor_area_m2": item.floor_area_m2,
            "climate": state,
        }

    @staticmethod
    def _sensor_dict(
        item: Any,
    ) -> dict[str, Any]:

        return {
            "sensor_id": item.sensor_id,
            "sensor_type": item.sensor_type,
            "unit": item.unit,
            "zone_id": item.zone_id,
            "availability": item.availability.value,
            "current_value": item.current_value,
            "last_reading_at": (
                item.last_reading_at.isoformat()
                if item.last_reading_at
                else None
            ),
            "fault_active": item.fault_active,
        }

    @staticmethod
    def _actuator_dict(
        item: Any,
    ) -> dict[str, Any]:

        return {
            "actuator_id": item.actuator_id,
            "actuator_type": item.actuator_type,
            "unit": item.unit,
            "zone_id": item.zone_id,
            "min_value": item.min_value,
            "max_value": item.max_value,
            "max_rate_per_second": item.max_rate_per_second,
            "commanded_value": item.commanded_value,
            "actual_value": item.actual_value,
            "availability": item.availability.value,
            "operational_state": item.operational_state.value,
            "fault_active": item.fault_active,
        }

    # =========================================================
    # HTTP actuator commands
    # =========================================================

    def submit_actuator_command(
        self,
        actuator_id: str,
        target_value: float,
    ) -> dict[str, Any]:
        """
        Validate and enqueue an actuator command.

        This method never modifies actuator state directly.
        Actual execution occurs on the simulation thread.
        """

        with self._lifecycle_lock:

            self._require_started()

            # Validate target value.
            if isinstance(target_value, bool):

                raise ValueError(
                    "target_value must be a finite number."
                )

            if not isinstance(target_value, (int, float)):

                raise ValueError(
                    "target_value must be a finite number."
                )

            try:

                target_value = float(target_value)

            except (ValueError, OverflowError) as exc:

                raise ValueError(
                    "target_value must be a finite number."
                ) from exc

            if not math.isfinite(target_value):

                raise ValueError(
                    "target_value must be a finite number."
                )

            with self._state_lock:

                actuator = self.engine.actuators_by_id.get(
                    actuator_id
                )

                if actuator is None:

                    raise ResourceNotFoundError(
                        f"Actuator '{actuator_id}' was not found."
                    )

                if not (
                    actuator.min_value
                    <= target_value
                    <= actuator.max_value
                ):

                    raise ValueError(
                        "target_value must be between "
                        f"{actuator.min_value} and "
                        f"{actuator.max_value}."
                    )

                command_id = f"API_{uuid.uuid4().hex}"

                now = self._now()

                record = {
                    "command_id": command_id,
                    "actuator_id": actuator_id,
                    "zone_id": actuator.zone_id,
                    "target_value": target_value,
                    "status": "PENDING",
                    "message": (
                        "Command queued for execution "
                        "on the next simulation step."
                    ),
                    "actual_value": actuator.actual_value,
                    "created_at": now,
                    "updated_at": now,
                }

                command = {
                    "command_id": command_id,
                    "actuator_id": actuator_id,
                    "target_value": target_value,
                }

                try:

                    self._command_queue.put_nowait(command)

                except queue.Full as exc:

                    raise CommandQueueFullError(
                        "Actuator command queue is full."
                    ) from exc

                self._commands[command_id] = record

                self._trim_command_history()

                logger.info(
                    "Actuator command %s queued for actuator %s.",
                    command_id,
                    actuator_id,
                )

                return dict(record)

    def get_command(
        self,
        command_id: str,
    ) -> dict[str, Any]:

        with self._state_lock:

            record = self._commands.get(command_id)

            if record is None:

                raise ResourceNotFoundError(
                    f"Command '{command_id}' was not found."
                )

            return dict(record)

    def command_queue_status(self) -> dict[str, Any]:
        """
        Return command queue and history statistics.
        """

        with self._state_lock:

            counts: dict[str, int] = {}

            for record in self._commands.values():

                status = record["status"]

                counts[status] = counts.get(status, 0) + 1

            return {
                "queued": self._command_queue.qsize(),
                "queue_capacity": self._command_queue.maxsize,
                "history_size": len(self._commands),
                "history_capacity": self._command_history_limit,
                "commands_by_status": counts,
            }

    # =========================================================
    # MQTT status
    # =========================================================

    def mqtt_status(self) -> dict[str, Any]:
        """
        Return MQTT service state and statistics.

        MQTT-disabled applications return a valid disabled state.
        """

        if self.mqtt_service is None:

            return {
                "enabled": False,
                "running": False,
                "connected": False,
                "statistics": None,
            }

        stats = self.mqtt_service.get_statistics()

        return {
            "enabled": True,
            "running": stats["service_running"],
            "connected": stats["mqtt_connected"],
            "statistics": stats,
        }

    # =========================================================
    # Application health
    # =========================================================

    def health(self) -> dict[str, Any]:
        """
        Return process liveness and application readiness.

        status:
            API/application process is alive.

        ready:
            Configured application components are operational.

        MQTT connectivity is reported independently from
        simulation runtime status.
        """

        mqtt = self.mqtt_status()

        runtime_status = self.runtime.status.value

        reasons: list[str] = []

        if not self.is_started:

            reasons.append(
                "application_not_started"
            )

        if runtime_status == "ERROR":

            reasons.append(
                "simulation_runtime_error"
            )

        if mqtt["enabled"] and not mqtt["connected"]:

            reasons.append(
                "mqtt_disconnected"
            )

        return {
            "status": "ok",
            "ready": len(reasons) == 0,
            "reasons": reasons,
            "application_started": self.is_started,
            "simulation_status": runtime_status,
            "mqtt": mqtt,
        }