import tempfile
import unittest
import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[3]))
from pathlib import Path

from factory.v2.core import Job, Queue
from factory.v2.troubleshooter import FailureMemory, troubleshoot


def make_queue(tmp):
    queue = Queue(Path(tmp))
    job = Job("fix the widget")
    queue.add(job)
    queue.approve(job.id, "Micah")
    return queue, job


class TroubleshooterTests(unittest.TestCase):
    def test_known_fix_applies_with_no_model_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue, job = make_queue(tmp)
            FailureMemory(queue.root).save("tests_failed", "bad import", "fix-import", True)
            calls = []
            result = troubleshoot(
                queue, job.id, "tests_failed", "ImportError: x", "log",
                clients={"zai-flash": lambda p: calls.append(p) or ("d", "f")},
                apply_fix=lambda fix: None, rerun=lambda: (0, "ok"))
            self.assertTrue(result["passed"])
            self.assertEqual(result["source"], "memory")
            self.assertEqual(calls, [])

    def test_new_failure_uses_flash_first_and_saves_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue, job = make_queue(tmp)
            seen = []

            def flash(prompt):
                seen.append(prompt)
                return ("off by one", "fix-range")

            result = troubleshoot(
                queue, job.id, "tests_failed", "assert 1 == 2", "log",
                clients={"zai-flash": flash, "groq": lambda p: ("g", "g")},
                apply_fix=lambda fix: None, rerun=lambda: (0, "ok"))
            self.assertTrue(result["passed"])
            self.assertEqual(result["model"], "zai-flash")
            self.assertTrue(FailureMemory(queue.root).lookup("tests_failed"))

    def test_groq_backup_gets_a_small_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue, job = make_queue(tmp)
            lengths = []

            def groq(prompt):
                lengths.append(len(prompt))
                return ("diagnosis", "fix")

            result = troubleshoot(
                queue, job.id, "tests_failed", "x" * 5000, "y" * 5000,
                clients={"groq": groq},
                apply_fix=lambda fix: None, rerun=lambda: (0, "ok"))
            self.assertTrue(result["passed"])
            self.assertEqual(result["model"], "groq")
            self.assertLessEqual(lengths[0], 800)

    def test_fix_loop_stops_at_three_tries_then_escalates_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue, job = make_queue(tmp)
            tries, escalations = [], []

            def rerun():
                tries.append(1)
                return (1, "still bad")

            def escalate(prompt):
                escalations.append(1)
                return ("deep cause", "deep fix")

            result = troubleshoot(
                queue, job.id, "tests_failed", "boom", "log",
                clients={"zai-flash": lambda p: ("d", "f")},
                apply_fix=lambda fix: None, rerun=rerun,
                escalate_client=escalate)
            self.assertFalse(result["passed"])
            self.assertEqual(len(tries), 4)  # 3 cheap tries + 1 escalated try
            self.assertEqual(len(escalations), 1)
            job_after = queue.get(job.id)
            self.assertEqual(job_after.state, "blocked")
            self.assertIn("troubleshooter could not fix", job_after.blockers[-1]["reason"])

    def test_escalated_fix_can_still_save_the_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue, job = make_queue(tmp)
            outcomes = iter([(1, "bad"), (1, "bad"), (1, "bad"), (0, "ok")])
            result = troubleshoot(
                queue, job.id, "tests_failed", "boom", "log",
                clients={"zai-flash": lambda p: ("d", "f")},
                apply_fix=lambda fix: None, rerun=lambda: next(outcomes),
                escalate_client=lambda p: ("deep", "deep-fix"))
            self.assertTrue(result["passed"])
            self.assertEqual(result["source"], "escalated")

    def test_legal_job_is_refused_for_every_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue, job = make_queue(tmp)
            job.legal = True
            queue._save(job, "marked-legal")
            calls = []
            result = troubleshoot(
                queue, job.id, "tests_failed", "boom", "log",
                clients={"zai-flash": lambda p: calls.append(p) or ("d", "f")},
                apply_fix=lambda fix: None, rerun=lambda: (0, "ok"),
                escalate_client=lambda p: calls.append(p) or ("d", "f"))
            self.assertFalse(result["passed"])
            self.assertEqual(result["source"], "refused")
            self.assertEqual(calls, [])

    def test_qwen4_only_when_offline_and_nvidia_only_when_testing(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue, job = make_queue(tmp)
            result = troubleshoot(
                queue, job.id, "tests_failed", "boom", "log",
                clients={"qwen4-on-demand": lambda p: ("q", "qf"),
                         "nvidia-free": lambda p: ("n", "nf")},
                apply_fix=lambda fix: None, rerun=lambda: (0, "ok"))
            self.assertFalse(result["passed"])  # neither lane available
            result = troubleshoot(
                queue, job.id, "tests_failed", "boom", "log",
                clients={"qwen4-on-demand": lambda p: ("q", "qf")},
                apply_fix=lambda fix: None, rerun=lambda: (0, "ok"), offline=True)
            self.assertTrue(result["passed"])
            self.assertEqual(result["model"], "qwen4-on-demand")


if __name__ == "__main__":
    unittest.main()
