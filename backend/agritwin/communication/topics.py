from dataclasses import dataclass

from .mqtt_config import TopicConfig


@dataclass(frozen=True)
class TopicBuilder:

    config: TopicConfig

    def __post_init__(self):
        self._validate_component(
            self.config.prefix, "prefix"
        )
        self._validate_component(
            self.config.version, "version"
        )

    @staticmethod
    def _validate_component(value: str, name: str) -> str:

        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"Topic component '{name}' cannot be empty."
            )

        if any(char in value for char in ("/", "+", "#")):
            raise ValueError(
                f"Topic component '{name}' contains "
                "an invalid MQTT character."
            )

        return value

    def _id(self, value: str, name: str) -> str:
        return self._validate_component(value, name)

    @property
    def root(self) -> str:
        return f"{self.config.prefix}/{self.config.version}"

    def sensor_telemetry(
        self,
        farm_id: str,
        greenhouse_id: str,
        zone_id: str,
        sensor_id: str,
    ) -> str:

        return (
            f"{self.root}/farms/{self._id(farm_id, 'farm_id')}"
            f"/greenhouses/{self._id(greenhouse_id, 'greenhouse_id')}"
            f"/zones/{self._id(zone_id, 'zone_id')}"
            f"/sensors/{self._id(sensor_id, 'sensor_id')}"
            "/telemetry"
        )

    def actuator_state(
        self,
        farm_id: str,
        greenhouse_id: str,
        zone_id: str,
        actuator_id: str,
    ) -> str:

        return (
            f"{self.root}/farms/{self._id(farm_id, 'farm_id')}"
            f"/greenhouses/{self._id(greenhouse_id, 'greenhouse_id')}"
            f"/zones/{self._id(zone_id, 'zone_id')}"
            f"/actuators/{self._id(actuator_id, 'actuator_id')}"
            "/state"
        )

    def actuator_command(
        self,
        farm_id: str,
        greenhouse_id: str,
        zone_id: str,
        actuator_id: str,
    ) -> str:

        return (
            f"{self.root}/farms/{self._id(farm_id, 'farm_id')}"
            f"/greenhouses/{self._id(greenhouse_id, 'greenhouse_id')}"
            f"/zones/{self._id(zone_id, 'zone_id')}"
            f"/actuators/{self._id(actuator_id, 'actuator_id')}"
            "/command"
        )

    def actuator_ack(
        self,
        farm_id: str,
        greenhouse_id: str,
        zone_id: str,
        actuator_id: str,
    ) -> str:

        return (
            f"{self.root}/farms/{self._id(farm_id, 'farm_id')}"
            f"/greenhouses/{self._id(greenhouse_id, 'greenhouse_id')}"
            f"/zones/{self._id(zone_id, 'zone_id')}"
            f"/actuators/{self._id(actuator_id, 'actuator_id')}"
            "/ack"
        )

    def zone_faults(
        self,
        farm_id: str,
        greenhouse_id: str,
        zone_id: str,
    ) -> str:

        return (
            f"{self.root}/farms/{self._id(farm_id, 'farm_id')}"
            f"/greenhouses/{self._id(greenhouse_id, 'greenhouse_id')}"
            f"/zones/{self._id(zone_id, 'zone_id')}"
            "/faults"
        )

    def farm_events(self, farm_id: str) -> str:

        return (
            f"{self.root}/farms/{self._id(farm_id, 'farm_id')}"
            "/events"
        )

    def farm_availability(self, farm_id: str) -> str:

        return (
            f"{self.root}/farms/{self._id(farm_id, 'farm_id')}"
            "/availability"
        )

    '''
    agritwin/v1/farms/{farm_id}/greenhouses/{greenhouse_id}/zones/{zone_id}/sensors/{sensor_id}/telemetry

agritwin/v1/farms/{farm_id}/greenhouses/{greenhouse_id}/zones/{zone_id}/actuators/{actuator_id}/state

agritwin/v1/farms/{farm_id}/greenhouses/{greenhouse_id}/zones/{zone_id}/actuators/{actuator_id}/command

agritwin/v1/farms/{farm_id}/greenhouses/{greenhouse_id}/zones/{zone_id}/actuators/{actuator_id}/ack

agritwin/v1/farms/{farm_id}/greenhouses/{greenhouse_id}/zones/{zone_id}/faults

agritwin/v1/farms/{farm_id}/events

agritwin/v1/farms/{farm_id}/availability
    '''