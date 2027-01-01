import tempfile
import unittest
from pathlib import Path

from panel.ledger import Ledger
from panel.register import LaneScoreStore
from panel.router import Router
from panel.tests.test_panel import job, lane


class DecisionFeedbackTests(unittest.TestCase):
    def test_route_records_reference_and_runner_up(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = Ledger(Path(directory) / "route.jsonl")
            task = job()
            Router([lane("alpha"), lane("beta")], ledger).route(task)
            decision = ledger.decisions()[0]
            self.assertEqual(decision["reference"], task["id"])
            self.assertEqual(decision["runner_up"], "beta")
            self.assertEqual(decision["reason_code"], "selected")

    def test_feedback_counts_distinct_decisions_and_keeps_first_answer(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LaneScoreStore(Path(directory) / "scores.sqlite")
            for key in ("one", "two", "three"):
                store.record_decision_feedback(key, "selected", "disagree", "beta", None)
            store.record_decision_feedback("one", "selected", "disagree", "beta", None)
            self.assertEqual(store.repeated_disagreements(), ["selected"])
            with self.assertRaises(ValueError):
                store.record_decision_feedback("one", "selected", "agree", None, None)

    def test_disagreement_creates_one_rerun_with_fresh_approval(self):
        from unittest.mock import patch

        from panel.controller import Controller
        from panel.tests.test_panel import available

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.dict("os.environ", {"PANEL_LANE_SCORE_PATH": str(root / "scores")}):
                controller = Controller(root / "state", lanes=[lane("alpha"), lane("beta")],
                                        status_path=root / "status", meters={})
                try:
                    task = job()
                    controller.submit(task)
                    controller.run_queue(execute=lambda *_: "done", allowance=available)
                    decision = controller.router.ledger.decisions()[0]
                    first = controller.decision_feedback(decision["decision_id"], "disagree")
                    second = controller.decision_feedback(decision["decision_id"], "disagree")
                    self.assertEqual(first, second)
                    retry = controller.db.execute(
                        "SELECT state, takeover_lane, approved FROM jobs WHERE id=?",
                        (first["rerun_job_id"],),
                    ).fetchone()
                    self.assertEqual(retry, ("approval", "beta", 0))
                finally:
                    controller.close()

    def test_self_audit_proposes_only_known_format_codes(self):
        from factory.core.factory.self_audit import SelfAudit

        audit = SelfAudit(None, None, None, feedback_source=lambda: ["selected", "arbitrary text"])
        self.assertEqual([item["id"] for item in audit.feedback_proposals()],
                         ["routing-feedback-selected"])
