import tempfile
import unittest
from pathlib import Path

from software_factory.core import Gate, Job, Queue, Review, publish


class GateTests(unittest.TestCase):
    def setUp(self):
        self.queue = Queue(Path(tempfile.mkdtemp()))
        self.queue.add(Job("Fix it"))
        self.review = Review(self.queue, "chatgpt")

    def test_no_pull_request_without_tests_and_review(self):
        job_id = self.queue.waiting()[0]
        self.queue.approve(job_id, "Micah")
        self.assertFalse(publish(self.queue, job_id))
        self.assertEqual(self.queue.get(job_id).state, "blocked")

    def test_pull_request_after_pass_and_review(self):
        job_id = self.queue.waiting()[0]
        self.queue.approve(job_id, "Micah")
        self.queue.claim(job_id, "hermes")
        self.queue.add_proof(job_id, "pytest", ran=True, exit_code=0, output="ok")
        self.review.record(job_id, "approve", "looks good")
        self.assertTrue(publish(self.queue, job_id))
        self.assertEqual(self.queue.get(job_id).state, "draft_pr")

    def test_reviewer_can_ask_for_changes(self):
        job_id = self.queue.waiting()[0]
        self.queue.approve(job_id, "Micah")
        self.queue.claim(job_id, "hermes")
        self.queue.add_proof(job_id, "pytest", ran=True, exit_code=0, output="ok")
        self.review.record(job_id, "changes-requested", "add a test")
        self.assertFalse(publish(self.queue, job_id))
        self.assertIn("reviewer asked for changes", self.queue.get(job_id).blockers[-1]["reason"])
