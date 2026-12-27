from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.agritwin.application import AgriTwinApplication
from backend.api.app import create_app


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class TestAgriTwinApplicationAPI(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.config_dir = Path(self.temp_dir.name) / "config"
        shutil.copytree(PROJECT_ROOT / "config", self.config_dir)
        mqtt_path = self.config_dir / "mqtt.yaml"
        content = mqtt_path.read_text(encoding="utf-8").replace("enabled: True", "enabled: false")
        mqtt_path.write_text(content, encoding="utf-8")
        self.service = AgriTwinApplication(config_dir=self.config_dir)
        self.client_context = TestClient(create_app(application=self.service))
        self.client = self.client_context.__enter__()

    def tearDown(self) -> None:
        self.client_context.__exit__(None, None, None)
        self.temp_dir.cleanup()

    def test_health_and_mqtt_disabled_mode(self) -> None:
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["application_started"])
        self.assertFalse(response.json()["mqtt"]["enabled"])

    def test_configuration_driven_topology_discovery(self) -> None:
        farms = self.client.get("/api/farms").json()["items"]
        self.assertGreater(len(farms), 0)
        farm_id = farms[0]["farm_id"]
        greenhouses = self.client.get(f"/api/farms/{farm_id}/greenhouses").json()["items"]
        self.assertGreater(len(greenhouses), 0)
        zones = self.client.get(f"/api/greenhouses/{greenhouses[0]['greenhouse_id']}/zones").json()["items"]
        self.assertGreater(len(zones), 0)
        devices = self.client.get(f"/api/zones/{zones[0]['zone_id']}/devices").json()
        self.assertIn("sensors", devices)
        self.assertIn("actuators", devices)

    def test_global_topology_endpoints(self) -> None:
        greenhouses = self.client.get("/api/greenhouses")
        zones = self.client.get("/api/zones")

        self.assertEqual(greenhouses.status_code, 200)
        self.assertEqual(zones.status_code, 200)

        self.assertIsInstance(greenhouses.json()["items"], list)
        self.assertIsInstance(zones.json()["items"], list)

        self.assertGreater(len(greenhouses.json()["items"]), 0)
        self.assertGreater(len(zones.json()["items"]), 0)

    def test_unknown_resources_return_404(self) -> None:
        self.assertEqual(self.client.get("/api/farms/UNKNOWN").status_code, 404)
        self.assertEqual(self.client.get("/api/zones/UNKNOWN/devices").status_code, 404)

    def test_actuator_command_executes_on_simulation_step(self) -> None:
        zones = self.client.get("/api/zones").json()["items"]
        self.assertGreater(len(zones), 0)

        zone_id = zones[0]["zone_id"]

        devices = self.client.get(
            f"/api/zones/{zone_id}/devices"
        ).json()
        actuator = devices["actuators"][0]
        response = self.client.post(
            f"/api/actuators/{actuator['actuator_id']}/commands",
            json={"target_value": 35},
        )
        self.assertEqual(response.status_code, 202)
        command = response.json()
        self.assertEqual(command["status"], "PENDING")

        # Start and pause before the first wall-clock tick, then advance one
        # deterministic step. The command is executed inside that step.
        self.client.post("/api/simulation/start")
        self.client.post("/api/simulation/pause")
        self.client.post("/api/simulation/step")
        final = self.client.get(f"/api/commands/{command['command_id']}").json()
        self.assertEqual(final["status"], "ACCEPTED")

    def test_command_queue_status_endpoint(self) -> None:
        response = self.client.get("/api/commands/status")

        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.json(), dict)

    def test_unknown_command_returns_404(self) -> None:
        response = self.client.get("/api/commands/UNKNOWN_COMMAND")

        self.assertEqual(response.status_code, 404)

    def test_unknown_actuator_returns_404(self) -> None:
        response = self.client.post(
            "/api/actuators/UNKNOWN_ACTUATOR/commands",
            json={"target_value": 50},
        )

        self.assertEqual(response.status_code, 404)

    def test_multiple_commands_are_processed(self) -> None:
        zones = self.client.get("/api/zones").json()["items"]
        zone_id = zones[0]["zone_id"]

        devices = self.client.get(
            f"/api/zones/{zone_id}/devices"
        ).json()

        actuators = devices["actuators"]
        self.assertGreaterEqual(len(actuators), 2)

        commands = []

        for actuator in actuators[:2]:
            target = (
                actuator["min_value"]
                + (actuator["max_value"] - actuator["min_value"]) * 0.25
            )

            response = self.client.post(
                f"/api/actuators/{actuator['actuator_id']}/commands",
                json={"target_value": target},
            )

            self.assertEqual(response.status_code, 202)
            commands.append(response.json())

        self.client.post("/api/simulation/start")
        self.client.post("/api/simulation/pause")
        self.client.post("/api/simulation/step")

        for command in commands:
            result = self.client.get(
                f"/api/commands/{command['command_id']}"
            )

            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json()["status"], "ACCEPTED")

        queue_status = self.client.get("/api/commands/status").json()
        self.assertEqual(queue_status["queued"], 0)

    def test_reset_cancels_pending_commands(self) -> None:
        self.client.post("/api/simulation/start")
        self.client.post("/api/simulation/pause")

        zones = self.client.get("/api/zones").json()["items"]
        zone_id = zones[0]["zone_id"]

        devices = self.client.get(
            f"/api/zones/{zone_id}/devices"
        ).json()

        actuator = devices["actuators"][0]

        response = self.client.post(
            f"/api/actuators/{actuator['actuator_id']}/commands",
            json={"target_value": 35},
        )

        self.assertEqual(response.status_code, 202)

        command = response.json()
        self.assertEqual(command["status"], "PENDING")

        reset_response = self.client.post("/api/simulation/reset")
        self.assertEqual(reset_response.status_code, 200)

        result = self.client.get(
            f"/api/commands/{command['command_id']}"
        ).json()

        self.assertEqual(result["status"], "CANCELLED")

        queue_status = self.client.get("/api/commands/status").json()
        self.assertEqual(queue_status["queued"], 0)

    def test_invalid_actuator_target_returns_422(self) -> None:
        response = self.client.post(
            "/api/actuators/WINDOW_T01/commands",
            json={"target_value": 100000},
        )
        self.assertEqual(response.status_code, 422)

    def test_invalid_runtime_transition_returns_409(self) -> None:
        response = self.client.post("/api/simulation/pause")
        self.assertEqual(response.status_code, 409)


if __name__ == "__main__":
    unittest.main(verbosity=2)