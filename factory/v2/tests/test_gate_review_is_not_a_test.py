import tempfile
import unittest
from pathlib import Path

from factory.v2.core import Job, Queue, Review, publish


class ReviewIsNotATestTests(unittest.TestCase):
    """Checks F1 and F2 from the acceptance review of 25 Dec 2026."""

    def job(self, outcome=None):
        queue = Queue(Path(tempfile.mkdtemp()))
        job = Job("Fictional parser")
        queue.add(job)
        queue.approve(job.id, "example owner")
        queue.claim(job.id, "example author")
        if outcome is not None:
            queue.add_proof(job.id, "suite", True, outcome, "simulated test result")
        Review(queue, "second reviewer").record(job.id, "approve")
        return queue, job.id

    def test_review_alone_cannot_advance_to_draft(self):
        queue, job_id = self.job()
        self.assertFalse(publish(queue, job_id))
        self.assertNotEqual(queue.get(job_id).state, "draft_pr")

    def test_review_cannot_override_a_failed_suite(self):
        queue, job_id = self.job(1)
        self.assertFalse(publish(queue, job_id))
        self.assertEqual(queue.get(job_id).state, "blocked")

    def test_a_later_failure_beats_an_earlier_pass(self):
        queue, job_id = self.job(0)
        queue.add_proof(job_id, "suite", True, 1, "simulated test result")
        Review(queue, "second reviewer").record(job_id, "approve")
        self.assertFalse(publish(queue, job_id))

    def test_green_tests_and_review_permit_draft_state(self):
        queue, job_id = self.job(0)
        self.assertTrue(publish(queue, job_id))
        self.assertEqual(queue.get(job_id).state, "draft_pr")


if __name__ == "__main__":
    unittest.main()
