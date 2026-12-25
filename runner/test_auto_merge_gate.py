#!/usr/bin/env python3
"""Tests for the auto-merge gate, with a mocked GitHub API."""

import base64
import os
import re
import sys
import unittest
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import auto_merge_gate as gate


def make_pull(number=1, **overrides):
    pull = {
        "number": number,
        "title": "Add a thing",
        "draft": False,
        "labels": [],
        "state": "open",
        "body": "A normal change.",
        "mergeable": True,
        "mergeable_state": "clean",
        "head": {
            "sha": "abc1234",
            "ref": "muse/job-1",
            "repo": {"full_name": "owner/repo"},
        },
    }
    pull.update(overrides)
    return pull


class FakeGate(gate.Gate):
    """A Gate whose GitHub API is a small in-memory fake."""

    def __init__(
        self,
        pulls,
        issues=None,
        stop_file=False,
        files=None,
        check_runs=None,
        statuses=None,
        comments=None,
        commit_date="2026-01-01T00:00:00Z",
        merge_token=None,
        dry_run=False,
        owner="owner",
        repo="owner/repo",
        approved="muse/\nchatgpt/\nclaude/\n",
        behind_by=0,
        required_runs=None,
    ):
        super().__init__(
            repo=repo,
            token="workflow-token",
            owner=owner,
            dry_run=dry_run,
            merge_token=merge_token,
            summary_path=None,
            sleep=lambda seconds: None,
        )
        self.pulls = pulls
        self.approved = approved
        self.behind_by = behind_by
        if required_runs is None:
            required_runs = [
                {
                    "id": 1,
                    "name": gate.REQUIRED_CHECK,
                    "status": "completed",
                    "conclusion": "success",
                    "app": {"slug": "github-actions"},
                }
            ]
        self.required_runs = required_runs
        self.issues = issues or []
        self.stop_file = stop_file
        self.files = files if files is not None else []
        self.check_runs = check_runs or []
        self.statuses = statuses or []
        self.comments = comments if comments is not None else []
        self.commit_date = commit_date
        self.calls = []
        self.posted = []
        self.merges = []
        self.summary = []

    def report(self, text):
        self.summary.append(text)

    def find_pull(self, number):
        for pull in self.pulls:
            if pull["number"] == number:
                return pull
        raise AssertionError(f"no pull {number}")

    def call(self, method, path, body=None, missing_ok=False, token=None):
        self.calls.append((method, path, body, token))
        parts = urllib.parse.urlsplit(path)
        route = parts.path
        query = urllib.parse.parse_qs(parts.query)
        page = int(query.get("page", ["1"])[0])
        repo = re.escape(self.repo)

        if method == "GET" and route == f"/repos/{self.repo}/issues":
            return self.issues if page == 1 else []
        if method == "GET" and route == f"/repos/{self.repo}/contents/STOP":
            return {} if self.stop_file else None
        if method == "GET" and route == f"/repos/{self.repo}/contents/{gate.APPROVED_FILE}":
            if self.approved is None:
                return None
            return {"content": base64.b64encode(self.approved.encode()).decode()}
        if method == "GET" and route.startswith(f"/repos/{self.repo}/compare/main..."):
            return {"behind_by": self.behind_by}
        if method == "GET" and route == f"/repos/{self.repo}/pulls":
            return self.pulls if page == 1 else []

        match = re.fullmatch(rf"/repos/{repo}/pulls/(\d+)", route)
        if method == "GET" and match:
            return self.find_pull(int(match.group(1)))

        match = re.fullmatch(rf"/repos/{repo}/pulls/(\d+)/files", route)
        if method == "GET" and match:
            return [{"filename": name} for name in self.files] if page == 1 else []

        match = re.fullmatch(
            rf"/repos/{repo}/commits/([^/]+)/check-runs", route
        )
        if method == "GET" and match:
            if "check_name" in query:
                return {"check_runs": self.required_runs}
            return {
                "check_runs": self.check_runs if page == 1 else []
            }

        match = re.fullmatch(rf"/repos/{repo}/commits/([^/]+)/statuses", route)
        if method == "GET" and match:
            return self.statuses if page == 1 else []

        match = re.fullmatch(rf"/repos/{repo}/commits/([^/]+)", route)
        if method == "GET" and match:
            return {"commit": {"committer": {"date": self.commit_date}}}

        match = re.fullmatch(rf"/repos/{repo}/issues/(\d+)/comments", route)
        if method == "GET" and match:
            return self.comments if page == 1 else []
        if method == "POST" and match:
            number = int(match.group(1))
            self.posted.append((number, body["body"]))
            self.comments.append(
                {
                    "user": {"login": self.owner},
                    "body": body["body"],
                    "created_at": "2026-01-02T00:00:00Z",
                }
            )
            return {}

        match = re.fullmatch(rf"/repos/{repo}/pulls/(\d+)/merge", route)
        if method == "PUT" and match:
            number = int(match.group(1))
            self.merges.append((number, body, token))
            return {"sha": "merged123456"}

        raise AssertionError(f"Unhandled {method} {path}")


