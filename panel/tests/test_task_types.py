"""Synthetic certifications test the capability gate, without provider calls."""
import json
import tempfile
import unittest
from pathlib import Path
from panel.envelope import validate
from panel.ledger import Ledger
from panel.router import Router
from panel.jobs import JobStore
from panel.tests.test_panel import job, lane, available


def certified(name, task="T9", score=.95, tier="standard", **changes):
    result = lane(name, **changes)
    result.update(tier=tier, tested="tested", capability_profile={
        "bars_version": "v0", "measured": {
            task: {"score": score, "run_id": "CERT-fixture-1", "hard_gates_passed": True}
        }
    })
    return result


class TaskTypeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ledger = Ledger(self.root / "routing.jsonl")

    def test_unknown_halts_and_preference_cannot_bypass(self):
        unknown = dict(lane("unknown"), tested="untested", capability_profile={})
        router = Router([unknown], self.ledger)
        task = job(task_type="T5")
        for preferred in (None, "unknown"):
            result = router.route(task, preferred_lane=preferred, allowance=available,
                                  execute=lambda *_: self.fail("unmeasured dispatch"))
            self.assertEqual(result["status"], "stalled")
        self.assertEqual(self.ledger.decisions()[0]["task_type"], "T5")
        self.assertEqual(router.route(job())["reason"], "measure_first")

    def test_lowest_able_and_hard_gate(self):
        weak = certified("weak", score=.70, tier="cheap")
        cheap = certified("cheap", score=.94, tier="cheap")
        high = certified("high", score=.98, tier="frontier")
        failed = certified("failed", score=1, tier="cheap")
        failed["capability_profile"]["measured"]["T9"]["hard_gates_passed"] = False
        router = Router([weak, high, failed, cheap], self.ledger)
        self.assertEqual(router.route(job(task_type="T9"))["lane"], "cheap")
        self.assertEqual(router.route(job(task_type="T9"), preferred_lane="weak")["status"],
                         "stalled")
        cheap["tested"] = "untested"
        self.assertEqual(router.route(job(task_type="T9"))["lane"], "high")

    def test_type_is_recorded_and_validated(self):
        from panel.task_types import task_type
        self.assertEqual(task_type(job()), "T9")
        self.assertEqual(task_type(job(kind="scrape")), "T2")
        self.assertEqual(task_type(job(task_type="T5")), "T5")
        with self.assertRaises(ValueError):
            validate(job(task_type="T99"))
        store = JobStore(self.root / "jobs.sqlite3")
        self.addCleanup(store.close)
        item = job()
        record = store.create(item)
        self.assertEqual(record["task_type"], "T9")
        self.assertEqual(record["envelope"], item)

if __name__ == "__main__":
    unittest.main()
