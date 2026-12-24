import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from panel.api import PanelData
from panel.controller import Controller
from panel.critics import CriticSteps, standing_rules
from panel.ledger import Ledger
from panel.router import Router
from panel.tests.test_panel import available, job, lane


class CriticTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        score_env = patch.dict(
            os.environ,
            {"PANEL_LANE_SCORE_PATH": str(self.path / "lane-scores.sqlite")},
        )
        score_env.start()
        self.addCleanup(score_env.stop)
        self.lanes = [lane("author", backup="reviewer", provider="author-provider"),
                      lane("reviewer", backup="author", provider="reviewer-provider")]
        self.router = Router(self.lanes, Ledger(self.path / "routing.jsonl"))

    def review_job(self, **changes):
        return job(payload={"action": "critic_review", "author_lane": "author",
                            "subject": "diff", "source": "example change"}, **changes)

    def test_factory_step_routes_to_other_lane_and_verifies_findings(self):
        calls = []
        finding = {"severity": "high", "file": "example.py", "line": 2,
                   "claim": "missing check", "test": "test_example"}

        def model(selected, request):
            calls.append((selected["name"], request))
            return {"risk": "high", "findings": [finding]}

        checks = []
        steps = CriticSteps(model, lambda item: checks.append(item) or True)
        result = steps.run(self.router, self.review_job(), allowance=available)
        self.assertEqual(result["lane"], "reviewer")
        self.assertEqual(result["result"]["verdict"], "REVIEW VERDICT: FAIL")
        self.assertEqual(checks, [finding])
        self.assertEqual(calls[0][1]["subject"], "diff")
        self.assertNotIn("example change", (self.path / "routing.jsonl").read_text())

    def test_unverified_finding_is_not_a_pass(self):
        finding = {"severity": "low", "file": "missing.py", "line": 99,
                   "claim": "claim", "test": "test_example"}
        steps = CriticSteps(lambda *_: {"risk": "low", "findings": [finding]},
                            lambda _: False)
        result = steps.run(self.router, self.review_job(), allowance=available)
        self.assertEqual(result["result"]["verdict"], "REVIEW VERDICT: INCONCLUSIVE")
        self.assertFalse(result["result"]["findings"][0]["verified"])

    def test_author_cannot_be_fallback_and_unknown_author_is_rejected(self):
        router = Router(self.lanes,
                        Ledger(self.path / "routing.jsonl"))
        steps = CriticSteps(lambda *_: (_ for _ in ()).throw(RuntimeError()), lambda _: True)
        result = steps.run(router, self.review_job(), allowance=available)
        self.assertEqual(result["status"], "stalled")
        bad = self.review_job()
        bad["payload"]["author_lane"] = "unknown"
        with self.assertRaises(ValueError):
            steps.run(router, bad, allowance=available)

    def test_same_or_unknown_provider_cannot_review(self):
        steps = CriticSteps(lambda *_: self.fail("not independent"), lambda _: False)
        for provider in ("author-provider", "unknown"):
            router = Router([self.lanes[0], lane("reviewer", provider=provider)],
                            Ledger(self.path / "routing.jsonl"))
            self.assertEqual(steps.run(router, self.review_job(), allowance=available)["status"],
                             "stalled")

    def test_conversation_covers_rules_and_checks_evidence_lines(self):
        def model(_, request):
            return [{"id": rule["id"], "status": "followed", "line": 1}
                    for rule in request["rules"]]

        task = job(payload={"action": "conversation_critic", "author_lane": "author",
                            "source": "fictional evidence\nanother line"})
        steps = CriticSteps(model, lambda _: False, verify_instruction=lambda *_: True)
        result = steps.run(self.router, task, allowance=available)["result"]
        self.assertEqual(len(result["instructions"]), len(standing_rules()))
        self.assertEqual(result["instructions"][0]["evidence"], "fictional evidence")
        self.assertEqual(result["instructions"][0]["status"], "followed")
        incomplete = CriticSteps(lambda *_: [], lambda _: False)
        self.assertEqual(incomplete.run(self.router, task, allowance=available)["status"], "stalled")
        invalid = CriticSteps(lambda _, request: [
            {"id": rule["id"], "status": "followed", "line": 99}
            for rule in request["rules"]], lambda _: False)
        self.assertEqual(invalid.run(self.router, task, allowance=available)["status"], "stalled")
        no_evidence = CriticSteps(lambda _, request: [
            {"id": rule["id"], "status": "followed", "line": None}
            for rule in request["rules"]], lambda _: False)
        reviewed = no_evidence.run(self.router, task, allowance=available)["result"]
        self.assertTrue(all(item["status"] == "unknown" for item in reviewed["instructions"]))
        unverified = CriticSteps(model, lambda _: False).run(
            self.router, task, allowance=available)["result"]
        self.assertTrue(all(item["status"] == "unknown" for item in unverified["instructions"]))

    def test_manual_lane_and_invalid_subject_do_not_call_model(self):
        router = Router([self.lanes[0], lane("reviewer", automatic=False, provider="reviewer-provider")],
                        Ledger(self.path / "routing.jsonl"))
        steps = CriticSteps(lambda *_: self.fail("manual model call"), lambda _: False)
        self.assertEqual(steps.run(router, self.review_job(), allowance=available)["status"], "manual")
        task = self.review_job()
        task["payload"]["subject"] = "other"
        with self.assertRaises(ValueError):
            steps.run(router, task, allowance=available)

    def test_panel_queue_publishes_only_sanitized_public_results(self):
        data = PanelData(ledger_path=self.path / "routing.jsonl")
        steps = CriticSteps(lambda *_: {"risk": "low", "findings": []}, lambda _: False,
                            publish=data.critic_sink(lambda result: result))
        controller = Controller(self.path / "state", lanes=self.lanes,
                                status_path=self.path / "status.md")
        self.addCleanup(controller.close)
        task = self.review_job()
        controller.submit(task)
        controller.run_queue(execute=steps.execute, allowance=available)
        self.assertEqual(controller.jobs()[0]["state"], "done")
        logs = data.logs(10)["logs"]
        critic = next(record for record in logs if record["event"] == "critic_result")
        self.assertEqual(critic["job_id"], task["id"])
        self.assertEqual(critic["result"]["verdict"], "REVIEW VERDICT: PASS")
        self.assertNotIn("example change", json.dumps(logs))
        self.assertNotIn("REVIEW VERDICT", (self.path / "state" / "routing.jsonl").read_text())
        data.critic_sink(lambda _: None)(task, self.lanes[1], {"example": "not published"})
        self.assertNotIn("not published", json.dumps(data.logs(10)))

    def test_private_source_is_loaded_locally_and_never_published(self):
        published = []
        task = job(privacy="micah", payload_ref="local-example",
                   payload={"action": "critic_review", "author_lane": "author", "subject": "plan"})
        steps = CriticSteps(lambda _, request: {"risk": "low", "findings": []},
                            lambda _: False, publish=lambda *args: published.append(args),
                            load_source=lambda _: "private example")
        result = steps.run(self.router, task, allowance=available)
        self.assertEqual(result["status"], "done")
        self.assertEqual(published, [])
        self.assertNotIn("private example", (self.path / "routing.jsonl").read_text())
        controller = Controller(self.path / "state", lanes=self.lanes,
                                status_path=self.path / "status.md")
        self.addCleanup(controller.close)
        controller.submit(task)
        controller.run_queue(execute=steps.execute, allowance=available)
        self.assertEqual(controller.jobs()[0]["state"], "done")
        self.assertNotIn("private example", (self.path / "state" / "controller.sqlite3")
                         .read_bytes().decode("latin1"))


if __name__ == "__main__":
    unittest.main()
