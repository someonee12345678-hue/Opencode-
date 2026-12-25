import tempfile
import unittest
import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[3]))
from pathlib import Path

from factory.v2.core import FactoryError, Job, Queue
from factory.v2.pipeline import (FlakyTracker, build_code_map, define_job,
                                 review_change, test_before_publish)


def make_queue(tmp):
    queue = Queue(Path(tmp))
    job = Job("build the thing")
    queue.add(job)
    queue.approve(job.id, "Micah")
    return queue, job


class PipelineTests(unittest.TestCase):
    def test_job_must_be_defined_by_a_failing_test(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue = Queue(Path(tmp))
            with self.assertRaises(FactoryError):
                define_job(queue, "goal", "")
            job = define_job(queue, "goal", "test_widget_renders")
            self.assertEqual(queue.get(job.id).failing_test, "test_widget_renders")

    def test_code_map_ranks_relevant_files_and_lists_symbols(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "widget.py").write_text(
                "def render_widget():\n    return 'widget'\n", encoding="utf-8")
            (root / "other.py").write_text(
                "def unrelated():\n    return 1\n", encoding="utf-8")
            result = build_code_map(root, ["widget"])
            self.assertEqual(result[0]["file"], "widget.py")
            self.assertIn("render_widget", result[0]["symbols"])
            self.assertEqual(len(result), 1)

    def test_second_model_review_is_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue, job = make_queue(tmp)
            ok = review_change(queue, job.id, "diff",
                               lambda diff: ("approve", "looks right"),
                               reviewer="chatgpt")
            self.assertTrue(ok)
            proof = queue.get(job.id).proofs[-1]
            self.assertEqual(proof["name"], "review:chatgpt")
            self.assertTrue(proof["passed"])

    def test_flaky_flag_needs_a_fail_then_a_pass(self):
        tracker = FlakyTracker()
        self.assertEqual(tracker.record("t", True), "passed")
        self.assertEqual(tracker.record("u", False), "failed")
        self.assertEqual(tracker.record("u", True), "flaky")
        self.assertTrue(tracker.is_flaky("u"))
        self.assertFalse(tracker.is_flaky("t"))

    def test_publish_opens_pr_only_when_suite_and_review_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue, job = make_queue(tmp)
            opened = []
            self.assertFalse(test_before_publish(
                queue, job.id, lambda: (0, "suite ok"), opened.append))
            self.assertEqual(opened, [])  # no reviewer yet: gate stays closed
            queue2, job2 = make_queue(tmp + "b")
            review_change(queue2, job2.id, "diff", lambda d: ("approve", "ok"))
            self.assertTrue(test_before_publish(
                queue2, job2.id, lambda: (0, "suite ok"), opened.append))
            self.assertEqual(opened, [job2.id])
            self.assertEqual(queue2.get(job2.id).state, "draft_pr")

    def test_publish_refuses_when_the_suite_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue, job = make_queue(tmp)
            opened = []
            self.assertFalse(test_before_publish(
                queue, job.id, lambda: (1, "2 failed"), opened.append))
            self.assertEqual(opened, [])
            self.assertEqual(queue.get(job.id).state, "blocked")


if __name__ == "__main__":
    unittest.main()
