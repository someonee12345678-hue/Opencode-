import tempfile
import unittest
from pathlib import Path

import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[3]))
from factory.v2.core import FactoryError, Job, Queue


class SharedRecordTests(unittest.TestCase):
    def setUp(self):
        self.queue = Queue(Path(tempfile.mkdtemp()))
        self.queue.add(Job("Fix it"))

    def test_heartbeat_missing_means_stalled(self):
        job_id = self.queue.waiting()[0]
        self.queue.approve(job_id, "Micah")
        self.queue.heartbeat(job_id, "hermes")
        self.assertFalse(self.queue.stalled(job_id, now=self.queue.get(job_id).heartbeat_at + 10))
        self.assertTrue(self.queue.stalled(job_id, now=self.queue.get(job_id).heartbeat_at + 400))

    def test_standard_error_codes_only(self):
        job_id = self.queue.waiting()[0]
        self.queue.approve(job_id, "Micah")
        self.queue.fail(job_id, "tests_failed", "AssertionError: expected 2, got 1")
        job = self.queue.get(job_id)
        self.assertEqual(job.blockers[-1]["code"], "tests_failed")
        with self.assertRaises(FactoryError):
            self.queue.fail(job_id, "made_up_code", "x")

    def test_handoff_note_saved(self):
        job_id = self.queue.waiting()[0]
        self.queue.approve(job_id, "Micah")
        self.queue.heartbeat(job_id, "hermes")
        self.queue.handoff(job_id, "ran pytest twice", "raise the timeout to 300 s")
        self.assertEqual(self.queue.get(job_id).handoffs[0]["next"], "raise the timeout to 300 s")


if __name__ == "__main__":
    unittest.main()
