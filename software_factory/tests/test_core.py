"""Tests for software_factory.core — job record, one queue, ledger.

Zero credentials, zero network, stdlib only.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from software_factory.core import (  # noqa: E402
    CLAUDE_LANE as CLAUDE, Job, JobQueue, LaneError, Ledger, LANES,
)


def make_job(**kw):
    base = dict(id="job-1", goal="Build a made-up widget", lane=CLAUDE)
    base.update(kw)
    return Job(**base)


class TestJobRecord(unittest.TestCase):
    def test_job_has_all_design_fields(self):
        job = make_job()
        for field in ("id", "goal", "approved_by", "state", "steps",
                      "sandbox", "proofs", "tokens", "cost", "blockers"):
            self.assertTrue(hasattr(job, field), field)
        self.assertEqual(job.state, "queued")
        self.assertEqual(job.tokens, 0)
        self.assertEqual(job.cost, 0.0)

    def test_state_flow_follows_design_order(self):
        job = make_job()
        for nxt in ("confirmed", "planned", "test_first", "running",
                    "reviewed", "draft_pr", "done"):
            job.advance(nxt)
            self.assertEqual(job.state, nxt)

    def test_state_cannot_skip_or_go_backwards(self):
        job = make_job()
        with self.assertRaises(ValueError):
            job.advance("running")

    def test_any_state_can_block_or_fail_with_reason(self):
        job = make_job()
        job.advance("blocked", reason="sandbox unavailable")
        self.assertEqual(job.state, "blocked")
        self.assertIn("sandbox unavailable", job.blockers)
        job2 = make_job(id="job-2")
        job2.advance("failed", reason="test command errored")
        self.assertEqual(job2.state, "failed")
        self.assertIn("test command errored", job2.blockers)


class TestQueue(unittest.TestCase):
    def test_one_job_per_bot_at_a_time(self):
        q = JobQueue()
        q.enqueue(make_job(id="a"))
        q.enqueue(make_job(id="b"))
        first = q.claim(CLAUDE)
        self.assertEqual(first.id, "a")
        with self.assertRaises(LaneError):
            q.claim(CLAUDE)
        # The bot finishes with job a (here: blocked) and releases it;
        # only then may it claim the next job.
        first.advance("blocked", reason="made-up blocker")
        q.release("a")
        second = q.claim(CLAUDE)
        self.assertEqual(second.id, "b")

    def test_off_lanes_are_refused(self):
        q = JobQueue()
        for lane in ("copilot", "folder-agent", "gemini", "opencode"):
            with self.assertRaises(LaneError, msg=lane):
                q.enqueue(make_job(id=f"x-{lane}", lane=lane))
        self.assertFalse(LANES["copilot"]["enabled"])
        self.assertFalse(LANES["folder-agent"]["enabled"])
        self.assertTrue(LANES[CLAUDE]["enabled"])

    def test_legal_job_refused_for_deepseek_lane(self):
        q = JobQueue()
        with self.assertRaises(LaneError):
            q.enqueue(make_job(id="legal-1", lane="deepseek", legal=True))
        # The same legal job is fine on a non-DeepSeek lane.
        q.enqueue(make_job(id="legal-2", lane=CLAUDE, legal=True))
        self.assertEqual(len(q), 1)

    def test_unknown_lane_refused(self):
        q = JobQueue()
        with self.assertRaises(LaneError):
            q.enqueue(make_job(lane="no-such-bot"))


class TestLedgerHonestProof(unittest.TestCase):
    def test_job_not_tested_without_real_proof(self):
        job = make_job()
        ledger = Ledger()
        self.assertFalse(ledger.is_tested(job))

    def test_job_tested_only_with_exit_zero_and_stored_output(self):
        job = make_job()
        ledger = Ledger()
        ledger.record_test_run(job, "python -m unittest", 1, "FAILED")
        self.assertFalse(ledger.is_tested(job))
        ledger.record_test_run(job, "python -m unittest", 0, "OK (12 tests)")
        self.assertTrue(ledger.is_tested(job))
        proof = job.proofs[-1]
        self.assertEqual(proof["exit_code"], 0)
        self.assertEqual(proof["output"], "OK (12 tests)")

    def test_ledger_records_finished_job_tokens_and_cost(self):
        job = make_job(tokens=1234, cost=0.02)
        ledger = Ledger()
        ledger.record_finished(job)
        entry = ledger.entries[0]
        self.assertEqual(entry["id"], "job-1")
        self.assertEqual(entry["tokens"], 1234)
        self.assertEqual(entry["cost"], 0.02)


if __name__ == "__main__":
    unittest.main()
