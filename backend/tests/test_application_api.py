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
        content = mqtt_path.read_text(encoding="utf-8").replace("enabled: true", "enabled: false")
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

    def test_unknown_resources_return_404(self) -> None:
        self.assertEqual(self.client.get("/api/farms/UNKNOWN").status_code, 404)
        self.assertEqual(self.client.get("/api/zones/UNKNOWN/devices").status_code, 404)

    def test_actuator_command_executes_on_simulation_step(self) -> None:
        devices = self.client.get("/api/zones/GH01_ZONE_01/devices").json()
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
