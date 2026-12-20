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

from backend.agritwin.simulation.configuration import load_project_configuration
from backend.agritwin.simulation.farm_engine import FarmSimulationEngine
from backend.agritwin.simulation.runtime import SimulationRuntime

logger = logging.getLogger(__name__)


class ApplicationError(Exception):
    """Base application-layer exception."""


class ResourceNotFoundError(ApplicationError):
    pass


class ServiceUnavailableError(ApplicationError):
    pass


class CommandQueueFullError(ApplicationError):
    pass


class AgriTwinApplication:
    """Owns the configured engine, runtime, optional MQTT service and API commands.

    HTTP and MQTT network threads never mutate simulation state. HTTP commands
    are queued and executed from the runtime's simulation-step callback.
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
        if command_queue_size <= 0 or command_history_size <= 0:
            raise ValueError("Command queue and history limits must be positive.")

        self.config_dir = Path(config_dir).resolve()
        project_root = self.config_dir.parent
        self.physics_config_path = Path(physics_config_path or self.config_dir / "greenhouse_physics.yaml").resolve()
        self.mqtt_config_path = Path(mqtt_config_path or self.config_dir / "mqtt.yaml").resolve()
        self.mqtt_connection_timeout = mqtt_connection_timeout

        self.configuration = load_project_configuration(self.config_dir)
        self.engine = FarmSimulationEngine(
            self.configuration,
            physics_config_path=self.physics_config_path,
        )

        self._state_lock = threading.RLock()
        self._command_queue: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=command_queue_size)
        self._command_history_limit = command_history_size
        self._commands: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._started = False
        self._closed = False
        self.mqtt_service = None
        self.adapter = None

        mqtt_data: dict[str, Any] = {}
        if self.mqtt_config_path.exists():
            with self.mqtt_config_path.open("r", encoding="utf-8") as stream:
                mqtt_data = yaml.safe_load(stream) or {}
        mqtt_enabled = bool((mqtt_data.get("mqtt") or {}).get("enabled", False))

        if mqtt_enabled:
            # Import only when MQTT is enabled, keeping the core API usable
            # without constructing network resources in MQTT-disabled mode.
            from backend.agritwin.communication.mqtt_service import MQTTCommunicationService
            self.mqtt_service = MQTTCommunicationService(
                engine=self.engine,
                config_path=str(self.mqtt_config_path),
            )
            self.adapter = self.mqtt_service.adapter

        self.runtime = SimulationRuntime(
            simulation=self.configuration.simulation,
            step_callback=self._simulation_step,
            reset_callback=self._simulation_reset,
        )
        logger.info("AgriTwin application composed. MQTT enabled=%s", mqtt_enabled)

    @property
    def is_started(self) -> bool:
        return self._started

    def start(self) -> None:
        if self._closed:
            raise ServiceUnavailableError("Application has already been shut down; create a new instance.")
        if self._started:
            return
        try:
            if self.mqtt_service is not None:
                self.mqtt_service.start(connection_timeout=self.mqtt_connection_timeout)
            self._started = True
            logger.info("AgriTwin application started.")
        except Exception:
            logger.exception("AgriTwin application startup failed.")
            if self.mqtt_service is not None:
                try:
                    self.mqtt_service.stop()
                except Exception:
                    logger.exception("MQTT cleanup after application startup failure failed.")
            raise

    def shutdown(self) -> None:
        if self._closed:
            return
        try:
            self.runtime.stop()
        finally:
            try:
                if self.mqtt_service is not None:
                    self.mqtt_service.stop()
            finally:
                self._started = False
                self._closed = True
                logger.info("AgriTwin application shut down.")

    close = shutdown

    def _simulation_step(self, simulation: Any) -> None:
        # Serialize API command execution, engine stepping and discovery reads.
        with self._state_lock:
            self._process_api_commands(simulation.simulation_time)
            if self.adapter is not None:
                self.adapter.step(simulation)
            else:
                self.engine.step(simulation)

    def _simulation_reset(self) -> None:
        with self._state_lock:
            if self.adapter is not None:
                self.adapter.reset()
            else:
                self.engine.reset()
            while True:
                try:
                    pending = self._command_queue.get_nowait()
                except queue.Empty:
                    break
                else:
                    record = self._commands.get(pending["command_id"])
                    if record is not None:
                        record.update(status="CANCELLED", message="Simulation was reset before execution.", updated_at=self._now())
                    self._command_queue.task_done()

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def _process_api_commands(self, simulation_time: datetime) -> None:
        while True:
            try:
                command = self._command_queue.get_nowait()
            except queue.Empty:
                return
            try:
                actuator = self.engine.actuators_by_id.get(command["actuator_id"])
                if actuator is None:
                    self._update_command(command["command_id"], "REJECTED", "Unknown actuator ID.")
                    continue
                result = self.engine.command_actuator(
                    actuator_id=command["actuator_id"],
                    target_value=command["target_value"],
                    command_time=simulation_time,
                )
                self._update_command(
                    command["command_id"],
                    "ACCEPTED" if result.accepted else "REJECTED",
                    result.message,
                    actual_value=result.actual_value,
                    commanded_value=result.commanded_value,
                )
            except (ValueError, KeyError) as exc:
                self._update_command(command["command_id"], "REJECTED", str(exc))
            except Exception:
                logger.exception("Unexpected API actuator command failure.")
                self._update_command(command["command_id"], "FAILED", "Internal command execution error.")
            finally:
                self._command_queue.task_done()

    def _update_command(self, command_id: str, status: str, message: str, **extra: Any) -> None:
        record = self._commands.get(command_id)
        if record is not None:
            record.update(status=status, message=message, updated_at=self._now(), **extra)

    # Runtime controls -------------------------------------------------
    def runtime_status(self) -> dict[str, Any]:
        simulation = self.configuration.simulation
        return {
            "simulation_id": simulation.simulation_id,
            "name": simulation.name,
            "status": self.runtime.status.value,
            "simulation_time": self.runtime.simulation_time.isoformat(),
            "step": self.runtime.step,
            "timestep_seconds": simulation.timestep_seconds,
            "speed_multiplier": self.runtime.speed_multiplier,
            "last_error": self.runtime.last_error,
            "worker_alive": self.runtime.is_thread_alive,
        }

    def start_simulation(self) -> None:
        self._require_started()
        self.runtime.start()

    def pause_simulation(self) -> None:
        self.runtime.pause()

    def resume_simulation(self) -> None:
        self.runtime.resume()

    def stop_simulation(self) -> None:
        self.runtime.stop()

    def reset_simulation(self) -> None:
        self.runtime.reset()
        with self._state_lock:
            for record in self._commands.values():
                if record["status"] == "PENDING":
                    record.update(status="CANCELLED", message="Simulation reset.", updated_at=self._now())

    def set_speed(self, speed: float) -> float:
        self.runtime.set_speed(speed)
        return self.runtime.speed_multiplier

    def advance_one_step(self) -> dict[str, Any]:
        self.runtime.advance_one_step()
        return self.runtime_status()

    def _require_started(self) -> None:
        if not self._started:
            raise ServiceUnavailableError("Application is not started.")

    # Dynamic topology discovery --------------------------------------
    def list_farms(self) -> list[dict[str, Any]]:
        with self._state_lock:
            return [self._farm_dict(farm) for farm in self.engine.farms]

    def get_farm(self, farm_id: str) -> dict[str, Any]:
        with self._state_lock:
            farm = self.engine.farms_by_id.get(farm_id)
            if farm is None:
                raise ResourceNotFoundError(f"Farm '{farm_id}' was not found.")
            return self._farm_dict(farm)

    def list_greenhouses(self, farm_id: str) -> list[dict[str, Any]]:
        with self._state_lock:
            farm = self.engine.farms_by_id.get(farm_id)
            if farm is None:
                raise ResourceNotFoundError(f"Farm '{farm_id}' was not found.")
            return [self._greenhouse_dict(self.engine.greenhouses_by_id[g_id]) for g_id in farm.greenhouse_ids if g_id in self.engine.greenhouses_by_id]

    def list_zones(self, greenhouse_id: str) -> list[dict[str, Any]]:
        with self._state_lock:
            greenhouse = self.engine.greenhouses_by_id.get(greenhouse_id)
            if greenhouse is None:
                raise ResourceNotFoundError(f"Greenhouse '{greenhouse_id}' was not found.")
            return [self._zone_dict(self.engine.zones_by_id[z_id]) for z_id in greenhouse.zone_ids if z_id in self.engine.zones_by_id]

    def list_zone_devices(self, zone_id: str) -> dict[str, Any]:
        with self._state_lock:
            zone = self.engine.zones_by_id.get(zone_id)
            if zone is None:
                raise ResourceNotFoundError(f"Zone '{zone_id}' was not found.")
            return {
                "zone_id": zone_id,
                "sensors": [self._sensor_dict(item) for item in self.engine.sensors_by_zone.get(zone_id, [])],
                "actuators": [self._actuator_dict(item) for item in self.engine.actuators_by_zone.get(zone_id, [])],
            }

    def list_greenhouses_all(self) -> list[dict[str, Any]]:
        with self._state_lock:
            return [self._greenhouse_dict(item) for item in self.engine.greenhouses]

    def list_zones_all(self) -> list[dict[str, Any]]:
        with self._state_lock:
            return [self._zone_dict(item) for item in self.engine.zones]

    @staticmethod
    def _farm_dict(farm: Any) -> dict[str, Any]:
        return {"farm_id": farm.farm_id, "name": farm.name, "greenhouse_ids": list(farm.greenhouse_ids)}

    @staticmethod
    def _greenhouse_dict(item: Any) -> dict[str, Any]:
        return {"greenhouse_id": item.greenhouse_id, "name": item.name, "farm_id": item.farm_id, "zone_ids": list(item.zone_ids), "weather_station_id": item.weather_station_id}

    def _zone_dict(self, item: Any) -> dict[str, Any]:
        state = self.engine.get_zone_states().get(item.zone_id, {})
        crop = self.engine.crops_by_id[item.crop_id]
        return {"zone_id": item.zone_id, "name": item.name, "greenhouse_id": item.greenhouse_id, "crop_id": item.crop_id, "crop_name": crop.name, "volume_m3": item.volume_m3, "floor_area_m2": item.floor_area_m2, "climate": state}

    @staticmethod
    def _sensor_dict(item: Any) -> dict[str, Any]:
        return {"sensor_id": item.sensor_id, "sensor_type": item.sensor_type, "unit": item.unit, "zone_id": item.zone_id, "availability": item.availability.value, "current_value": item.current_value, "last_reading_at": item.last_reading_at.isoformat() if item.last_reading_at else None, "fault_active": item.fault_active}

    @staticmethod
    def _actuator_dict(item: Any) -> dict[str, Any]:
        return {"actuator_id": item.actuator_id, "actuator_type": item.actuator_type, "unit": item.unit, "zone_id": item.zone_id, "min_value": item.min_value, "max_value": item.max_value, "max_rate_per_second": item.max_rate_per_second, "commanded_value": item.commanded_value, "actual_value": item.actual_value, "availability": item.availability.value, "operational_state": item.operational_state.value, "fault_active": item.fault_active}

    # Commands ---------------------------------------------------------
    def submit_actuator_command(self, actuator_id: str, target_value: float) -> dict[str, Any]:
        if isinstance(target_value, bool) or not isinstance(target_value, (int, float)) or not math.isfinite(target_value):
            raise ValueError("target_value must be a finite number.")
        with self._state_lock:
            actuator = self.engine.actuators_by_id.get(actuator_id)
            if actuator is None:
                raise ResourceNotFoundError(f"Actuator '{actuator_id}' was not found.")
            if not actuator.min_value <= float(target_value) <= actuator.max_value:
                raise ValueError(f"target_value must be between {actuator.min_value} and {actuator.max_value}.")
            command_id = f"API_{uuid.uuid4().hex}"
            now = self._now()
            record = {
                "command_id": command_id,
                "actuator_id": actuator_id,
                "zone_id": actuator.zone_id,
                "target_value": float(target_value),
                "status": "PENDING",
                "message": "Command queued for execution on the next simulation step.",
                "actual_value": actuator.actual_value,
                "created_at": now,
                "updated_at": now,
            }
            try:
                self._command_queue.put_nowait({"command_id": command_id, "actuator_id": actuator_id, "target_value": float(target_value)})
            except queue.Full as exc:
                raise CommandQueueFullError("Actuator command queue is full.") from exc
            self._commands[command_id] = record
            while len(self._commands) > self._command_history_limit:
                self._commands.popitem(last=False)
            return dict(record)

    def get_command(self, command_id: str) -> dict[str, Any]:
        with self._state_lock:
            record = self._commands.get(command_id)
            if record is None:
                raise ResourceNotFoundError(f"Command '{command_id}' was not found.")
            return dict(record)

    def mqtt_status(self) -> dict[str, Any]:
        if self.mqtt_service is None:
            return {"enabled": False, "running": False, "connected": False, "statistics": None}
        stats = self.mqtt_service.get_statistics()
        return {"enabled": True, "running": stats["service_running"], "connected": stats["mqtt_connected"], "statistics": stats}

    def health(self) -> dict[str, Any]:
        return {"status": "ok", "application_started": self._started, "simulation_status": self.runtime.status.value, "mqtt": self.mqtt_status()}
