"""Regression tests for the register/acceptance batch (25 Dec 2026).

Covers: the merged lane register's invariants, the one meaning of
success in panel/jobs.py (H2/H3/H4), paused-lane refusal at job creation
(H5), legal jobs never stored public (H10), and the cross-scheduler
claim lock that keeps two schedulers from starting the same job.
"""
import tempfile
import unittest
from pathlib import Path

from panel.jobs import JobStore
from panel.register import load_register


class RegisterMergeTests(unittest.TestCase):
    def test_union_of_both_registers(self):
        lanes = {item["name"]: item for item in load_register()}
        # 40 on main + 27 on the Hermes branch - 25 shared = 42.
        self.assertEqual(len(lanes), 42)
        for name in ("hermes", "hermes-backup"):
            self.assertIn(name, lanes)
            # Off since 27 Dec 2026: Hermes is not a job lane, no job lane on Oathbreaker.
            self.assertFalse(lanes[name]["on"])

    def test_off_in_either_list_stays_off(self):
        lanes = {item["name"]: item for item in load_register()}
        # groq was off on main, on in the branch list: stays off.
        self.assertFalse(lanes["groq"]["on"])
        self.assertFalse(lanes["deepseek-web"]["on"])

    def test_account_fields_unified_and_shared_oathbreaker_marked(self):
        lanes = load_register()
        for item in lanes:
            self.assertEqual(item["account"], item["provider_account"])
        shared = {item["name"] for item in lanes if item.get("shared_account")}
        self.assertIn("oathbreaker-glm-5.3", shared)
        self.assertIn("hermes", shared)
        for item in lanes:
            if item.get("shared_account"):
                self.assertIn("ONE account", item["account_note"])

    def test_untested_marking(self):
        lanes = {item["name"]: item for item in load_register()}
        self.assertEqual(lanes["hermes"]["tested"], "tested")
        self.assertEqual(lanes["phone-qwen3"]["tested"], "tested")
        self.assertEqual(lanes["oathbreaker-glm-5.3"]["tested"], "untested")
        self.assertTrue(all("tested" in item for item in lanes.values()))


class SuccessMeaningTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        from panel.tests.test_panel import fixture_register
        guard = patch("panel.jobs.load_register", side_effect=fixture_register)
        guard.start()
        self.addCleanup(guard.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = JobStore(Path(self.tmp.name) / "jobs.sqlite3")
        self.addCleanup(self.store.close)

    def _job(self, job_id, steps):
        self.store.create({"id": job_id, "text": "public example",
                           "privacy": "public", "steps": steps})

    def test_h2_no_done_without_a_recorded_test(self):
        self._job("h2", [{"name": "code", "lane": "codex"}])
        claim = self.store.claim("codex")
        self.store.result("h2", claim["lease_token"], {"status": "done"})
        self.assertNotEqual(self.store.get("h2")["status"], "done")
        # With a passing test recorded, the same step completes.
        claim = self.store.claim("codex")
        self.store.result("h2", claim["lease_token"], {"status": "done"},
                          test_result=True)
        self.assertEqual(self.store.get("h2")["status"], "done")

    def test_h3_failed_final_step_is_failed(self):
        self._job("h3", [{"name": "code", "lane": "codex"}])
        claim = self.store.claim("codex")
        self.store.result("h3", claim["lease_token"], {"status": "failed"},
                          test_result=True)
        self.assertEqual(self.store.get("h3")["status"], "failed")

    def test_review_step_must_approve(self):
        self._job("rv", [{"name": "code", "lane": "codex"},
                         {"name": "review", "lane": "codex"}])
        claim = self.store.claim("codex")
        self.store.result("rv", claim["lease_token"], {"status": "done"},
                          test_result=True)
        claim = self.store.claim("codex")
        self.store.result("rv", claim["lease_token"], {"status": "failed"})
        self.assertEqual(self.store.get("rv")["status"], "failed")

    def test_h4_factory_completion_needs_proof_not_words(self):
        self.store.enqueue({"id": "h4", "text": "public example",
                            "privacy": "public", "origin": "github"})
        claim = self.store.factory_claim()
        self.assertFalse(self.store.factory_complete(
            "h4", claim["lease_token"],
            {"status": "done", "message": "pull request not merged"}))
        self.assertNotEqual(self.store.get("h4")["status"], "done")
        self.assertTrue(self.store.factory_complete(
            "h4", claim["lease_token"],
            {"status": "done",
             "proof": {"ok": True,
                       "steps": [{"step": 1, "checks": {"ok": True}}]}}))
        self.assertEqual(self.store.get("h4")["status"], "done")

    def test_h5_paused_lane_refused_at_creation(self):
        with self.assertRaises(ValueError):
            self.store.create({"id": "h5", "text": "public example",
                               "privacy": "public",
                               "steps": [{"name": "code",
                                          "lane": "deepseek-web"}]})

    def test_h10_legal_job_never_stored_public(self):
        self.store.create({"id": "h10", "text": "made-up legal example",
                           "legal": True, "privacy": "public",
                           "steps": [{"name": "code", "lane": "codex"}]})
        self.assertNotEqual(self.store.get("h10")["job"]["privacy"], "public")
        with self.assertRaises(PermissionError):
            self.store.public_context("h10")
        self.store.create({"id": "h10b", "text": "made-up legal example",
                           "legal": True, "privacy": "public",
                           "steps": [{"name": "code", "lane": "codex"}]},
                          share_cleared=True)
        self.assertEqual(self.store.get("h10b")["job"]["privacy"], "public")

    def test_scheduler_claim_lock_excludes_other_schedulers(self):
        self.assertTrue(self.store.scheduler_claim("job-x", "factory-v2"))
        self.assertTrue(self.store.scheduler_claim("job-x", "factory-v2"))
        self.assertFalse(self.store.scheduler_claim("job-x", "software-factory"))
        self.assertEqual(self.store.scheduler_owner("job-x"), "factory-v2")
        self.assertTrue(self.store.scheduler_release("job-x", "factory-v2"))
        self.assertTrue(self.store.scheduler_claim("job-x", "software-factory"))


if __name__ == "__main__":
    unittest.main()


class StructuredRegisterAcceptanceTests(unittest.TestCase):
    def test_adapter_names_and_benched_muse(self):
        from panel.register import HARNESSES
        lanes = load_register()
        self.assertTrue(all(lane["harness"] in HARNESSES for lane in lanes))
        self.assertTrue(all(isinstance(lane["limits_v2"], list) for lane in lanes))
        by_name = {lane["name"]: lane for lane in lanes}
        self.assertFalse(by_name["muse"]["on"])
        self.assertTrue(by_name["chatgpt"]["automatic"])
        self.assertTrue(all(lane["backup"] != "muse" for lane in lanes if lane["on"]))
        self.assertFalse(by_name["qwen-paste"]["automatic"])
        self.assertIn("verify", by_name["oathbreaker-glm-5.3"]["harness_settings"])
