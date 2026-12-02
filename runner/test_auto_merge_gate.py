import copy
import re
import unittest
import urllib.error
from collections import namedtuple

import auto_merge_gate as gate

REPO = "octo/repo"
OWNER = "octo"
SHA = "a" * 40
COMMIT_DATE = "2026-12-01T10:00:00Z"
AFTER = "2026-12-01T11:00:00Z"
BEFORE = "2026-12-01T09:00:00Z"
Call = namedtuple("Call", "method path body token")


class FakeGitHub:
    def __init__(self):
        self.pulls = {}
        self.issues = []
        self.stop_file = False
        self.files = {}
        self.check_runs = {}
        self.statuses = {}
        self.commits = {}
        self.comments = {}
        self.merge_results = {}
        self.errors = {}
        self.calls = []
        self.merges = []
        self.comment_posts = []
        self.summaries = []

    def add_pull(self, number=1, **overrides):
        pull = {
            "number": number,
            "state": "open",
            "draft": False,
            "labels": [],
            "body": "A normal change.",
            "head": {"sha": SHA, "repo": {"full_name": REPO}},
            "base": {"ref": "main"},
            "mergeable": True,
            "mergeable_state": "clean",
            "title": f"Pull {number}",
        }
        pull.update(overrides)
        self.pulls[number] = pull
        return pull

    def add_comment(self, number, body, login=OWNER, created=AFTER):
        self.comments.setdefault(number, []).append({
            "body": body,
            "user": {"login": login},
            "created_at": created,
        })

    def add_check_run(self, name, status="completed", conclusion="success",
                      run_id=1, sha=SHA):
        self.check_runs.setdefault(sha, []).append({
            "name": name,
            "status": status,
            "conclusion": conclusion,
            "id": run_id,
        })

    def add_status(self, state, sha=SHA):
        self.statuses.setdefault(sha, []).append({"state": state})

    def gate(self, dry_run=False, merge_token=None):
        return gate.Gate(
            repo=REPO,
            token="workflow-token",
            owner=OWNER,
            api="https://api.example.test",
            dry_run=dry_run,
            merge_token=merge_token,
            transport=self.transport,
            report=self.summaries.append,
            sleep=lambda _: None,
            mergeable_attempts=2,
            mergeable_delay=0,
        )

    def transport(self, method, path, body=None, missing_ok=False, token=None):
        call = Call(method, path, body, token)
        self.calls.append(call)
        if (method, path) in self.errors:
            raise self.errors[(method, path)]
        base = path.split("?")[0]
        prefix = "/repos/" + REPO

        if method == "GET" and base == prefix + "/issues":
            return copy.deepcopy(self.issues)
        if method == "GET" and base == prefix + "/contents/STOP":
            if self.stop_file:
                return {"name": "STOP"}
            if missing_ok:
                return None
            raise AssertionError("STOP lookup should allow a 404")
        if method == "GET" and base == prefix + "/pulls":
            return copy.deepcopy([self.pulls[number] for number in sorted(self.pulls)])

        match = re.fullmatch(re.escape(prefix) + r"/pulls/(\d+)", base)
        if method == "GET" and match:
            number = int(match.group(1))
            return copy.deepcopy(self.pulls.get(number))
        match = re.fullmatch(re.escape(prefix) + r"/pulls/(\d+)/files", base)
        if method == "GET" and match:
            return copy.deepcopy(self.files.get(int(match.group(1)), []))
        match = re.fullmatch(re.escape(prefix) + r"/pulls/(\d+)/merge", base)
        if method == "PUT" and match:
            number = int(match.group(1))
            self.merges.append(call)
            return {"sha": self.merge_results.get(number, "b" * 40)}

        match = re.fullmatch(re.escape(prefix) + r"/commits/([^/]+)/check-runs", base)
        if method == "GET" and match:
            return {"check_runs": copy.deepcopy(self.check_runs.get(match.group(1), []))}
        match = re.fullmatch(re.escape(prefix) + r"/commits/([^/]+)/status", base)
        if method == "GET" and match:
            return {"statuses": copy.deepcopy(self.statuses.get(match.group(1), []))}
        match = re.fullmatch(re.escape(prefix) + r"/commits/([^/]+)", base)
        if method == "GET" and match:
            return copy.deepcopy(self.commits.get(match.group(1), {
                "commit": {
                    "committer": {"date": COMMIT_DATE},
                    "author": {"date": COMMIT_DATE},
                },
            }))

        match = re.fullmatch(re.escape(prefix) + r"/issues/(\d+)/comments", base)
        if method == "GET" and match:
            return copy.deepcopy(self.comments.get(int(match.group(1)), []))
        if method == "POST" and match:
            number = int(match.group(1))
            comment = {
                "body": (body or {}).get("body"),
                "user": {"login": "github-actions[bot]"},
                "created_at": AFTER,
            }
            self.comments.setdefault(number, []).append(comment)
            self.comment_posts.append(call)
            return comment

        if missing_ok:
            return None
        raise AssertionError(f"unexpected call {method} {path}")


