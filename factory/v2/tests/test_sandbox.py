import tempfile
import unittest
import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[3]))
from pathlib import Path

from factory.v2.core import FactoryError, Job, Queue
from factory.v2.sandbox import SetupCache, render_workflow, run_loop


def make_queue(tmp):
    queue = Queue(Path(tmp))
    job = Job("build the thing")
    queue.add(job)
    queue.approve(job.id, "Micah")
    return queue, job


class SandboxTests(unittest.TestCase):
    def test_workflow_template_renders_job_and_cache(self):
        text = render_workflow("j-abc123")
        self.assertIn("factory-v2-sandbox-j-abc123", text)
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
            with self.assertRaises(FactoryError):
                run_loop(queue, job.id, lambda r, out: None,
                         lambda: (0, "ok"), mode="cloud")

    def test_setup_cache_is_saved_and_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = SetupCache(Path(tmp))
            self.assertFalse(cache.fresh(now=1000.0))
            cache.record(["python-3.11"])
            self.assertTrue(cache.fresh(now=cache.load()["saved_at"] + 10))
            self.assertFalse(cache.fresh(now=cache.load()["saved_at"] + 999999))


if __name__ == "__main__":
    unittest.main()
