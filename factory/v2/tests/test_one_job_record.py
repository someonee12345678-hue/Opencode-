"""One job record: the v2 queue writes through to the panel JobStore.

The SQLite store is the only record of job state. These tests use a
made-up store in a temp folder; no credentials, no network.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from factory.v2.core import FactoryError, Job, Queue  # noqa: E402
from panel.jobs import JobStore  # noqa: E402


class StoreWiringTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.store = JobStore(root / "jobs.sqlite3")
        self.addCleanup(self.store.close)
        self.queue = Queue(root / "queue", store=self.store)

    def test_add_mirrors_and_publish_completes_in_the_store(self):
        job = Job("build a made-up widget", job_id="w1")
        self.queue.add(job)
        self.assertIsNotNone(self.store.get("w1"))
        self.queue.approve("w1", "owner")
        self.queue.claim("w1", "bot")
        self.assertEqual(self.store.scheduler_owner("w1"), "factory-v2")
        self.queue.add_proof("w1", "tests", True, 0, "ok")
        from factory.v2.core import Review, publish
        Review(self.queue, "critic").record("w1", "approve", "fine")
        self.assertTrue(publish(self.queue, "w1"))
        record = self.store.get("w1")
        self.assertEqual(record["status"], "done")
        self.assertIsNone(self.store.scheduler_owner("w1"))

    def test_second_scheduler_cannot_claim_the_same_job(self):
        job = Job("build a made-up widget", job_id="w2")
        self.queue.add(job)
        self.queue.approve("w2", "owner")
        self.assertTrue(self.store.scheduler_claim("w2", "software-factory"))
        with self.assertRaises(FactoryError):
            self.queue.claim("w2", "bot")


if __name__ == "__main__":
    unittest.main()
