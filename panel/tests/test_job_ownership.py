"""Bundle B28 part `spec`: one owner per job + the hand-off cap.

Rule 1: the shared job record carries an explicit ``owner`` (the lease
holder), shown in the HTTP/MCP claim responses and on the Queue screen,
plus an ownership history. Rule 2: hand-offs are counted against the
job spec's cap (default 3); at the cap the job is stalled, never passed
round again. Help requests keep their own cap of 2.
"""

import time
import unittest
from pathlib import Path

from panel.jobs import JobStore


def make_job(job_id, *, cap=None, lane="codex"):
    job = {
        "id": job_id, "text": "public example", "privacy": "public",
        "steps": [{"name": "code", "lane": lane}],
    }
    if cap is not None:
        job["spec"] = {
            "goal": "public example",
            "lane_limits": {"*": {"max_handoffs": cap}},
        }
    return job


class OwnerTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        from unittest.mock import patch
        from panel.tests.test_panel import fixture_register

        # Ownership and handoff tests use synthetic certified lanes. Since
        # #742, operational capability alone cannot qualify a claim.
        guard = patch("panel.jobs.load_register", side_effect=fixture_register)
        guard.start()
        self.addCleanup(guard.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = JobStore(Path(self.tmp.name) / "jobs.sqlite3")
        self.addCleanup(self.store.close)

    def test_owner_is_explicit_and_history_is_kept(self):
        self.store.create(make_job("own-job"))
        record = self.store.get("own-job")
        self.assertIsNone(record["owner"])
        self.assertEqual(record["owner_history"], [])

        claim = self.store.claim("codex")
        self.assertEqual(claim["owner"], "codex")
        record = self.store.get("own-job")
        self.assertEqual(record["owner"], "codex")
        self.assertEqual(record["lease_lane"], "codex")
        history = record["owner_history"]
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["owner"], "codex")
        self.assertEqual(history[0]["step"], 0)
        self.assertIsNone(history[0]["ended_at"])

        self.assertTrue(self.store.result(
            "own-job", claim["lease_token"], {"status": "done"},
            test_result=True,
        ))
        record = self.store.get("own-job")
        self.assertIsNone(record["owner"])
        history = record["owner_history"]
        self.assertEqual(len(history), 1)
        self.assertIsNotNone(history[0]["ended_at"])
        self.assertEqual(history[0]["end_event"], "step_result")
        self.assertEqual(self.store.owner_history("own-job"), history)

    def test_uncertified_explicit_claim_cannot_acquire_ownership(self):
        from unittest.mock import patch
        from panel.tests.test_panel import fixture_register

        lanes = fixture_register()
        codex = next(item for item in lanes if item["name"] == "codex")
        codex["tested"] = "untested"
        codex["capability_profile"] = {}
        with patch("panel.jobs.load_register", return_value=lanes):
            self.store.create(make_job("unmeasured-job"))
            with self.assertRaises(PermissionError):
                self.store.claim("codex")
        record = self.store.get("unmeasured-job")
        self.assertIsNone(record["owner"])
        self.assertIsNone(record["lease_lane"])
        self.assertEqual(record["owner_history"], [])
        self.assertEqual(record["handoff_count"], 0)

    def test_factory_claim_sets_owner(self):
        self.store.enqueue({
            "id": "factory-job", "text": "public example",
            "target": "generic", "privacy": "public",
        })
        claim = self.store.factory_claim()
        self.assertEqual(claim["owner"], claim["lane"])
        self.assertEqual(self.store.get("factory-job")["owner"], claim["lane"])

    def test_checkpoint_reassignments_count_and_stall_at_default_cap(self):
        self.store.create(make_job("cap-job"))
        lanes = ["codex", "factory", "codex", "factory"]
        claim = self.store.claim(lanes[0])
        for index, next_lane in enumerate(lanes[1:], 1):
            self.assertTrue(self.store.checkpoint(
                "cap-job", claim["lease_token"], {"brief": "public example"},
                release=True, next_lane=next_lane,
            ))
            record = self.store.get("cap-job")
            self.assertEqual(record["handoff_count"], index)
            if index < 3:
                self.assertNotEqual(record["status"], "stalled")
                claim = self.store.claim(next_lane)
                self.assertIsNotNone(claim)
                self.assertEqual(
                    self.store.get("cap-job")["owner"], next_lane)
        # The third hand-off reached the default cap of 3: stalled, no
        # owner, and no lane can claim it again.
        record = self.store.get("cap-job")
        self.assertEqual(record["status"], "stalled")
        self.assertTrue(record["stalled"])
        self.assertIsNone(record["owner"])
        self.assertEqual(
            [item["kind"] for item in record["handoffs"]],
            ["reassignment", "reassignment", "reassignment"],
        )
        self.assertIsNone(self.store.claim("codex"))
        self.assertIsNone(self.store.claim("factory"))

    def test_spec_cap_overrides_default(self):
        self.store.create(make_job("cap-one", cap=1))
        claim = self.store.claim("codex")
        self.assertTrue(self.store.checkpoint(
            "cap-one", claim["lease_token"], {"brief": "public example"},
            release=True, next_lane="factory",
        ))
        record = self.store.get("cap-one")
        self.assertEqual(record["handoff_cap"], 1)
        self.assertEqual(record["status"], "stalled")

    def test_expired_lease_takeover_counts_as_handoff(self):
        self.store.create(make_job("takeover-job"))
        claim = self.store.claim("codex", lease_seconds=0.05)
        self.assertEqual(claim["owner"], "codex")
        time.sleep(0.07)
        # The lease has expired, so another lane can reserve the job:
        # that takeover is a hand-off.
        self.assertTrue(self.store.reserve_external(
            "takeover-job", "factory", "external-token",
            time.time() + 60,
        ))
        record = self.store.get("takeover-job")
        self.assertEqual(record["owner"], "factory")
        self.assertEqual(record["handoff_count"], 1)
        self.assertEqual(record["handoffs"][0]["kind"], "reassignment")
        self.assertEqual(
            [entry["owner"] for entry in record["owner_history"]],
            ["codex", "factory"],
        )

    def test_help_request_cap_stays_two(self):
        from panel.jobs import MAX_HELPERS_PER_JOB

        self.assertEqual(MAX_HELPERS_PER_JOB, 2)
        self.store.create(make_job("help-cap-job"))
        claim = self.store.claim("codex")
        events = [
            self.store.request_help(
                "help-cap-job", claim["lease_token"],
                stuck_on="stuck", kind="review",
            ) for _ in range(3)
        ]
        self.assertEqual(
            [event["status"] for event in events],
            ["open", "open", "fallback"],
        )
        # Review help never takes over, so no hand-offs were counted.
        self.assertEqual(self.store.get("help-cap-job")["handoff_count"], 0)


class QueueOwnerTests(unittest.TestCase):
    def test_queue_payload_shows_owner(self):
        import os
        import tempfile
        from unittest.mock import patch

        from panel.controller import Controller
        from panel.tests.test_panel import job

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        shared = root / "shared.sqlite3"
        with patch.dict(os.environ, {"OPENCODE_JOBS_DB": str(shared)}):
            controller = Controller(
                root / "state", status_path=root / "status.md", lanes=[],
            )
            self.addCleanup(controller.close)
            envelope = job()
            controller.submit(envelope)
            store = JobStore(shared)
            self.addCleanup(store.close)
            self.assertTrue(store.reserve_external(
                envelope["id"], "codex", "queue-token", time.time() + 60,
            ))
            panel_jobs = controller.panel_jobs()
            item = next(
                entry for entry in panel_jobs
                if entry["job_id"] == envelope["id"]
            )
            self.assertEqual(item["owner"], "codex")


if __name__ == "__main__":
    unittest.main()
