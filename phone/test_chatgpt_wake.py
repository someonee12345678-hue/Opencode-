"""Tests for chatgpt_wake.py (Termux ChatGPT wake watcher).

The GitHub API is mocked with a fake client; no network, no token.
Run from this folder:  python3 -m unittest test_chatgpt_wake -v
"""

import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

if __package__:
    from . import chatgpt_wake as cw
else:
    import chatgpt_wake as cw

NOW = datetime(2026, 12, 24, 12, 0, 0, tzinfo=timezone.utc)


def good_job(**overrides):
    job = {
        "job_id": "job-001",
        "brief": "Review the panel diff and reply.",
        "step": "review",
        "files": ["panel/app.py"],
        "reply_format": "RESULT: <one line>\n<!-- chatgpt-result -->",
        "lane": "chatgpt",
    }
    job.update(overrides)
    return job


def job_bytes(**overrides):
    return json.dumps(good_job(**overrides)).encode("utf-8")


class FakeClient:
    """Stands in for GitHubClient; records calls, touches no network."""

    def __init__(self, commit_times=(), pr_number=900):
        self.commit_times = list(commit_times)
        self.pr_number = pr_number
        self.branch_ensured = False
        self.pr_ensured = False
        self.committed = []  # (job_bytes, job_id)

    def ensure_branch(self):
        self.branch_ensured = True

    def wake_commit_times(self):
        return list(self.commit_times)

    def commit_job(self, raw, job_id):
        self.committed.append((raw, job_id))
        return "deadbeefcafe"

    def ensure_wake_pr(self):
        self.pr_ensured = True
        return self.pr_number


class ValidationTests(unittest.TestCase):
    def test_good_job_passes(self):
        job = cw.validate_job(job_bytes())
        self.assertEqual(job["job_id"], "job-001")

    def test_missing_required_field_refused(self):
        raw = json.dumps({"job_id": "x", "brief": "b"}).encode()
        with self.assertRaises(cw.WakeError):
            cw.validate_job(raw)

    def test_bad_json_refused(self):
        with self.assertRaises(cw.WakeError):
            cw.validate_job(b"{not json")

    def test_non_object_refused(self):
        with self.assertRaises(cw.WakeError):
            cw.validate_job(b"[1, 2, 3]")

    def test_oversize_refused(self):
        raw = job_bytes(brief="x" * (cw.MAX_JOB_BYTES + 1))
        with self.assertRaises(cw.WakeError):
            cw.validate_job(raw)

    def test_secret_key_refused(self):
        with self.assertRaises(cw.WakeError):
            cw.validate_job(job_bytes(github_token="nope"))


class LegalRefusalTests(unittest.TestCase):
    def test_legal_with_chatgpt_lane_allowed(self):
        job = cw.validate_job(job_bytes(legal=True, lane="chatgpt"))
        self.assertTrue(job["legal"])

    def test_legal_with_deepseek_lane_refused(self):
        with self.assertRaises(cw.WakeError):
            cw.validate_job(job_bytes(legal=True, lane="deepseek"))

    def test_legal_with_unknown_lane_refused(self):
        with self.assertRaises(cw.WakeError):
            cw.validate_job(job_bytes(legal=True, lane="random-web-model"))

    def test_legal_without_lane_refused(self):
        raw = job_bytes(legal=True)
        job = json.loads(raw)
        del job["lane"]
        with self.assertRaises(cw.WakeError):
            cw.validate_job(json.dumps(job).encode())

    def test_nonlegal_deepseek_lane_refused(self):
        # This tool never sends anything to DeepSeek, legal or not.
        with self.assertRaises(cw.WakeError):
            cw.validate_job(job_bytes(lane="deepseek-api"))

    def test_legal_category_marker_refused_without_lane(self):
        job = good_job(category="legal")
        del job["lane"]
        with self.assertRaises(cw.WakeError):
            cw.validate_job(json.dumps(job).encode())


class PacingTests(unittest.TestCase):
    def test_under_limits_passes(self):
        cw.check_pacing([NOW - timedelta(minutes=5)], NOW)

    def test_hour_limit_blocks(self):
        times = [NOW - timedelta(minutes=1)] * cw.MAX_WAKES_PER_HOUR
        with self.assertRaises(cw.WakeError):
            cw.check_pacing(times, NOW)

    def test_day_limit_blocks(self):
        times = [NOW - timedelta(hours=2)] * cw.MAX_WAKES_PER_DAY
        with self.assertRaises(cw.WakeError):
            cw.check_pacing(times, NOW)

    def test_old_commits_do_not_count(self):
        times = [NOW - timedelta(days=2)] * cw.MAX_WAKES_PER_DAY
        cw.check_pacing(times, NOW)


class ProcessFileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.wake_dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def drop(self, name="job.json", **overrides):
        path = self.wake_dir / name
        path.write_bytes(job_bytes(**overrides))
        return path

    def test_success_moves_to_done_and_commits(self):
        path = self.drop()
        client = FakeClient()
        sha = cw.process_job_file(path, self.wake_dir, client, now=NOW)
        self.assertEqual(sha, "deadbeefcafe")
        self.assertFalse(path.exists())
        self.assertTrue((self.wake_dir / "done" / "job.json").exists())
        self.assertEqual(len(client.committed), 1)
        self.assertTrue(client.branch_ensured)
        self.assertTrue(client.pr_ensured)

    def test_invalid_job_moves_to_failed_with_err(self):
        path = self.drop()
        path.write_bytes(b"{broken")
        client = FakeClient()
        with self.assertRaises(cw.WakeError):
            cw.process_job_file(path, self.wake_dir, client, now=NOW)
        failed = self.wake_dir / "failed" / "job.json"
        self.assertTrue(failed.exists())
        err = self.wake_dir / "failed" / "job.json.err"
        self.assertTrue(err.exists())
        self.assertIn("not valid JSON", err.read_text())
        self.assertEqual(client.committed, [])

    def test_legal_deepseek_moves_to_failed(self):
        path = self.drop(legal=True, lane="deepseek")
        client = FakeClient()
        with self.assertRaises(cw.WakeError):
            cw.process_job_file(path, self.wake_dir, client, now=NOW)
        self.assertTrue((self.wake_dir / "failed" / "job.json").exists())
        self.assertEqual(client.committed, [])

    def test_pacing_blocks_and_moves_to_failed(self):
        path = self.drop()
        times = [NOW - timedelta(minutes=1)] * cw.MAX_WAKES_PER_HOUR
        client = FakeClient(commit_times=times)
        with self.assertRaises(cw.WakeError):
            cw.process_job_file(path, self.wake_dir, client, now=NOW)
        self.assertTrue((self.wake_dir / "failed" / "job.json").exists())
        self.assertEqual(client.committed, [])


class SendNewestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.wake_dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_sends_newest_waiting_job(self):
        older = self.wake_dir / "a.json"
        older.write_bytes(job_bytes(job_id="old"))
        newer = self.wake_dir / "b.json"
        newer.write_bytes(job_bytes(job_id="new"))
        # Make the mtime ordering explicit.
        import os
        os.utime(older, (1000, 1000))
        os.utime(newer, (2000, 2000))
        client = FakeClient()
        cw.send_newest(self.wake_dir, client)
        self.assertEqual(client.committed[0][1], "new")

    def test_rewakes_last_done_job_when_folder_empty(self):
        done_dir = self.wake_dir / "done"
        done_dir.mkdir()
        (done_dir / "job.json").write_bytes(job_bytes(job_id="again"))
        client = FakeClient()
        sha = cw.send_newest(self.wake_dir, client)
        self.assertEqual(sha, "deadbeefcafe")
        self.assertEqual(client.committed[0][1], "again")
        # The done copy stays in place.
        self.assertTrue((done_dir / "job.json").exists())

    def test_nothing_to_send_returns_none(self):
        client = FakeClient()
        self.assertIsNone(cw.send_newest(self.wake_dir, client))


class GitHubClientTests(unittest.TestCase):
    """The client's branch/PR/commit logic, with request() stubbed."""

    def make_client(self, responses):
        client = cw.GitHubClient("test-token")
        calls = []

        def fake_request(method, path, payload=None):
            calls.append((method, path, payload))
            return responses.pop(0)

        client.request = fake_request
        return client, calls

    def test_ensure_branch_creates_from_main(self):
        client, calls = self.make_client([
            (404, {}),                                   # branch missing
            (200, {"object": {"sha": "abc123"}}),        # main ref
            (201, {}),                                   # create ref
        ])
        client.ensure_branch()
        self.assertEqual(calls[-1][2]["sha"], "abc123")
        self.assertEqual(calls[-1][2]["ref"], "refs/heads/chatgpt/wake")

    def test_ensure_branch_noop_when_present(self):
        client, calls = self.make_client([(200, {})])
        client.ensure_branch()
        self.assertEqual(len(calls), 1)

    def test_ensure_wake_pr_opens_draft_when_missing(self):
        client, calls = self.make_client([
            (200, []),
            (201, {"number": 901}),
        ])
        number = client.ensure_wake_pr()
        self.assertEqual(number, 901)
        payload = calls[-1][2]
        self.assertEqual(payload["title"], "ChatGPT wake: do not merge")
        self.assertTrue(payload["draft"])

    def test_ensure_wake_pr_reuses_existing(self):
        client, calls = self.make_client([
            (200, [{"number": 55, "title": "ChatGPT wake: do not merge"}]),
        ])
        self.assertEqual(client.ensure_wake_pr(), 55)
        self.assertEqual(len(calls), 1)

    def test_commit_job_updates_with_existing_sha(self):
        client, calls = self.make_client([
            (200, {"sha": "filesha"}),
            (200, {"commit": {"sha": "newcommit"}}),
        ])
        sha = client.commit_job(b"{}", "job-9")
        self.assertEqual(sha, "newcommit")
        self.assertEqual(calls[-1][2]["sha"], "filesha")
        self.assertEqual(calls[-1][2]["branch"], "chatgpt/wake")


class CompanionScriptTests(unittest.TestCase):
    """The Termux:Widget button, Termux:Boot hook and installer."""

    HERE = Path(__file__).parent

    def read(self, name):
        return (self.HERE / name).read_text(encoding="utf-8")

    def test_widget_script_sends_newest(self):
        text = self.read("wake_now.sh")
        self.assertIn("chatgpt_wake.py", text)
        self.assertIn("--once", text)

    def test_boot_script_starts_watcher_once(self):
        text = self.read("chatgpt_wake_boot.sh")
        self.assertIn("chatgpt_wake.py", text)
        self.assertIn("pgrep", text)

    def test_installer_places_widget_and_boot(self):
        text = self.read("chatgpt_wake_install.sh")
        self.assertIn(".shortcuts", text)
        self.assertIn("Wake ChatGPT", text)
        self.assertIn(".termux/boot", text)
        self.assertIn("inotify-tools", text)
        self.assertIn("done", text)
        self.assertIn("failed", text)


if __name__ == "__main__":
    unittest.main()
