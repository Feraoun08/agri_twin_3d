import unittest

from backend.agritwin.communication.simulation_adapter import (
    SimulationAdapter,
)


class FakeTelemetry:

    def __init__(self):
        self.records = []

    def get_json_records(self):
        return list(self.records)


class FakeEngine:

    def __init__(self):

        self.telemetry = FakeTelemetry()
        self.step_calls = 0
        self.reset_calls = 0

    def step(self, simulation):

        self.step_calls += 1

        self.telemetry.records.append({
            "event_id": f"event-{self.step_calls}",
            "event_type": "SENSOR_READING",
        })

    def reset(self):

        self.reset_calls += 1
        self.step_calls = 0
        self.telemetry.records.clear()


class FakePublisher:

    def __init__(self):
        self.published_batches = []

    def publish_records(self, records):
        self.published_batches.append(list(records))


class TestSimulationAdapter(unittest.TestCase):

    def setUp(self):

        self.engine = FakeEngine()
        self.publisher = FakePublisher()

        self.adapter = SimulationAdapter(
            engine=self.engine,
            publisher=self.publisher,
        )

    def test_step_calls_engine(self):

        self.adapter.step(simulation=None)

        self.assertEqual(self.engine.step_calls, 1)

    def test_new_records_are_published(self):

        self.adapter.step(simulation=None)

        self.assertEqual(
            len(self.publisher.published_batches),
            1,
        )

        self.assertEqual(
            len(self.publisher.published_batches[0]),
            1,
        )

    def test_old_records_are_not_republished(self):

        self.adapter.step(simulation=None)
        self.adapter.step(simulation=None)

        self.assertEqual(
            len(self.publisher.published_batches),
            2,
        )

        self.assertEqual(
            len(self.publisher.published_batches[0]),
            1,
        )

        self.assertEqual(
            len(self.publisher.published_batches[1]),
            1,
        )

        self.assertEqual(
            self.publisher.published_batches[1][0]["event_id"],
            "event-2",
        )

    def test_reset_clears_cursor(self):

        self.adapter.step(simulation=None)

        self.adapter.reset()

        self.assertEqual(self.engine.reset_calls, 1)

        self.adapter.step(simulation=None)

        self.assertEqual(
            len(self.publisher.published_batches),
            2,
        )

        self.assertEqual(
            self.publisher.published_batches[1][0]["event_id"],
            "event-1",
        )

    def test_detects_clear_and_repopulation(self):

        self.adapter.step(simulation=None)

        # Simulate a telemetry clear followed by new records
        # before the adapter gets another opportunity to inspect.
        self.engine.telemetry.records.clear()

        self.engine.telemetry.records.extend([
            {
                "event_id": "new-event-1",
                "event_type": "SENSOR_READING",
            }
        ])

        self.adapter.publish_new_telemetry()

        self.assertEqual(
            len(self.publisher.published_batches),
            2,
        )

        self.assertEqual(
            self.publisher.published_batches[1][0]["event_id"],
            "new-event-1",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)