import tempfile
import unittest
import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[3]))
from pathlib import Path

from factory.v2.core import FactoryError, Job, Queue
from factory.v2.sandbox import (
    PROOT_NOTE, SetupCache, counts_as_docker_pass, dispatch_docker_lane, render_workflow, run_loop,
)


def make_queue(tmp):
    queue = Queue(Path(tmp))
    job = Job("build the thing")
    queue.add(job)
    queue.approve(job.id, "Micah")
    return queue, job


class SandboxTests(unittest.TestCase):
    def test_workflow_template_renders_job_and_cache(self):
        text = render_workflow("j-abc123")
        self.assertIn("name: factory-v2-sandbox\n", text)
        self.assertNotIn("factory-v2-sandbox-j-abc123", text)
        self.assertIn("actions/cache", text)
        self.assertIn("sandbox_runner", text)
        self.assertIn("secrets.GLM_API_KEY", text)
        self.assertNotIn("{job_id}", text)

    def test_loop_passes_on_second_round_and_stores_proofs(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue, job = make_queue(tmp)
            outcomes = iter([(1, "fail"), (0, "ok")])
            result = run_loop(queue, job.id, lambda r, out: None,
                              lambda: next(outcomes))
            self.assertTrue(result["passed"])
            self.assertEqual(result["rounds"], 2)
            proofs = queue.get(job.id).proofs
            self.assertEqual([p["passed"] for p in proofs], [False, True])

    def test_loop_gives_up_after_max_rounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue, job = make_queue(tmp)
            result = run_loop(queue, job.id, lambda r, out: None,
                              lambda: (1, "nope"), max_rounds=3)
            self.assertFalse(result["passed"])
            self.assertEqual(result["rounds"], 3)

    def test_proot_mode_accepted_and_unknown_mode_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue, job = make_queue(tmp)
            result = run_loop(queue, job.id, lambda r, out: None,
                              lambda: (0, "ok"), mode="proot")
            self.assertEqual(result["mode"], "proot")
            self.assertEqual(result["note"], PROOT_NOTE)
            self.assertFalse(result["docker_proof"])
            self.assertFalse(counts_as_docker_pass(result))
            with self.assertRaises(FactoryError):
                run_loop(queue, job.id, lambda r, out: None,
                         lambda: (0, "ok"), mode="cloud")

    def test_docker_work_goes_through_shared_ubuntu_lane(self):
        import importlib
        from unittest import mock
        try:
            platform_checks = importlib.import_module("factory.platform_checks")
        except ImportError:
            platform_checks = importlib.import_module(
                "factory.core.factory.platform_checks"
            )
        calls = []

        def fake(config, job_id, code, platform, checks, deadline):
            calls.append((config, job_id, code, platform, checks))
            return {"runtime_ok": True, "reason": "runtime checks passed",
                    "run_id": 51964883971, "artifact_id": 9}

        with mock.patch.object(platform_checks, "dispatch_platform_check", fake):
            proof = dispatch_docker_lane(
                {"repo": "example/project"}, "job-1", "def solved(): return 1",
                [["python", "-c", "pass"]], 999,
            )
        self.assertEqual(calls[0][3], "ubuntu")
        self.assertTrue(proof["passed"])
        self.assertEqual(proof["lane"], "ubuntu")
        self.assertEqual(proof["sandbox"], "docker")
        self.assertEqual(proof["run_id"], 51964883971)
        self.assertTrue(counts_as_docker_pass(proof))

    def test_docker_lane_down_is_not_a_docker_pass(self):
        import importlib
        from unittest import mock
        try:
            platform_checks = importlib.import_module("factory.platform_checks")
        except ImportError:
            platform_checks = importlib.import_module(
                "factory.core.factory.platform_checks"
            )
        with mock.patch.object(
            platform_checks, "dispatch_platform_check",
            lambda *args: {"runtime_ok": False, "reason": "hosted checks not configured"},
        ):
            proof = dispatch_docker_lane({}, "job-1", "def solved(): return 1", [], 999)
        self.assertFalse(proof["passed"])
        self.assertFalse(proof["check_failed"])
        self.assertIsNone(proof["sandbox"])
        self.assertIn("hosted checks not configured", proof["reason"])
        self.assertFalse(counts_as_docker_pass(proof))

    def test_setup_cache_is_saved_and_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = SetupCache(Path(tmp))
            self.assertFalse(cache.fresh(now=1000.0))
            cache.record(["python-3.11"])
            self.assertTrue(cache.fresh(now=cache.load()["saved_at"] + 10))
            self.assertFalse(cache.fresh(now=cache.load()["saved_at"] + 999999))


if __name__ == "__main__":
    unittest.main()
