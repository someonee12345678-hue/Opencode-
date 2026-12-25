"""One job record: the software_factory prototype queue is not a record.

With a panel JobStore wired in it writes through to the one record and
takes the shared claim lock; another scheduler holding the lock blocks
its claim. Zero credentials, zero network.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from panel.jobs import JobStore  # noqa: E402
from software_factory.core import CLAUDE_LANE, Job, JobQueue, LaneError  # noqa: E402


class StoreWiringTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = JobStore(Path(self.tmp.name) / "jobs.sqlite3")
        self.addCleanup(self.store.close)
        self.queue = JobQueue(store=self.store)

    def test_enqueue_mirrors_and_claim_takes_the_shared_lock(self):
        self.queue.enqueue(Job(id="s1", goal="Build a made-up widget",
                               lane=CLAUDE_LANE))
        self.assertIsNotNone(self.store.get("s1"))
        self.queue.claim(CLAUDE_LANE)
        self.assertEqual(self.store.scheduler_owner("s1"), "software-factory")
        self.queue.release("s1")
        self.assertIsNone(self.store.scheduler_owner("s1"))

    def test_claim_blocked_when_another_scheduler_holds_the_job(self):
        self.queue.enqueue(Job(id="s2", goal="Build a made-up widget",
                               lane=CLAUDE_LANE))
        self.assertTrue(self.store.scheduler_claim("s2", "factory-v2"))
        with self.assertRaises(LaneError):
            self.queue.claim(CLAUDE_LANE)


if __name__ == "__main__":
    unittest.main()
