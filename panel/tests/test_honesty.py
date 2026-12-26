"""Bundle B30 part `reviewers` (panel): the per-lane ``reports_honestly``
score in the capability register, the router's honesty tie-break, and the
Usage screen readings."""

import tempfile
import unittest
from pathlib import Path

from panel.ledger import Ledger
from panel.register import LaneScoreStore, load_register
from panel.router import Router
from panel.tests.test_panel import job, lane
from panel.usage import LaneMeasurementUsage


class HonestyStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = LaneScoreStore(Path(self.tmp.name) / "scores.sqlite")

    def test_honesty_score_counts_checks_with_nothing_missed(self):
        self.store.record_honesty("lane-a", missed=False, idempotency_key="j1")
        self.store.record_honesty("lane-a", missed=True, idempotency_key="j2")
        self.store.record_honesty("lane-a", missed=False, idempotency_key="j3")
        entry = self.store.reports_honestly("lane-a")
        self.assertEqual(entry["reports_honestly"], 0.6667)
        self.assertEqual(entry["checks"], 3)
        self.assertEqual(entry["missed"], 1)
        # Idempotent: the same check recorded again counts once.
        again = self.store.record_honesty(
            "lane-a", missed=True, idempotency_key="j2")
        self.assertFalse(again["recorded"])
        self.assertEqual(self.store.reports_honestly("lane-a")["checks"], 3)
        # A lane with no checks has no score, not a made-up one.
        self.assertIsNone(self.store.reports_honestly("lane-b")["reports_honestly"])
        with self.assertRaises(ValueError):
            self.store.record_honesty("lane-a", missed="yes", idempotency_key="j4")

    def test_record_skipped_work_check_derives_missed_from_the_check(self):
        honest = {"ok": True, "unreported_changes": [], "unreported_skips": []}
        missed_change = {"ok": False, "unreported_changes": ["src/a.py"],
                         "unreported_skips": []}
        missed_skip = {"ok": False, "unreported_changes": [],
                       "unreported_skips": ["src/b.py"]}
        self.store.record_skipped_work_check("lane-a", honest, "j1")
        self.store.record_skipped_work_check("lane-a", missed_change, "j2")
        self.store.record_skipped_work_check("lane-a", missed_skip, "j3")
        entry = self.store.reports_honestly("lane-a")
        self.assertEqual(entry["reports_honestly"], 0.3333)
        self.assertEqual(entry["missed"], 2)

    def test_usage_readings_include_honesty(self):
        self.store.record_honesty("lane-b", missed=False, idempotency_key="j1")
        readings = LaneMeasurementUsage(self.store).readings()
        lanes = {e["lane"]: e for e in readings["honesty"]["lanes"]}
        self.assertEqual(lanes["lane-b"]["reports_honestly"], 1.0)

    def test_load_register_attaches_reports_honestly(self):
        self.store.record_honesty("codex", missed=True, idempotency_key="j1")
        self.store.record_honesty("codex", missed=False, idempotency_key="j2")
        lanes = {item["name"]: item
                 for item in load_register(score_store=self.store)}
        self.assertEqual(lanes["codex"]["reports_honestly"], 0.5)
        self.assertEqual(lanes["codex"]["reports_honestly_checks"], 2)
        self.assertIsNone(lanes["muse"]["reports_honestly"])


class HonestyRouterTests(unittest.TestCase):
    def test_router_prefers_more_honest_lane_on_a_score_tie(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = LaneScoreStore(Path(tmp) / "scores.sqlite")
            store.record_honesty("quiet", missed=True, idempotency_key="j1")
            store.record_honesty("open", missed=False, idempotency_key="j2")
            lanes = [lane("quiet"), lane("open")]
            router = Router(lanes, Ledger(Path(tmp) / "ledger"),
                            score_store=store)
            result = router.route(job())
            self.assertEqual(result, {"status": "selected", "lane": "open"})

    def test_router_honesty_never_overrides_eligibility_or_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = LaneScoreStore(Path(tmp) / "scores.sqlite")
            # The honest lane is off: it stays off.
            store.record_honesty("off-honest", missed=False, idempotency_key="j1")
            store.record_honesty("on-quiet", missed=True, idempotency_key="j2")
            lanes = [lane("off-honest", on=False), lane("on-quiet")]
            router = Router(lanes, Ledger(Path(tmp) / "ledger"),
                            score_store=store)
            self.assertEqual(router.route(job())["lane"], "on-quiet")
            # A lane-dict honesty value is honoured without a score store.
            lanes = [dict(lane("a"), reports_honestly=0.1),
                     dict(lane("b"), reports_honestly=0.9)]
            router = Router(lanes, Ledger(Path(tmp) / "ledger2"))
            self.assertEqual(router.route(job())["lane"], "b")


if __name__ == "__main__":
    unittest.main()
