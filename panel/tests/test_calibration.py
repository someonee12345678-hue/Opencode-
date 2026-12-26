"""Bundle B28 part `calibrate` (panel): outcome log store, calibration
summaries for the Usage screen, and router preference for the higher
calibrated success rate."""

import tempfile
import unittest
from pathlib import Path

from panel.ledger import Ledger
from panel.register import LaneScoreStore
from panel.router import Router
from panel.tests.test_panel import job, lane
from panel.usage import LaneMeasurementUsage


def _fill(store, lane_name, *, good, count=60):
    for i in range(count):
        if good:
            high = i % 5 != 0
            store.record_calibration_outcome(
                lane_name, "code", 0.95 if high else 0.2,
                "merged_clean" if high else "needed_fixes")
        else:
            store.record_calibration_outcome(
                lane_name, "code", 0.95,
                "merged_clean" if i % 2 == 0 else "needed_fixes")


class CalibrationStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = LaneScoreStore(Path(self.tmp.name) / "scores.sqlite")

    def test_outcome_log_and_undecided_summary(self):
        _fill(self.store, "lane-a", good=True, count=10)
        summaries = self.store.calibration_summaries()
        (entry,) = summaries["lanes"]
        self.assertEqual(entry["lane"], "lane-a")
        self.assertEqual(entry["sample_count"], 10)
        self.assertEqual(entry["status"], "UNDECIDED")
        self.assertIsNone(self.store.calibrated_success_rate("lane-a", "code"))
        with self.assertRaises(ValueError):
            self.store.record_calibration_outcome("lane-a", "code", 2.0, "merged_clean")
        with self.assertRaises(ValueError):
            self.store.record_calibration_outcome("lane-a", "code", 0.5, "shrug")

    def test_calibrated_summary_has_error_and_counts(self):
        _fill(self.store, "lane-a", good=False)
        _fill(self.store, "lane-b", good=True)
        summaries = {e["lane"]: e for e in self.store.calibration_summaries()["lanes"]}
        self.assertEqual(summaries["lane-b"]["sample_count"], 60)
        self.assertEqual(summaries["lane-b"]["status"], "CALIBRATED")
        self.assertIsNotNone(summaries["lane-b"]["calibration_error"])
        self.assertGreater(
            self.store.calibrated_success_rate("lane-b", "code"),
            self.store.calibrated_success_rate("lane-a", "code"),
        )

    def test_usage_readings_include_calibration(self):
        _fill(self.store, "lane-b", good=True)
        readings = LaneMeasurementUsage(self.store).readings()
        lanes = {e["lane"]: e for e in readings["calibration"]["lanes"]}
        self.assertEqual(lanes["lane-b"]["sample_count"], 60)
        self.assertIn("calibration_error", lanes["lane-b"])


class CalibrationRouterTests(unittest.TestCase):
    def test_router_prefers_higher_calibrated_success_rate(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = LaneScoreStore(Path(tmp) / "scores.sqlite")
            _fill(store, "weak-cal", good=False)
            _fill(store, "strong-cal", good=True)
            lanes = [lane("weak-cal"), lane("strong-cal")]
            # Both lanes have the same recorded score; calibration decides.
            router = Router(lanes, Ledger(Path(tmp) / "ledger"),
                            score_store=store)
            result = router.route(job())
            self.assertEqual(result, {"status": "selected", "lane": "strong-cal"})

    def test_router_keeps_existing_order_when_undecided(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = LaneScoreStore(Path(tmp) / "scores.sqlite")
            _fill(store, "strong-cal", good=True, count=5)
            lanes = [lane("weak-cal"), lane("strong-cal")]
            router = Router(lanes, Ledger(Path(tmp) / "ledger"),
                            score_store=store)
            result = router.route(job())
            self.assertEqual(result["lane"], "weak-cal")


if __name__ == "__main__":
    unittest.main()
