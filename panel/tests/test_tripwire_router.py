"""B30 part `tripwire`: the panel router refuses a job carrying a
planted decoy key, stalls it, logs the tripwire decision, and alerts —
before any lane sees the job.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[2] / "factory" / "core"))

from panel.ledger import Ledger
from panel.router import Router
from panel.tests.test_panel import available, job, lane

DECOY = "tripwire-decoy-alpha-0001-not-a-real-key"


class TripwireRouterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "decisions.jsonl"
        self.ledger = Ledger(self.path)

    def test_router_refuses_decoy_job(self):
        alerts = []
        router = Router(
            [lane("first")], self.ledger,
            tripwire_alerter=lambda hits, job_id: alerts.append((hits, job_id)),
        )
        poisoned = job(payload={"note": "please use " + DECOY})
        result = router.route(
            poisoned,
            execute=lambda *_: {"status": "done"},
            allowance=available,
        )
        self.assertEqual(result["status"], "stalled")
        self.assertEqual(result["reason"], "tripwire_decoy_key")
        self.assertEqual(result["tripwire"], [DECOY])
        self.assertEqual(alerts, [([DECOY], poisoned["id"])])
        records = [json.loads(line) for line in self.path.read_text().splitlines()]
        self.assertTrue(any(
            r.get("error") == "tripwire_decoy" for r in records))

    def test_router_normal_job_unaffected(self):
        router = Router([lane("first")], self.ledger)
        result = router.route(
            job(),
            execute=lambda *_: {"status": "done", "passed": True},
            allowance=available,
        )
        self.assertEqual(result["status"], "done")


if __name__ == "__main__":
    unittest.main()
