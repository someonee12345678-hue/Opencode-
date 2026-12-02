import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import phone_runner as runner_module


COMMIT_TIME = "2026-12-02T10:00:00Z"
APCCS = f"{runner_module.OWNER}/apccs"
WORKFLOWS = runner_module.WORKFLOWS_REPO


class StubRunner:
    def __init__(self):
        self.calls = []
        self.handlers = []

    def on(self, predicate, stdout="", returncode=0, stderr=""):
        self.handlers.append((predicate, returncode, stdout, stderr))

    def run(self, args, cwd=None, input_text=None, timeout=None):
        args = list(args)
        self.calls.append(
            {
                "args": args,
                "cwd": cwd,
                "input": input_text,
                "timeout": timeout,
            }
        )
        for predicate, returncode, stdout, stderr in reversed(self.handlers):
            if predicate(args):
                return subprocess.CompletedProcess(
                    args, returncode, stdout, stderr
                )
        return subprocess.CompletedProcess(
            args, 1, "", "unexpected command"
        )

    def find(self, *prefix):
        return [
            call
            for call in self.calls
            if call["args"][: len(prefix)] == list(prefix)
        ]

    def called(self, *prefix):
        return bool(self.find(*prefix))

    def bodies(self):
        result = []
        for call in self.calls:
            args = call["args"]
            if "--body" in args:
                result.append(args[args.index("--body") + 1])
        return result


def starts_with(*prefix):
    prefix = list(prefix)
    return lambda args: args[: len(prefix)] == prefix


def starts_with_and_contains(prefix, needle):
    prefix = list(prefix)
    return lambda args: args[: len(prefix)] == prefix and needle in args


class PhoneRunnerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.stub = StubRunner()
        self.stub.on(starts_with("gh", "issue", "list"), stdout="[]")
        self.sleeps = []
        self.runner = runner_module.PhoneRunner(
            home=self.home,
            runner=self.stub,
            sleep=self.sleeps.append,
            logger=lambda message: None,
        )

    def make_pr(self, **overrides):
        pull_request = {
            "number": 7,
            "title": "A change",
            "body": "A normal pull request.",
            "author": {"login": "some-contributor"},
            "isDraft": False,
            "labels": [],
            "mergeable": "MERGEABLE",
            "mergeStateStatus": "CLEAN",
            "headRefOid": "abc123",
            "headRepository": {"name": "apccs"},
            "headRepositoryOwner": {"login": runner_module.OWNER},
            "isCrossRepository": False,
            "commits": [{"oid": "abc123", "committedDate": COMMIT_TIME}],
            "comments": [
                {
                    "author": {"login": runner_module.OWNER},
                    "createdAt": "2026-12-02T10:05:00Z",
                    "body": "Ready to merge.",
                }
            ],
            "reviews": [],
            "statusCheckRollup": [
                {
                    "__typename": "CheckRun",
                    "name": "tests",
                    "status": "COMPLETED",
                    "conclusion": "SUCCESS",
                }
            ],
            "state": "OPEN",
        }
        pull_request.update(overrides)
        return pull_request

    def respond_pr_view(self, pull_request, returncode=0):
        self.stub.on(
            starts_with("gh", "pr", "view"),
            stdout=json.dumps(pull_request),
            returncode=returncode,
        )

    def respond_stop_issue(self, repo, title="STOP the phone runner"):
        self.stub.on(
            starts_with_and_contains(("gh", "issue", "list"), repo),
            stdout=json.dumps([{"number": 1, "title": title}]),
        )

    def test_parse_job_reads_type_and_fields(self):
        job_type, fields = self.runner.parse_job(
            "JOB: merge\r\nREPO: apccs\r\nPR: 12\r\n"
        )
        self.assertEqual(job_type, "merge")
        self.assertEqual(fields, {"REPO": "apccs", "PR": "12"})
        self.assertEqual(self.runner.parse_job("hello")[0], None)
        self.assertEqual(self.runner.parse_job("")[0], None)

    def test_normalize_repo_allows_only_the_five(self):
        for name in runner_module.REPO_NAMES:
            self.assertEqual(
                self.runner.normalize_repo(name), f"{runner_module.OWNER}/{name}"
            )
            self.assertEqual(
                self.runner.normalize_repo(f"{runner_module.OWNER}/{name}"),
                f"{runner_module.OWNER}/{name}",
            )
        self.assertIsNone(self.runner.normalize_repo("someone-else/apccs"))
        self.assertIsNone(self.runner.normalize_repo("not-a-repo"))
        self.assertIsNone(self.runner.normalize_repo(""))
        self.assertIsNone(
            self.runner.normalize_repo(f"{runner_module.OWNER}/apccs/extra")
        )

    def test_list_jobs_ignores_other_authors_and_missing_labels(self):
        self.stub.on(
            starts_with("gh", "issue", "list"),
            stdout=json.dumps(
                [
                    {
                        "number": 2,
                        "author": {"login": runner_module.OWNER},
                        "labels": [{"name": "phone-job"}],
                        "body": "JOB: sync\nREPO: apccs",
                    },
                    {
                        "number": 1,
                        "author": {"login": "someone-else"},
                        "labels": [{"name": "phone-job"}],
                        "body": "JOB: sync\nREPO: apccs",
                    },
                    {
                        "number": 3,
                        "author": {"login": runner_module.OWNER},
                        "labels": [{"name": "other"}],
                        "body": "JOB: sync\nREPO: apccs",
                    },
                ]
            ),
        )
        jobs = self.runner.list_jobs()
        self.assertEqual([job["number"] for job in jobs], [2])

    def test_sync_clones_then_pulls(self):
        self.stub.on(
            starts_with("gh", "repo", "clone"),
            stdout="cloned",
        )
        ok, message = self.runner.sync_repo(APCCS)
        self.assertTrue(ok)
        self.assertIn("Cloned", message)
        clone_calls = self.stub.find("gh", "repo", "clone")
        self.assertEqual(clone_calls[0]["args"][3], APCCS)
        self.assertEqual(
            clone_calls[0]["args"][4], str(self.home / "repos" / "apccs")
        )

        self.stub.calls.clear()
        (self.home / "repos" / "apccs" / ".git").mkdir(parents=True)
        self.stub.on(starts_with("git", "-C"), stdout="pulled")
        ok, message = self.runner.sync_repo(APCCS)
        self.assertTrue(ok)
        self.assertIn("Updated", message)
        pull_calls = self.stub.find("git", "-C")
        self.assertEqual(
            pull_calls[0]["args"],
            [
                "git",
                "-C",
                str(self.home / "repos" / "apccs"),
                "pull",
                "--ff-only",
            ],
        )

    def test_sync_refuses_when_folder_is_not_a_clone(self):
        (self.home / "repos" / "apccs").mkdir(parents=True)
        ok, message = self.runner.sync_repo(APCCS)
        self.assertFalse(ok)
        self.assertIn("is not a git clone", message)
        self.assertFalse(self.stub.called("gh", "repo", "clone"))

    def test_sync_reports_clone_failure(self):
        self.stub.on(starts_with("gh", "repo", "clone"), returncode=1)
        ok, message = self.runner.sync_repo(APCCS)
        self.assertFalse(ok)
        self.assertIn("Could not clone", message)

    def test_test_job_uses_fixed_command_and_limits_summary(self):
        (self.home / "repos" / "apccs" / ".git").mkdir(parents=True)
        self.stub.on(starts_with("git", "-C"), stdout="pulled")
        output = "\n".join(f"line {number}" for number in range(100))
        self.stub.on(
            starts_with("python3", "tools/run_all_tests.py"),
            stdout=output,
        )
        ok, summary = self.runner.run_test(APCCS)
        self.assertTrue(ok)
        self.assertLessEqual(len(summary.splitlines()), 40)
        self.assertIn("Test", summary.splitlines()[0])
        self.assertIn("PASS", summary.splitlines()[0])
        self.assertEqual(summary.splitlines()[-1], "line 99")
        test_calls = self.stub.find("python3", "tools/run_all_tests.py")
        self.assertEqual(test_calls[0]["cwd"], self.home / "repos" / "apccs")
        self.assertFalse(self.stub.called("bash"))
        self.assertFalse(self.stub.called("sh"))

    def test_test_job_reports_failure_and_missing_command(self):
        (self.home / "repos" / "apccs" / ".git").mkdir(parents=True)
        self.stub.on(starts_with("git", "-C"), stdout="pulled")
        self.stub.on(
            starts_with("python3", "tools/run_all_tests.py"),
            stdout="boom",
            returncode=2,
        )
        ok, summary = self.runner.run_test(APCCS)
        self.assertFalse(ok)
        self.assertIn("FAIL", summary)
        ok, message = self.runner.run_test(f"{runner_module.OWNER}/workflows")
        self.assertFalse(ok)
        self.assertIn("No test command", message)

    def test_process_sync_job_comments_and_closes(self):
        self.stub.on(starts_with("gh", "repo", "clone"), stdout="cloned")
        self.stub.on(starts_with("gh", "issue", "comment"), stdout="ok")
        self.stub.on(starts_with("gh", "issue", "close"), stdout="ok")
        self.runner.process_job(
            {
                "number": 5,
                "body": "JOB: sync\nREPO: apccs\n",
            }
        )
        self.assertIn("Cloned", self.stub.bodies()[0])
        self.assertTrue(self.stub.called("gh", "issue", "close", "5"))

    def test_process_test_job_comments_and_closes(self):
        (self.home / "repos" / "uclrcde" / ".git").mkdir(parents=True)
        self.stub.on(starts_with("git", "-C"), stdout="pulled")
        self.stub.on(
            starts_with("python3", "tools/run_all_tests.py"), stdout="all good"
        )
        self.stub.on(starts_with("gh", "issue", "comment"), stdout="ok")
        self.stub.on(starts_with("gh", "issue", "close"), stdout="ok")
        self.runner.process_job(
            {
                "number": 6,
                "body": "JOB: test\nREPO: uclrcde\n",
            }
        )
        self.assertIn("PASS", self.stub.bodies()[0])
        self.assertTrue(self.stub.called("gh", "issue", "close", "6"))

    def test_process_merge_job_merges_and_comments(self):
        self.respond_pr_view(self.make_pr())
        self.stub.on(starts_with("gh", "pr", "merge"), stdout="merged")
        self.stub.on(starts_with("gh", "pr", "comment"), stdout="ok")
        self.stub.on(starts_with("gh", "issue", "comment"), stdout="ok")
        self.stub.on(starts_with("gh", "issue", "close"), stdout="ok")
        self.runner.process_job(
            {
                "number": 8,
                "body": "JOB: merge\nREPO: apccs\nPR: 7\n",
            }
        )
        merge_calls = self.stub.find("gh", "pr", "merge")
        self.assertEqual(merge_calls[0]["args"][6], "--merge")
        self.assertIn(runner_module.MERGE_COMMENT, self.stub.bodies())
        self.assertTrue(self.stub.called("gh", "issue", "close", "8"))

    def test_process_refuses_unknown_job_and_bad_repo(self):
        self.stub.on(starts_with("gh", "issue", "comment"), stdout="ok")
        self.stub.on(starts_with("gh", "issue", "close"), stdout="ok")
        self.runner.process_job(
            {"number": 9, "body": "JOB: launch\nREPO: apccs\n"}
        )
        self.assertEqual(self.stub.bodies()[0], "unknown job type")

        self.stub.calls.clear()
        self.runner.process_job(
            {"number": 10, "body": "JOB: sync\nREPO: someone-else/apccs\n"}
        )
        self.assertIn("Refused", self.stub.bodies()[0])
        self.assertFalse(self.stub.called("gh", "repo", "clone"))

        self.stub.calls.clear()
        self.runner.process_job(
            {"number": 11, "body": "JOB: merge\nREPO: apccs\nPR: abc\n"}
        )
        self.assertIn("Refused", self.stub.bodies()[0])

    def test_merge_rule_stop_file_and_stop_issues(self):
        self.assertTrue(self.runner.merge_allowed(APCCS, self.make_pr())[0])
        (self.home / "STOP-phone-runner").touch()
        ok, reason = self.runner.merge_allowed(APCCS, self.make_pr())
        self.assertFalse(ok)
        self.assertIn("STOP", reason)
        (self.home / "STOP-phone-runner").unlink()

        self.respond_stop_issue(APCCS)
        ok, reason = self.runner.merge_allowed(APCCS, self.make_pr())
        self.assertFalse(ok)
        self.assertIn("STOP", reason)

    def test_merge_rule_stop_issue_in_workflows(self):
        self.respond_stop_issue(WORKFLOWS)
        ok, reason = self.runner.merge_allowed(APCCS, self.make_pr())
        self.assertFalse(ok)
        self.assertIn("STOP", reason)

    def test_merge_rule_stop_check_error_refuses(self):
        self.stub.on(
            starts_with_and_contains(("gh", "issue", "list"), APCCS),
            returncode=1,
            stderr="network",
        )
        ok, reason = self.runner.merge_allowed(APCCS, self.make_pr())
        self.assertFalse(ok)
        self.assertIn("Could not check", reason)

    def test_merge_rule_hold_labels(self):
        for label in ("hold", "do-not-merge", "do not merge"):
            with self.subTest(label=label):
                ok, reason = self.runner.merge_allowed(
                    APCCS, self.make_pr(labels=[{"name": label}])
                )
                self.assertFalse(ok)
                self.assertIn("Label blocks", reason)

    def test_merge_rule_checks_must_finish_and_pass(self):
        cases = [
            (
                [
                    {
                        "__typename": "CheckRun",
                        "name": "slow",
                        "status": "IN_PROGRESS",
                        "conclusion": "",
                    }
                ],
                "has not finished",
            ),
            (
                [
                    {
                        "__typename": "CheckRun",
                        "name": "bad",
                        "status": "COMPLETED",
                        "conclusion": "FAILURE",
                    }
                ],
                "failed or was cancelled",
            ),
            (
                [
                    {
                        "__typename": "CheckRun",
                        "name": "cancel",
                        "status": "COMPLETED",
                        "conclusion": "CANCELLED",
                    }
                ],
                "failed or was cancelled",
            ),
            (
                [{"__typename": "StatusContext", "context": "old", "state": "PENDING"}],
                "has not finished",
            ),
            (
                [{"__typename": "StatusContext", "context": "old", "state": "FAILURE"}],
                "failed or was cancelled",
            ),
        ]
        for checks, reason in cases:
            with self.subTest(reason=reason):
                ok, message = self.runner.merge_allowed(
                    APCCS, self.make_pr(statusCheckRollup=checks)
                )
                self.assertFalse(ok)
                self.assertIn(reason, message)

        ok, _ = self.runner.merge_allowed(
            APCCS,
            self.make_pr(
                statusCheckRollup=[
                    {
                        "__typename": "CheckRun",
                        "name": "ok",
                        "status": "COMPLETED",
                        "conclusion": "SUCCESS",
                    },
                    {
                        "__typename": "CheckRun",
                        "name": "skip",
                        "status": "COMPLETED",
                        "conclusion": "SKIPPED",
                    },
                    {"__typename": "StatusContext", "context": "ok", "state": "SUCCESS"},
                ]
            ),
        )
        self.assertTrue(ok)

    def test_merge_rule_same_repository_and_clean_merge(self):
        for overrides in (
            {"isCrossRepository": True},
            {"headRepositoryOwner": {"login": "someone-else"}},
            {"headRepository": {"name": "other"}},
            {"mergeable": "CONFLICTING"},
            {"mergeable": "UNKNOWN"},
            {"isCrossRepository": None, "headRepository": None, "headRepositoryOwner": None},
        ):
            with self.subTest(overrides=overrides):
                ok, _ = self.runner.merge_allowed(
                    APCCS, self.make_pr(**overrides)
                )
                self.assertFalse(ok)

    def test_merge_rule_needs_ready_comment_newer_than_commit(self):
        cases = [
            {"comments": []},
            {
                "comments": [
                    {
                        "author": {"login": runner_module.OWNER},
                        "createdAt": "2026-12-02T09:00:00Z",
                        "body": "Ready to merge.",
                    }
                ]
            },
            {
                "comments": [
                    {
                        "author": {"login": "someone-else"},
                        "createdAt": "2026-12-02T11:00:00Z",
                        "body": "Ready to merge.",
                    }
                ]
            },
            {
                "comments": [
                    {
                        "author": {"login": runner_module.OWNER},
                        "createdAt": "2026-12-02T11:00:00Z",
                        "body": "Looks fine.",
                    }
                ]
            },
            {
                "comments": [
                    {
                        "author": {"login": runner_module.OWNER},
                        "createdAt": COMMIT_TIME,
                        "body": "Ready to merge.",
                    }
                ]
            },
        ]
        for overrides in cases:
            with self.subTest(overrides=overrides):
                ok, reason = self.runner.merge_allowed(
                    APCCS, self.make_pr(**overrides)
                )
                self.assertFalse(ok)
                self.assertIn("Ready to merge.", reason)

    def test_claude_pull_request_needs_independent_review(self):
        marked = "This was\n\nGenerated with [Claude Code]"
        ok, reason = self.runner.merge_allowed(
            APCCS, self.make_pr(body=marked)
        )
        self.assertFalse(ok)
        self.assertIn("independent bot review", reason)

        codex_comment = {
            "author": {"login": runner_module.CODEX_LOGIN},
            "createdAt": "2026-12-02T10:10:00Z",
            "body": "Didn't find any major issues",
        }
        ok, _ = self.runner.merge_allowed(
            APCCS,
            self.make_pr(body=marked, comments=self.make_pr()["comments"] + [codex_comment]),
        )
        self.assertTrue(ok)

        codex_review = {
            "author": {"login": runner_module.CODEX_LOGIN},
            "submittedAt": "2026-12-02T10:10:00Z",
            "body": "Didn\u2019t find any major issues",
            "state": "COMMENTED",
        }
        ok, _ = self.runner.merge_allowed(
            APCCS,
            self.make_pr(body=marked, reviews=[codex_review]),
        )
        self.assertTrue(ok)

        opencode_comment = {
            "author": {"login": runner_module.OPENCODE_LOGIN},
            "createdAt": "2026-12-02T10:10:00Z",
            "body": "APPROVED",
        }
        ok, _ = self.runner.merge_allowed(
            APCCS,
            self.make_pr(body=marked, comments=self.make_pr()["comments"] + [opencode_comment]),
        )
        self.assertTrue(ok)

        opencode_review_only = {
            "author": {"login": runner_module.OPENCODE_LOGIN},
            "submittedAt": "2026-12-02T10:10:00Z",
            "body": "APPROVED",
        }
        ok, _ = self.runner.merge_allowed(
            APCCS,
            self.make_pr(body=marked, reviews=[opencode_review_only]),
        )
        self.assertFalse(ok)

    def test_no_ai_approves_its_own_work(self):
        marked = "Generated with [Claude Code]"
        self_approval = {
            "author": {"login": runner_module.OPENCODE_LOGIN},
            "createdAt": "2026-12-02T10:10:00Z",
            "body": "APPROVED",
        }
        ok, _ = self.runner.merge_allowed(
            APCCS,
            self.make_pr(
                body=marked,
                author={"login": runner_module.OPENCODE_LOGIN},
                comments=self.make_pr()["comments"] + [self_approval],
            ),
        )
        self.assertFalse(ok)

    def test_review_must_be_newer_than_newest_commit(self):
        marked = "Generated with [Claude Code]"
        old_review = {
            "author": {"login": runner_module.CODEX_LOGIN},
            "createdAt": "2026-12-02T09:00:00Z",
            "body": "Didn't find any major issues",
        }
        ok, _ = self.runner.merge_allowed(
            APCCS,
            self.make_pr(body=marked, comments=self.make_pr()["comments"] + [old_review]),
        )
        self.assertFalse(ok)

    def test_draft_is_marked_ready_then_merged(self):
        pull_request = self.make_pr(isDraft=True)
        self.respond_pr_view(pull_request)
        self.stub.on(starts_with("gh", "pr", "ready"), stdout="ready")
        self.stub.on(starts_with("gh", "pr", "merge"), stdout="merged")
        self.stub.on(starts_with("gh", "pr", "comment"), stdout="ok")
        ok, message = self.runner.try_merge(APCCS, 7)
        self.assertTrue(ok)
        self.assertIn("Merged", message)
        ready_index = self.stub.calls.index(self.stub.find("gh", "pr", "ready")[0])
        merge_index = self.stub.calls.index(self.stub.find("gh", "pr", "merge")[0])
        self.assertLess(ready_index, merge_index)
        merge_calls = self.stub.find("gh", "pr", "merge")
        self.assertEqual(merge_calls[0]["args"][6], "--merge")
        self.assertIn(runner_module.MERGE_COMMENT, self.stub.bodies())

    def test_merge_failure_does_not_comment_on_pull_request(self):
        self.respond_pr_view(self.make_pr())
        self.stub.on(starts_with("gh", "pr", "merge"), returncode=1)
        self.stub.on(starts_with("gh", "pr", "comment"), stdout="ok")
        ok, message = self.runner.try_merge(APCCS, 7)
        self.assertFalse(ok)
        self.assertIn("Could not merge", message)
        self.assertFalse(self.stub.called("gh", "pr", "comment"))

    def test_unreadable_pull_request_is_refused(self):
        self.respond_pr_view({}, returncode=1)
        ok, message = self.runner.try_merge(APCCS, 7)
        self.assertFalse(ok)
        self.assertIn("Could not read", message)

    def test_sweep_checks_all_five_repositories(self):
        self.stub.on(starts_with("gh", "pr", "list"), stdout="[]")
        self.stub.on(
            starts_with_and_contains(("gh", "pr", "list"), APCCS),
            stdout=json.dumps([{"number": 7}]),
        )
        self.respond_pr_view(self.make_pr())
        self.stub.on(starts_with("gh", "pr", "merge"), stdout="merged")
        self.stub.on(starts_with("gh", "pr", "comment"), stdout="ok")
        merged = self.runner.sweep()
        self.assertEqual(merged, [f"{APCCS}#7"])
        listed_repos = {
            call["args"][call["args"].index("-R") + 1]
            for call in self.stub.find("gh", "pr", "list")
        }
        self.assertEqual(listed_repos, set(runner_module.ORDERED_REPOS))

    def test_sweep_skips_everything_when_stopped(self):
        (self.home / "STOP-phone-runner").touch()
        self.assertEqual(self.runner.sweep(), [])
        self.assertFalse(self.stub.called("gh", "pr", "list"))

    def test_sweep_stop_issue_only_skips_that_repository(self):
        uclrcde = f"{runner_module.OWNER}/uclrcde"
        self.respond_stop_issue(APCCS)
        self.stub.on(starts_with("gh", "pr", "list"), stdout="[]")
        self.stub.on(
            starts_with_and_contains(("gh", "pr", "list"), uclrcde),
            stdout=json.dumps([{"number": 9}]),
        )
        self.respond_pr_view(
            self.make_pr(number=9, headRepository={"name": "uclrcde"})
        )
        self.stub.on(starts_with("gh", "pr", "merge"), stdout="merged")
        self.stub.on(starts_with("gh", "pr", "comment"), stdout="ok")
        merged = self.runner.sweep()
        self.assertEqual(merged, [f"{uclrcde}#9"])
        listed_repos = {
            call["args"][call["args"].index("-R") + 1]
            for call in self.stub.find("gh", "pr", "list")
        }
        self.assertNotIn(APCCS, listed_repos)
        self.assertIn(uclrcde, listed_repos)

    def test_lock_stops_two_copies(self):
        first = runner_module.FileLock(self.home / "lock")
        second = runner_module.FileLock(self.home / "lock")
        self.assertTrue(first.acquire())
        self.assertFalse(second.acquire())
        first.release()
        self.assertTrue(second.acquire())
        second.release()

    def test_github_errors_back_off_and_retry(self):
        self.stub.on(starts_with("gh", "status"), returncode=1, stderr="temporary")
        process = self.runner._gh(["status"], retries=3)
        self.assertIsNone(process)
        self.assertEqual(len(self.stub.find("gh", "status")), 3)
        self.assertEqual(self.sleeps, [2, 4])

    def test_stop_requested_by_file_issue_or_error(self):
        self.assertFalse(self.runner.stop_requested(APCCS))
        (self.home / "STOP-phone-runner").touch()
        self.assertTrue(self.runner.stop_requested(APCCS))
        (self.home / "STOP-phone-runner").unlink()
        self.respond_stop_issue(APCCS, title="STOP")
        self.assertTrue(self.runner.stop_requested(APCCS))

    def test_stop_requested_refuses_when_github_cannot_be_checked(self):
        self.stub.on(
            starts_with_and_contains(("gh", "issue", "list"), WORKFLOWS),
            returncode=1,
            stderr="network",
        )
        self.assertTrue(self.runner.stop_requested())


if __name__ == "__main__":
    unittest.main()
