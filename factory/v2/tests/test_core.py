import json
import tempfile
import unittest
from pathlib import Path

import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[3]))
from factory.v2.core import FactoryError, Job, Queue


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.queue = Queue(self.root)
        self.job = Job("Add a greeting", source="chat")
        self.queue.add(self.job)

    def test_job_starts_queued_and_cannot_run(self):
        self.assertEqual(self.queue.get(self.job.id).state, "queued")
        with self.assertRaises(FactoryError):
            self.queue.move(self.job.id, "running")

    def test_approval_covers_whole_job(self):
        self.queue.approve(self.job.id, "Micah")
        self.queue.claim(self.job.id, "hermes")
        self.queue.move(self.job.id, "done")
        self.assertEqual(self.queue.get(self.job.id).approved_by, "Micah")
        self.assertEqual(self.queue.get(self.job.id).state, "done")

    def test_one_job_per_bot(self):
        self.queue.approve(self.job.id, "Micah")
        self.queue.claim(self.job.id, "hermes")
        other = Job("Second job")
        self.queue.add(other)
        self.queue.approve(other.id, "Micah")
        with self.assertRaises(FactoryError):
            self.queue.claim(other.id, "hermes")
        self.queue.release(self.job.id)
        self.queue.claim(other.id, "hermes")

    def test_claim_needs_approval(self):
        self.queue.add(third := Job("Third"))
        with self.assertRaises(FactoryError):
            self.queue.claim(third.id, "other-bot")

    def test_publish_needs_a_check_that_ran(self):
        self.assertFalse(self.queue.can_publish(self.job.id))
        self.queue.add_proof(self.job.id, "pytest", ran=False, exit_code=None, output="")
        self.assertFalse(self.queue.can_publish(self.job.id))
        self.queue.add_proof(self.job.id, "pytest", ran=True, exit_code=1, output="1 failed")
        self.assertFalse(self.queue.can_publish(self.job.id))
        self.queue.add_proof(self.job.id, "pytest", ran=True, exit_code=0, output="3 passed")
        self.assertFalse(self.queue.can_publish(self.job.id))
        self.queue.approve(self.job.id, "Micah")
        self.assertTrue(self.queue.can_publish(self.job.id))

    def test_blocked_job_is_not_done(self):
        self.queue.approve(self.job.id, "Micah")
        entry = self.queue.block(self.job.id, "no sandbox", "start the sandbox")
        self.assertEqual(entry["reason"], "no sandbox")
        with self.assertRaises(FactoryError):
            self.queue.move(self.job.id, "done")
        self.assertEqual(self.queue.get(self.job.id).state, "blocked")

    def test_empty_goal_is_refused(self):
        with self.assertRaises(FactoryError):
            Job("   ")

    def test_ledger_and_round_trip(self):
        self.queue.approve(self.job.id, "Micah")
        again = self.queue.get(self.job.id)
        self.assertEqual(again.goal, "Add a greeting")
        lines = self.queue.ledger_path.read_text().splitlines()
        self.assertEqual(json.loads(lines[-1])["event"], "confirmed")
        with self.assertRaises(FactoryError):
            self.queue.add(Job("More", job_id=self.job.id))


if __name__ == "__main__":
    unittest.main()
