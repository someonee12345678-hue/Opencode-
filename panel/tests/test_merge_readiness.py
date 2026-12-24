"""Bundle B15 part `spec`: merge-readiness rate on the panel Usage screen."""

import tempfile
import unittest
from pathlib import Path

from panel.api import PanelData
from panel.register import LaneScoreStore
from panel.usage import LaneMeasurementUsage


class MergeReadinessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = LaneScoreStore(Path(self.tmp.name) / "scores.sqlite3")

    def test_rates_are_per_lane(self):
        self.store.record_merge_readiness("codex", merged_without_fix_rounds=True)
        self.store.record_merge_readiness("codex", merged_without_fix_rounds=False)
        self.store.record_merge_readiness("factory", merged_without_fix_rounds=True)
        self.assertEqual(self.store.merge_readiness(), {"lanes": [
            {"lane": "codex", "marked_ready": 2,
             "merged_without_fix_rounds": 1, "rate": 0.5},
            {"lane": "factory", "marked_ready": 1,
             "merged_without_fix_rounds": 1, "rate": 1.0},
        ]})

    def test_usage_readings_and_panel_payload_carry_merge_readiness(self):
        self.store.record_merge_readiness("muse", merged_without_fix_rounds=True)
        readings = LaneMeasurementUsage(self.store).readings()
        self.assertEqual(
            readings["merge_readiness"]["lanes"][0]["lane"], "muse",
        )
        data = PanelData(lanes=[], score_store=self.store)
        payload = data.usage()
        self.assertEqual(payload["merge_readiness"]["lanes"], [{
            "lane": "muse", "marked_ready": 1,
            "merged_without_fix_rounds": 1, "rate": 1.0,
        }])

    def test_record_requires_a_boolean_outcome(self):
        with self.assertRaises(ValueError):
            self.store.record_merge_readiness("codex", merged_without_fix_rounds=1)


if __name__ == "__main__":
    unittest.main()
