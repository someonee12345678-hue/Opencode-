"""Tests for step 2 remaining intake: webhook (8085), GitHub issues, scheduled.

Every source hands the same job shape to the same one queue.
Zero credentials, zero network, no real port bound, no timer loop.
Stdlib only.
"""
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from software_factory.core import CLAUDE_LANE as CLAUDE, JobQueue  # noqa: E402
from software_factory.intake_sources import (  # noqa: E402
    GitHubIssueIntake, Schedule, Scheduler, handle_webhook_body,
    parse_webhook_body,
)


class TestWebhook(unittest.TestCase):
    def test_valid_post_enqueues_same_queue(self):
        q = JobQueue()
        status, resp = handle_webhook_body(
            q, json.dumps({"goal": "Nightly made-up check",
                           "lane": CLAUDE}).encode())
        self.assertEqual(status, 202)
        self.assertEqual(len(q), 1)
        job = q.jobs[0]
        self.assertEqual(job.goal, "Nightly made-up check")
        self.assertEqual(job.source, "webhook")
        self.assertEqual(resp["id"], job.id)

    def test_malformed_json_rejected_and_not_queued(self):
        q = JobQueue()
        status, resp = handle_webhook_body(q, b"{not json")
        self.assertEqual(status, 400)
        self.assertIn("error", resp)
        self.assertEqual(len(q), 0)

    def test_unknown_field_rejected_and_not_queued(self):
        q = JobQueue()
        status, resp = handle_webhook_body(
            q, json.dumps({"goal": "x", "surprise": 1}).encode())
        self.assertEqual(status, 400)
        self.assertIn("surprise", resp["error"])
        self.assertEqual(len(q), 0)

    def test_missing_goal_rejected_and_not_queued(self):
        q = JobQueue()
        status, _ = handle_webhook_body(q, json.dumps({"lane": CLAUDE}).encode())
        self.assertEqual(status, 400)
        self.assertEqual(len(q), 0)

    def test_legal_job_for_deepseek_rejected_over_webhook(self):
        q = JobQueue()
        status, _ = handle_webhook_body(
            q, json.dumps({"goal": "Review a contract", "lane": "deepseek",
                           "legal": True}).encode())
        self.assertEqual(status, 400)
        self.assertEqual(len(q), 0)

    def test_parse_is_pure_and_port_is_8085(self):
        from software_factory import intake_sources
        self.assertEqual(intake_sources.WEBHOOK_PORT, 8085)
        data = parse_webhook_body(b'{"goal": "g"}')
        self.assertEqual(data["goal"], "g")


def issue(number, title, labels, body=""):
    return {"number": number, "title": title, "body": body,
            "labels": [{"name": n} for n in labels],
            "html_url": f"https://example.invalid/issues/{number}"}


class TestGitHubIssueIntake(unittest.TestCase):
    def test_only_hermes_job_label_is_enqueued(self):
        q = JobQueue()
        intake = GitHubIssueIntake(q, fetch=lambda: [
            issue(10, "Do the thing", ["hermes-job"]),
            issue(11, "Not a factory job", ["bug"]),
            issue(12, "Also a job", ["hermes-job", "triage"]),
        ])
        jobs = intake.poll()
        self.assertEqual([j.goal for j in jobs],
                         ["Do the thing", "Also a job"])
        self.assertEqual(len(q), 2)
        self.assertTrue(all(j.source == "github-issue" for j in jobs))

    def test_rescan_never_double_queues(self):
        q = JobQueue()
        intake = GitHubIssueIntake(
            q, fetch=lambda: [issue(10, "Do the thing", ["hermes-job"])])
        self.assertEqual(len(intake.poll()), 1)
        self.assertEqual(intake.poll(), [])
        self.assertEqual(len(q), 1)

    def test_issue_body_becomes_goal_detail_and_number_kept(self):
        q = JobQueue()
        intake = GitHubIssueIntake(q, fetch=lambda: [
            issue(42, "Title goal", ["hermes-job"], body="Extra detail")])
        (job,) = intake.poll()
        self.assertIn("Title goal", job.goal)
        self.assertEqual(job.meta["issue_number"], 42)

    def test_no_fetch_injected_means_no_network_attempt(self):
        intake = GitHubIssueIntake(JobQueue())
        with self.assertRaises(RuntimeError):
            intake.poll()


class TestScheduledJobs(unittest.TestCase):
    def setUp(self):
        self.t0 = datetime(2026, 12, 25, 2, 0, tzinfo=timezone.utc)

    def test_interval_schedule_enqueues_once_per_due_slot(self):
        q = JobQueue()
        sched = Scheduler(q, [Schedule(
            name="nightly", every_seconds=3600,
            job_template={"goal": "Nightly made-up audit", "lane": CLAUDE})])
        first = sched.check(self.t0)
        self.assertEqual(len(first), 1)
        self.assertEqual(first[0].source, "scheduled")
        # Repeated checks inside the same slot enqueue nothing new.
        self.assertEqual(sched.check(self.t0), [])
        later = datetime(2026, 12, 25, 3, 0, tzinfo=timezone.utc)
        self.assertEqual(len(sched.check(later)), 1)
        self.assertEqual(len(q), 2)

    def test_daily_schedule_fires_at_its_time_not_before(self):
        q = JobQueue()
        sched = Scheduler(q, [Schedule(
            name="night-run", daily_at="02:30",
            job_template={"goal": "Night run", "lane": "codex"})])
        before = datetime(2026, 12, 25, 2, 29, tzinfo=timezone.utc)
        self.assertEqual(sched.check(before), [])
        at = datetime(2026, 12, 25, 2, 30, tzinfo=timezone.utc)
        self.assertEqual(len(sched.check(at)), 1)
        self.assertEqual(sched.check(at), [])
        nxt = datetime(2026, 12, 26, 2, 30, tzinfo=timezone.utc)
        self.assertEqual(len(sched.check(nxt)), 1)

    def test_scheduled_job_shape_matches_other_sources(self):
        q = JobQueue()
        sched = Scheduler(q, [Schedule(
            name="s", every_seconds=60,
            job_template={"goal": "Same shape", "lane": CLAUDE})])
        (job,) = sched.check(self.t0)
        for field in ("id", "goal", "approved_by", "state", "steps",
                      "sandbox", "proofs", "tokens", "cost", "blockers"):
            self.assertTrue(hasattr(job, field), field)
        self.assertEqual(job.state, "queued")


if __name__ == "__main__":
    unittest.main()