def summary_text(run):
    return "\n".join(run.summary)


class GateTests(unittest.TestCase):
    def test_chatgpt_wake_never_merges_even_if_marked_ready(self):
        examples = [
            make_pull(title=gate.WAKE_TITLE),
            make_pull(labels=[{"name": "chatgpt-wake"}]),
            make_pull(head={"sha": "abc1234", "ref": gate.WAKE_BRANCH,
                            "repo": {"full_name": "owner/repo"}}),
        ]
        for pull in examples:
            with self.subTest(pull=pull):
                fake = FakeGate([pull])
                fake.run()
                self.assertEqual(fake.merges, [])
                self.assertIn("ChatGPT wake", summary_text(fake))

    def test_merges_when_every_rule_passes(self):
        fake = FakeGate([make_pull()])
        fake.run()
        self.assertEqual(
            fake.merges,
            [(1, {"merge_method": "merge", "sha": "abc1234"}, None)],
        )
        self.assertEqual(fake.posted, [(1, gate.MERGE_COMMENT)])
        self.assertIn("MERGED", summary_text(fake))

    def test_dry_run_only_reports(self):
        fake = FakeGate([make_pull()], dry_run=True)
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertEqual(fake.posted, [])
        self.assertIn("WOULD MERGE", summary_text(fake))

    def test_stop_issue_blocks_everything(self):
        fake = FakeGate(
            [make_pull()], issues=[{"number": 7, "title": "STOP all merges"}]
        )
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("Stopped", summary_text(fake))

    def test_stop_issue_is_case_insensitive_and_stripped(self):
        fake = FakeGate(
            [make_pull()], issues=[{"number": 7, "title": "  stop now"}]
        )
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("Stopped", summary_text(fake))

    def test_pull_request_titled_stop_does_not_stop(self):
        issue = {
            "number": 7,
            "title": "STOP!",
            "pull_request": {"url": "x"},
        }
        fake = FakeGate([make_pull()], issues=[issue])
        fake.run()
        self.assertEqual(len(fake.merges), 1)

    def test_stop_file_blocks_everything(self):
        fake = FakeGate([make_pull()], stop_file=True)
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("STOP file", summary_text(fake))

    def test_draft_is_skipped(self):
        fake = FakeGate([make_pull(draft=True)])
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("draft", summary_text(fake))

    def test_each_hold_label_is_skipped(self):
        for label in ("hold", "do-not-merge", "do not merge"):
            with self.subTest(label=label):
                fake = FakeGate(
                    [make_pull(labels=[{"name": label}])]
                )
                fake.run()
                self.assertEqual(fake.merges, [])
                self.assertIn("held", summary_text(fake))

    def test_fork_is_skipped(self):
        pull = make_pull()
        pull["head"]["repo"]["full_name"] = "someone/fork"
        fake = FakeGate([pull])
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("another repository", summary_text(fake))

    def test_normal_pull_uses_workflow_token(self):
        fake = FakeGate([make_pull()], files=["research/notes.md"])
        fake.run()
        self.assertEqual(len(fake.merges), 1)
        self.assertIsNone(fake.merges[0][2])

    def test_pending_check_run_is_skipped(self):
        fake = FakeGate(
            [make_pull()],
            check_runs=[{"name": "tests", "status": "in_progress"}],
        )
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("still running", summary_text(fake))

    def test_failed_check_run_is_skipped(self):
        fake = FakeGate(
            [make_pull()],
            check_runs=[
                {"name": "tests", "status": "completed", "conclusion": "failure"}
            ],
        )
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("failure", summary_text(fake))

    def test_cancelled_check_run_is_skipped(self):
        fake = FakeGate(
            [make_pull()],
            check_runs=[
                {
                    "name": "tests",
                    "status": "completed",
                    "conclusion": "cancelled",
                }
            ],
        )
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("cancelled", summary_text(fake))

    def test_neutral_and_skipped_checks_are_allowed(self):
        fake = FakeGate(
            [make_pull()],
            check_runs=[
                {
                    "name": "a",
                    "status": "completed",
                    "conclusion": "neutral",
                },
                {
                    "name": "b",
                    "status": "completed",
                    "conclusion": "skipped",
                },
                {
                    "name": "c",
                    "status": "completed",
                    "conclusion": "success",
                },
            ],
        )
        fake.run()
        self.assertEqual(len(fake.merges), 1)

    def test_newest_check_run_for_a_name_wins(self):
        fake = FakeGate(
            [make_pull()],
            check_runs=[
                {
                    "id": 1,
                    "name": "tests",
                    "status": "completed",
                    "conclusion": "failure",
                },
                {
                    "id": 2,
                    "name": "tests",
                    "status": "completed",
                    "conclusion": "success",
                },
            ],
        )
        fake.run()
        self.assertEqual(len(fake.merges), 1)

    def test_pending_commit_status_is_skipped(self):
        fake = FakeGate(
            [make_pull()],
            statuses=[{"context": "ci", "state": "pending"}],
        )
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("pending", summary_text(fake))

    def test_failed_commit_status_is_skipped(self):
        fake = FakeGate(
            [make_pull()],
            statuses=[{"context": "ci", "state": "failure"}],
        )
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("failure", summary_text(fake))

    def test_error_commit_status_is_skipped(self):
        fake = FakeGate(
            [make_pull()],
            statuses=[{"context": "ci", "state": "error"}],
        )
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("error", summary_text(fake))

    def test_success_commit_status_is_allowed(self):
        fake = FakeGate(
            [make_pull()],
            statuses=[{"context": "ci", "state": "success"}],
        )
        fake.run()
        self.assertEqual(len(fake.merges), 1)

    def test_newest_commit_status_for_a_context_wins(self):
        fake = FakeGate(
            [make_pull()],
            statuses=[
                {
                    "context": "ci",
                    "state": "success",
                    "created_at": "2026-01-01T02:00:00Z",
                },
                {
                    "context": "ci",
                    "state": "failure",
                    "created_at": "2026-01-01T01:00:00Z",
                },
            ],
        )
        fake.run()
        self.assertEqual(len(fake.merges), 1)

    def test_not_mergeable_is_skipped(self):
        fake = FakeGate([make_pull(mergeable=False)])
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("waiting", summary_text(fake))

    def test_unknown_mergeable_state_is_skipped(self):
        fake = FakeGate([make_pull(mergeable=None)])
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("waiting", summary_text(fake))

    def test_mergeable_state_not_clean_is_skipped(self):
        fake = FakeGate([make_pull(mergeable_state="behind")])
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("behind", summary_text(fake))

    def test_unapproved_branch_waits_for_micah(self):
        pull = make_pull()
        pull["head"]["ref"] = "feature/thing"
        fake = FakeGate([pull])
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("not an approved bot", summary_text(fake))

    def test_missing_approved_list_merges_nothing(self):
        fake = FakeGate([make_pull()], approved=None)
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("not an approved bot", summary_text(fake))

    def test_claude_branch_is_an_approved_bot(self):
        pull = make_pull(body="Did work.\n\nGenerated with [Claude Code]")
        pull["head"]["ref"] = "claude/fix"
        fake = FakeGate([pull])
        fake.run()
        self.assertEqual(len(fake.merges), 1)

    def test_control_files_always_wait_and_comment_once(self):
        for name in (".github/workflows/test.yml", ".github/approved-bots.txt",
                     "runner/auto_merge_gate.py", "AGENTS.md", "TASK.md",
                     "opencode.json", "phone/phone_runner.py", "bot-access.json",
                     "docs/token_notes.md"):
            with self.subTest(name=name):
                fake = FakeGate([make_pull()], files=[name])
                fake.run()
                fake.run()
                self.assertEqual(fake.merges, [])
                self.assertEqual(fake.posted, [(1, gate.CONTROL_COMMENT)])
                self.assertIn("control files", summary_text(fake))

    def test_dry_run_does_not_post_control_comment(self):
        fake = FakeGate([make_pull()], files=["AGENTS.md"], dry_run=True)
        fake.run()
        self.assertEqual(fake.posted, [])

    def test_behind_main_waits(self):
        fake = FakeGate([make_pull()], behind_by=3)
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("behind main", summary_text(fake))

    def test_missing_required_test_check_waits(self):
        fake = FakeGate([make_pull()], required_runs=[])
        fake.run()
        self.assertEqual(fake.merges, [])
        self.assertIn("has not run", summary_text(fake))

    def test_required_check_from_another_app_does_not_count(self):
        fake = FakeGate([make_pull()], required_runs=[{
            "id": 2, "name": gate.REQUIRED_CHECK, "status": "completed",
            "conclusion": "success", "app": {"slug": "some-bot"}}])
        fake.run()
        self.assertEqual(fake.merges, [])

    def test_failed_or_skipped_required_check_waits(self):
        for conclusion in ("failure", "skipped", "neutral"):
            with self.subTest(conclusion=conclusion):
                fake = FakeGate([make_pull()], required_runs=[{
                    "id": 3, "name": gate.REQUIRED_CHECK, "status": "completed",
                    "conclusion": conclusion, "app": {"slug": "github-actions"}}])
                fake.run()
                self.assertEqual(fake.merges, [])
                self.assertIn("did not pass", summary_text(fake))

    def test_closed_pull_is_ignored(self):
        fake = FakeGate([make_pull(state="closed")])
        fake.run()
        self.assertEqual(fake.merges, [])


if __name__ == "__main__":
    unittest.main()
