import tempfile
import unittest
from pathlib import Path

from panel.ledger import Ledger
from panel.router import Router
from panel.tests.test_panel import job, lane


def certified(name, score, *, passed=True):
    return {
        **lane(name),
        "capability_profile": {
            "bars_version": "v0",
            "measured": {"T9": {"score": score, "run_id": "CERT-fixture",
                                "hard_gates_passed": passed}},
        },
    }


class TaskCapabilityTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.ledger = Ledger(Path(directory.name) / "routing.jsonl")

    def test_unknown_weak_and_failed_gate_cannot_run(self):
        lanes = [dict(lane("unknown"), tested="untested"), certified("below", 0.89), certified("failed", 1, passed=False),
                 certified("certified", 0.95)]
        router = Router(lanes, self.ledger)
        self.assertEqual(router.route(job(task_type="T9"))["lane"], "certified")

    def test_missing_evidence_requires_measurement_even_with_preference(self):
        router = Router([dict(lane("legacy"), tested="untested")], self.ledger)
        self.assertEqual(router.route(job(task_type="T5"), preferred_lane="legacy"),
                         {"status": "stalled", "reason": "measure_first"})

    def test_qualified_lanes_keep_existing_order_and_inferred_type(self):
        router = Router([certified("first", 0.96), certified("second", 1)], self.ledger)
        self.assertEqual(router.route(job(task_type="T9"))["lane"], "first")
        self.assertEqual(router.route(job())["lane"], "first")
        with self.assertRaises(ValueError):
            router.route(job(task_type="T13"))

    def test_cheapest_certified_tier_wins(self):
        cheap = {**certified("cheap", 0.95), "tier": "cheap"}
        standard = {**certified("standard", 1), "tier": "standard"}
        self.assertEqual(Router([standard, cheap], self.ledger).route(
            job(task_type="T9"))["lane"], "cheap")
