from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class BrokerConfig:
    host: str
    port: int
    keepalive_seconds: int
    protocol: str


@dataclass(frozen=True)
class ClientConfig:
    client_id: str
    reconnect_delay_seconds: int
    max_reconnect_delay_seconds: int


@dataclass(frozen=True)
class QueueConfig:
    max_size: int


@dataclass(frozen=True)
class TopicConfig:
    prefix: str
    version: str


@dataclass(frozen=True)
class MQTTConfig:
    enabled: bool
    broker: BrokerConfig
    client: ClientConfig
    qos: int
    queue: QueueConfig
    topics: TopicConfig


def _require_mapping(value: Any, name: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"'{name}' must be a YAML mapping.")

    return value


def _require_string(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"'{name}' must be a non-empty string.")

    return value.strip()


def _require_integer(
    value: Any,
    name: str,
    minimum: int,
    maximum: int | None = None,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"'{name}' must be an integer.")

    if value < minimum:
        raise ValueError(f"'{name}' must be >= {minimum}.")

    if maximum is not None and value > maximum:
        raise ValueError(f"'{name}' must be <= {maximum}.")

    return value


def _validate_topic_component(value: str, name: str) -> str:
    if not value:
        raise ValueError(f"'{name}' cannot be empty.")

    if any(character in value for character in ("/", "+", "#")):
        raise ValueError(
            f"'{name}' cannot contain '/', '+' or '#'."
        )

    return value


def load_mqtt_config(
    config_path: str | Path = "config/mqtt.yaml",
) -> MQTTConfig:

    path = Path(config_path)

    if not path.exists():
        raise FileNotFoundError(
            f"MQTT configuration file not found: {path}"
        )

    with path.open("r", encoding="utf-8") as file:
        raw = yaml.safe_load(file)

    root = _require_mapping(raw, "root")
    mqtt = _require_mapping(root.get("mqtt"), "mqtt")

    enabled = mqtt.get("enabled")

    if not isinstance(enabled, bool):
        raise ValueError("'mqtt.enabled' must be a boolean.")

    broker_data = _require_mapping(
        mqtt.get("broker"), "mqtt.broker"
    )

    client_data = _require_mapping(
        mqtt.get("client"), "mqtt.client"
    )

    queue_data = _require_mapping(
        mqtt.get("queue"), "mqtt.queue"
    )

    topics_data = _require_mapping(
        mqtt.get("topics"), "mqtt.topics"
    )

    broker = BrokerConfig(
        host=_require_string(
            broker_data.get("host"),
            "mqtt.broker.host",
        ),
        port=_require_integer(
            broker_data.get("port"),
            "mqtt.broker.port",
            1,
            65535,
        ),
        keepalive_seconds=_require_integer(
            broker_data.get("keepalive_seconds"),
            "mqtt.broker.keepalive_seconds",
            1,
        ),
        protocol=_require_string(
            broker_data.get("protocol"),
            "mqtt.broker.protocol",
        ),
    )

    if broker.protocol not in ("3.1.1", "5.0"):
        raise ValueError(
            "MQTT protocol must be either '3.1.1' or '5.0'."
        )

    client = ClientConfig(
        client_id=_require_string(
            client_data.get("client_id"),
            "mqtt.client.client_id",
        ),
        reconnect_delay_seconds=_require_integer(
            client_data.get("reconnect_delay_seconds"),
            "mqtt.client.reconnect_delay_seconds",
            1,
        ),
        max_reconnect_delay_seconds=_require_integer(
            client_data.get("max_reconnect_delay_seconds"),
            "mqtt.client.max_reconnect_delay_seconds",
            1,
        ),
    )

    if (
        client.max_reconnect_delay_seconds
        < client.reconnect_delay_seconds
    ):
        raise ValueError(
            "Maximum reconnect delay cannot be smaller "
            "than the initial reconnect delay."
        )

    qos = _require_integer(
        mqtt.get("qos"),
        "mqtt.qos",
        0,
        2,
    )

    queue = QueueConfig(
        max_size=_require_integer(
            queue_data.get("max_size"),
            "mqtt.queue.max_size",
            1,
        )
    )

    prefix = _validate_topic_component(
        _require_string(
            topics_data.get("prefix"),
            "mqtt.topics.prefix",
        ),
        "mqtt.topics.prefix",
    )

    version = _validate_topic_component(
        _require_string(
            topics_data.get("version"),
            "mqtt.topics.version",
        ),
        "mqtt.topics.version",
    )

    topics = TopicConfig(
        prefix=prefix,
        version=version,
    )

    return MQTTConfig(
        enabled=enabled,
        broker=broker,
        client=client,
        qos=qos,
        queue=queue,
        topics=topics,
    )