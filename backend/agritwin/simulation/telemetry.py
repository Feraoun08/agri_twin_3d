
from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4
from typing import Any

from backend.agritwin.simulation.domain import (
    DataSource,
    TelemetryEventType,
    TelemetryRecord,
)


SCHEMA_VERSION = "1.0"


def _enum_member(enum_class, preferred_names: tuple[str, ...]):
    """Resolve an enum member while tolerating different member naming."""
    for name in preferred_names:
        if hasattr(enum_class, name):
            return getattr(enum_class, name)

    members = list(enum_class)

    if not members:
        raise ValueError(f"{enum_class.__name__} has no members.")

    return members[0]


def _json_safe(value: Any) -> Any:
    """Convert dataclasses, enums and timestamps into JSON-safe values."""
    if isinstance(value, Enum):
        return value.value

    if isinstance(value, datetime):
        return value.isoformat()

    if is_dataclass(value):
        return _json_safe(asdict(value))

    if isinstance(value, dict):
        return {
            str(key): _json_safe(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]

    return value


class TelemetryBuilder:
    """
    Converts simulation outputs into versioned TelemetryRecord objects.

    This class does not publish MQTT messages or write to a database.
    """

    def __init__(self):
        self._records: list[TelemetryRecord] = []

        self._simulator_source = _enum_member(
            DataSource,
            ("SIMULATOR", "SIMULATED", "SIMULATION"),
        )

    @staticmethod
    def _event_type(name: str):
        return getattr(TelemetryEventType, name)

    @staticmethod
    def _validate_timestamp(value: datetime, name: str) -> None:
        if not isinstance(value, datetime):
            raise TypeError(f"{name} must be a datetime.")

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(f"{name} must be timezone-aware.")

    def _build_record(
        self,
        simulation,
        event_type_name: str,
        simulation_time: datetime,
        farm_id: str,
        greenhouse_id: str,
        zone_id: str | None,
        payload: dict[str, Any],
        device_id: str | None = None,
        emitted_at: datetime | None = None,
    ) -> TelemetryRecord:

        self._validate_timestamp(simulation_time, "simulation_time")

        if emitted_at is None:
            emitted_at = datetime.now(timezone.utc)

        self._validate_timestamp(emitted_at, "emitted_at")

        record = TelemetryRecord(
            schema_version=SCHEMA_VERSION,
            event_id=str(uuid4()),
            simulation_id=simulation.simulation_id,
            simulation_time=simulation_time,
            emitted_at=emitted_at,
            step=simulation.step,
            source=self._simulator_source,
            farm_id=farm_id,
            greenhouse_id=greenhouse_id,
            zone_id=zone_id,
            device_id=device_id,
            event_type=self._event_type(event_type_name),
            payload=payload,
        )

        self._records.append(record)
        return record

    def build_sensor_record(
        self,
        reading,
        simulation,
        farm_id: str,
        greenhouse_id: str,
    ) -> TelemetryRecord:

        return self._build_record(
            simulation=simulation,
            event_type_name="SENSOR_READING",
            simulation_time=reading.simulation_time,
            emitted_at=reading.emitted_at,
            farm_id=farm_id,
            greenhouse_id=greenhouse_id,
            zone_id=reading.zone_id,
            device_id=reading.sensor_id,
            payload={
                "sensor_type": reading.sensor_type,
                "value": reading.value,
                "unit": reading.unit,
            },
        )

    def build_actuator_record(
        self,
        actuator,
        simulation,
        farm_id: str,
        greenhouse_id: str,
        simulation_time: datetime,
    ) -> TelemetryRecord:

        return self._build_record(
            simulation=simulation,
            event_type_name="ACTUATOR_STATE",
            simulation_time=simulation_time,
            farm_id=farm_id,
            greenhouse_id=greenhouse_id,
            zone_id=actuator.zone_id,
            device_id=actuator.actuator_id,
            payload={
                "actuator_type": actuator.actuator_type,
                "unit": actuator.unit,
                "commanded_value": actuator.commanded_value,
                "actual_value": actuator.actual_value,
                "availability": _json_safe(actuator.availability),
                "operational_state": _json_safe(
                    actuator.operational_state
                ),
                "fault_active": actuator.fault_active,
            },
        )

    def build_fault_record(
        self,
        fault_event,
        simulation,
        farm_id: str,
        greenhouse_id: str,
        zone_id: str,
    ) -> TelemetryRecord:

        return self._build_record(
            simulation=simulation,
            event_type_name="FAULT_EVENT",
            simulation_time=fault_event.simulation_time,
            farm_id=farm_id,
            greenhouse_id=greenhouse_id,
            zone_id=zone_id,
            device_id=fault_event.target_id,
            payload={
                "fault_id": fault_event.fault_id,
                "target_type": fault_event.target_type,
                "target_id": fault_event.target_id,
                "fault_type": fault_event.fault_type,
                "event_type": fault_event.event_type,
                "severity": fault_event.severity,
                "parameters": fault_event.parameters,
            },
        )

    def build_simulation_event(
        self,
        simulation,
        simulation_time: datetime,
        farm_id: str,
        greenhouse_id: str,
        event_name: str,
        details: dict[str, Any] | None = None,
    ) -> TelemetryRecord:

        return self._build_record(
            simulation=simulation,
            event_type_name="SIMULATION_EVENT",
            simulation_time=simulation_time,
            farm_id=farm_id,
            greenhouse_id=greenhouse_id,
            zone_id=None,
            device_id=None,
            payload={
                "event_name": event_name,
                "details": details or {},
            },
        )

    def get_records(self) -> list[TelemetryRecord]:
        return list(self._records)

    def get_json_records(self) -> list[dict[str, Any]]:
        return [
            _json_safe(record)
            for record in self._records
        ]

    def to_json_lines(self) -> str:
        """Return one JSON telemetry event per line."""
        return "\n".join(
            json.dumps(record, ensure_ascii=False)
            for record in self.get_json_records()
        )

    def clear(self) -> None:
        self._records.clear()