class GateTests(unittest.TestCase):
    def setUp(self):
        self.api = FakeGitHub()
        self.api.add_pull(1)
        self.api.add_comment(1, "Ready to merge.")

    def run_gate(self, **kwargs):
        return self.api.gate(**kwargs).run()

    def summary(self):
        return "\n".join(self.api.summaries)

    def posted_bodies(self):
        return [(call.body or {}).get("body") for call in self.api.comment_posts]

    def test_happy_path_merges_and_posts_undo_note(self):
        self.run_gate()
        self.assertEqual(len(self.api.merges), 1)
        self.assertEqual(self.api.merges[0].body, {"merge_method": "merge", "sha": SHA})
        self.assertEqual(self.api.merges[0].token, "workflow-token")
        self.assertEqual(self.posted_bodies()[-1], gate.UNDO_NOTE)
        self.assertIn("- #1: MERGED", self.summary())
        self.assertIn("Merged 1 pull request(s).", self.summary())

    def test_draft_is_skipped(self):
        self.api.pulls[1]["draft"] = True
        self.run_gate()
        self.assertEqual(self.api.merges, [])
        self.assertIn("waiting (draft)", self.summary())

    def test_hold_labels_are_skipped(self):
        for label in ("hold", "do-not-merge", "do not merge", "HOLD"):
            with self.subTest(label=label):
                self.setUp()
                self.api.pulls[1]["labels"] = [{"name": label}]
                self.run_gate()
                self.assertEqual(self.api.merges, [])
                self.assertIn("held (hold label)", self.summary())

    def test_stop_issue_stops_everything(self):
        self.api.issues.append({"number": 12, "title": "STOP the gate"})
        self.run_gate()
        self.assertEqual(self.api.merges, [])
        self.assertIn("Stopped: open issue #12", self.summary())

    def test_stop_titled_pull_request_does_not_stop_the_gate(self):
        self.api.issues.append({
            "number": 12,
            "title": "STOP but this is a pull request",
            "pull_request": {},
        })
        self.run_gate()
        self.assertEqual(len(self.api.merges), 1)

    def test_stop_file_on_main_stops_everything(self):
        self.api.stop_file = True
        self.run_gate()
        self.assertEqual(self.api.merges, [])
        self.assertIn("STOP file is on main", self.summary())

    def test_fork_is_skipped(self):
        self.api.pulls[1]["head"]["repo"]["full_name"] = "other/repo"
        self.run_gate()
        self.assertEqual(self.api.merges, [])
        self.assertIn("another copy", self.summary())

    def test_unmergeable_pull_request_is_skipped(self):
        for mergeable, state in ((False, "dirty"), (True, "blocked"), (None, "unknown")):
            with self.subTest(mergeable=mergeable, state=state):
                self.setUp()
                self.api.pulls[1]["mergeable"] = mergeable
                self.api.pulls[1]["mergeable_state"] = state
                self.run_gate()
                self.assertEqual(self.api.merges, [])
                self.assertIn("waiting (GitHub says:", self.summary())

    def test_unfinished_check_run_is_skipped(self):
        self.api.add_check_run("tests", status="in_progress", conclusion=None)
        self.run_gate()
        self.assertEqual(self.api.merges, [])
        self.assertIn("check 'tests' is still running", self.summary())

    def test_failed_or_cancelled_check_runs_are_skipped(self):
        for conclusion in ("failure", "cancelled", "timed_out", "action_required"):
            with self.subTest(conclusion=conclusion):
                self.setUp()
                self.api.add_check_run("tests", conclusion=conclusion)
                self.run_gate()
                self.assertEqual(self.api.merges, [])
                self.assertIn(f"check 'tests' is {conclusion}", self.summary())

    def test_neutral_and_skipped_check_runs_are_allowed(self):
        self.api.add_check_run("lint", conclusion="neutral", run_id=1)
        self.api.add_check_run("docs", conclusion="skipped", run_id=2)
        self.run_gate()
        self.assertEqual(len(self.api.merges), 1)

    def test_unfinished_commit_status_is_skipped(self):
        self.api.add_status("pending")
        self.run_gate()
        self.assertEqual(self.api.merges, [])
        self.assertIn("a commit status is still running", self.summary())

    def test_failed_commit_status_is_skipped(self):
        for state in ("failure", "error"):
            with self.subTest(state=state):
                self.setUp()
                self.api.add_status(state)
                self.run_gate()
                self.assertEqual(self.api.merges, [])
                self.assertIn(f"a commit status is {state}", self.summary())

    def test_successful_commit_status_is_allowed(self):
        self.api.add_status("success")
        self.run_gate()
        self.assertEqual(len(self.api.merges), 1)

    def test_no_sign_off_is_skipped(self):
        self.api.comments = {}
        self.run_gate()
        self.assertEqual(self.api.merges, [])
        self.assertIn("no 'Ready to merge.' sign-off", self.summary())

    def test_sign_off_by_someone_else_is_skipped(self):
        self.api.comments = {}
        self.api.add_comment(1, "Ready to merge.", login="someone-else")
        self.run_gate()
        self.assertEqual(self.api.merges, [])
        self.assertIn("no 'Ready to merge.' sign-off", self.summary())

    def test_sign_off_before_newest_commit_is_skipped(self):
        self.api.comments = {}
        self.api.add_comment(1, "Ready to merge.", created=BEFORE)
        self.run_gate()
        self.assertEqual(self.api.merges, [])
        self.assertIn("no 'Ready to merge.' sign-off", self.summary())

    def test_sign_off_requires_exact_text(self):
        self.api.comments = {}
        self.api.add_comment(1, "ready to merge.")
        self.run_gate()
        self.assertEqual(self.api.merges, [])
        self.assertIn("no 'Ready to merge.' sign-off", self.summary())

    def test_sign_off_may_have_other_text(self):
        self.api.comments = {}
        self.api.add_comment(1, "Looks good. Ready to merge. Thanks")
        self.run_gate()
        self.assertEqual(len(self.api.merges), 1)

    def test_claude_written_pull_request_is_skipped(self):
        self.api.pulls[1]["body"] = (
            "A change\n\nGenerated with [Claude Code](https://claude.ai/code)")
        self.run_gate()
        self.assertEqual(self.api.merges, [])
        self.assertIn("written by Claude", self.summary())

    def test_control_file_without_merge_token_is_skipped_and_commented_once(self):
        self.api.files[1] = [{"filename": ".github/workflows/gate.yml"}]
        self.run_gate()
        self.assertEqual(self.api.merges, [])
        self.assertIn("needs Micah's tap (it changes the control files)", self.summary())
        self.assertEqual(self.posted_bodies(), [gate.NEEDS_TAP])
        self.run_gate()
        self.assertEqual(self.api.merges, [])
        self.assertEqual(self.posted_bodies(), [gate.NEEDS_TAP])

    def test_control_file_with_merge_token_merges_with_that_token(self):
        self.api.files[1] = [{"filename": ".github/workflows/gate.yml"}]
        self.run_gate(merge_token="merge-token")
        self.assertEqual(len(self.api.merges), 1)
        self.assertEqual(self.api.merges[0].token, "merge-token")
        other_tokens = {call.token for call in self.api.calls if call.method != "PUT"}
        self.assertEqual(other_tokens, {"workflow-token"})

    def test_non_control_file_merges_with_workflow_token(self):
        self.api.files[1] = [{"filename": "runner/auto_merge_gate.py"}]
        self.run_gate()
        self.assertEqual(len(self.api.merges), 1)
        self.assertEqual(self.api.merges[0].token, "workflow-token")

    def test_dry_run_reports_without_merging_or_commenting(self):
        self.api.files[1] = [{"filename": ".github/workflows/gate.yml"}]
        self.run_gate(dry_run=True, merge_token="merge-token")
        self.assertEqual(self.api.merges, [])
        self.assertEqual(self.api.comment_posts, [])
        self.assertIn("- #1: WOULD MERGE.", self.summary())
        self.assertIn("dry run: nothing merged", self.summary())

    def test_dry_run_control_file_without_token_posts_no_comment(self):
        self.api.files[1] = [{"filename": ".github/workflows/gate.yml"}]
        self.run_gate(dry_run=True)
        self.assertEqual(self.api.merges, [])
        self.assertEqual(self.api.comment_posts, [])
        self.assertIn("needs Micah's tap", self.summary())

    def test_github_error_on_one_pull_request_does_not_stop_the_others(self):
        self.api.add_pull(2)
        self.api.add_comment(2, "Ready to merge.")
        self.api.errors[("PUT", f"/repos/{REPO}/pulls/1/merge")] = urllib.error.HTTPError(
            "https://api.example.test", 405, "Method Not Allowed", {}, None)
        self.run_gate()
        self.assertEqual(len(self.api.merges), 1)
        self.assertEqual(self.api.merges[0].path, f"/repos/{REPO}/pulls/2/merge")
        self.assertIn("not merged (GitHub said 405)", self.summary())
        self.assertIn("#2: MERGED", self.summary())

    def test_no_open_pull_requests(self):
        self.api.pulls = {}
        self.run_gate()
        self.assertEqual(self.api.merges, [])
        self.assertIn("No open pull requests.", self.summary())


if __name__ == "__main__":
    unittest.main()
