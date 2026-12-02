import json
import os
import tempfile
import unittest
from pathlib import Path

import phone_runner


OWNER = phone_runner.OWNER
COMMIT_TIME = "2026-12-02T09:00:00Z"
READY_TIME = "2026-12-02T09:30:00Z"
OLD_TIME = "2026-12-02T08:00:00Z"


class Result:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class FakeRun:
    def __init__(self):
        self.calls = []
        self.routes = []

    def route(self, predicate, result):
        self.routes.append((predicate, result))

    def __call__(self, args, cwd=None, input_text=None):
        args = list(args)
        self.calls.append((args, cwd))
        for predicate, result in self.routes:
            if predicate(args):
                if callable(result):
                    return result(args)
                return result
        return Result()

    def commands(self):
        return [args for args, _ in self.calls]

    def matching(self, *parts):
        return [args for args in self.commands() if all(part in args for part in parts)]


def cmd(*parts):
    parts = list(parts)

    def predicate(args):
        return args[: len(parts)] == parts

    return predicate


def contains(*parts):
    def predicate(args):
        return all(part in args for part in parts)

    return predicate


def json_result(data):
    return Result(stdout=json.dumps(data))


def passing_pr(repo="apccs", number=7, **overrides):
    data = {
        "number": number,
        "title": "A pull request",
        "body": "Normal body",
        "isDraft": False,
        "isCrossRepository": False,
        "mergeable": "MERGEABLE",
        "mergeStateStatus": "CLEAN",
        "labels": [],
        "headRepository": {"name": repo},
        "headRepositoryOwner": {"login": OWNER},
        "commits": [{"committedDate": COMMIT_TIME}],
        "statusCheckRollup": [
            {"__typename": "CheckRun", "name": "tests", "status": "COMPLETED", "conclusion": "SUCCESS"}
        ],
        "comments": [
            {"author": {"login": OWNER}, "body": "Ready to merge.", "createdAt": READY_TIME}
        ],
        "reviews": [],
    }
    data.update(overrides)
    return data


class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.fake = FakeRun()
        self.runner = phone_runner.PhoneRunner(
            run=self.fake,
            home=self.home,
            sleep=lambda seconds: None,
            clock=lambda: 0,
            gh_retries=1,
            base_backoff=0,
        )

    def tearDown(self):
        self.temp.cleanup()

    def route_stop_checks(self):
        self.fake.route(contains("--search", "STOP in:title"), json_result([]))

    def route_pr_view(self, repo, number, data):
        self.fake.route(
            lambda args: args[:3] == ["gh", "pr", "view"]
            and str(number) in args
            and f"{OWNER}/{repo}" in args,
            json_result(data),
        )

    def route_issues(self, issues):
        self.fake.route(contains("--label", "phone-job"), json_result(issues))

    def test_parse_job_reads_type_and_fields(self):
        job_type, fields = phone_runner.parse_job("JOB: sync\nREPO: apccs\nOther: yes\n")
        self.assertEqual(job_type, "sync")
        self.assertEqual(fields, {"REPO": "apccs", "OTHER": "yes"})

    def test_parse_job_rejects_missing_header(self):
        job_type, fields = phone_runner.parse_job("REPO: apccs")
        self.assertEqual(job_type, "")
        self.assertEqual(fields, {})

    def test_sync_clones_new_repository(self):
        result = self.runner.job_sync({"REPO": "apccs"})
        self.assertIn("cloned", result)
        clone = self.fake.matching("git", "clone")
        self.assertEqual(len(clone), 1)
        self.assertEqual(clone[0][-2:], [f"https://github.com/{OWNER}/apccs.git", str(self.home / "repos" / "apccs")])

    def test_sync_pulls_existing_repository(self):
        destination = self.home / "repos" / "apccs"
        (destination / ".git").mkdir(parents=True)
        result = self.runner.job_sync({"REPO": "apccs"})
        self.assertIn("pulled", result)
        pulls = self.fake.matching("git", "pull")
        self.assertEqual(pulls, [["git", "pull", "--ff-only"]])
        self.assertEqual(self.fake.calls[-1][1], destination)

    def test_sync_refuses_repository_outside_the_list(self):
        result = self.runner.job_sync({"REPO": "someone-else/secret"})
        self.assertTrue(result.startswith("refused:"))
        self.assertEqual(self.fake.matching("git", "clone"), [])

    def test_sync_accepts_full_owner_name(self):
        result = self.runner.job_sync({"REPO": f"{OWNER}/uclrcde"})
        self.assertIn("uclrcde", result)

    def test_test_job_syncs_then_runs_fixed_command(self):
        self.fake.route(cmd("git", "clone"), Result())
        self.fake.route(cmd("python3", "tools/run_all_tests.py"), Result(stdout="all good\n"))
        result = self.runner.job_test({"REPO": "uclrcde"})
        self.assertIn("PASSED", result)
        self.assertEqual(len(self.fake.matching("git", "clone")), 1)
        test_calls = self.fake.matching("python3", "tools/run_all_tests.py")
        self.assertEqual(len(test_calls), 1)
        self.assertEqual(self.fake.calls[-1][1], self.home / "repos" / "uclrcde")

    def test_test_job_summary_is_at_most_40_lines(self):
        destination = self.home / "repos" / "apccs"
        (destination / ".git").mkdir(parents=True)
        output = "\n".join(f"line {number}" for number in range(100))
        self.fake.route(cmd("python3", "tools/run_all_tests.py"), Result(stdout=output))
        result = self.runner.job_test({"REPO": "apccs"})
        self.assertLessEqual(len(result.splitlines()), 40)

    def test_test_job_reports_failure(self):
        destination = self.home / "repos" / "uclrcde"
        (destination / ".git").mkdir(parents=True)
        self.fake.route(cmd("python3", "tools/run_all_tests.py"), Result(returncode=1, stderr="boom\n"))
        result = self.runner.job_test({"REPO": "uclrcde"})
        self.assertIn("FAILED", result)
        self.assertIn("boom", result)

    def test_test_job_refuses_repository_without_a_command(self):
        result = self.runner.job_test({"REPO": "workflows"})
        self.assertIn("No test command", result)
        self.assertEqual(self.fake.matching("git"), [])

    def test_test_job_refuses_repository_outside_the_list(self):
        result = self.runner.job_test({"REPO": "someone-else/secret"})
        self.assertTrue(result.startswith("refused:"))
        self.assertEqual(self.fake.matching("git"), [])

    def test_merge_job_merges_a_ready_pull_request(self):
        self.route_stop_checks()
        self.route_pr_view("apccs", 7, passing_pr())
        result = self.runner.job_merge({"REPO": "apccs", "PR": "7"})
        self.assertIn("Merged apccs#7", result)
        self.assertEqual(len(self.fake.matching("gh", "pr", "merge", "7", "--merge")), 1)
        comments = self.fake.matching("gh", "pr", "comment", "7")
        self.assertEqual(len(comments), 1)
        self.assertIn(phone_runner.MERGE_COMMENT, comments[0])

    def test_merge_job_refuses_invalid_pull_request(self):
        for number in ("abc", "0", "-3", ""):
            with self.subTest(number=number):
                result = self.runner.job_merge({"REPO": "apccs", "PR": number})
                self.assertTrue(result.startswith("refused:"))
        self.assertEqual(self.fake.matching("gh", "pr", "merge"), [])

    def test_merge_job_refuses_repository_outside_the_list(self):
        result = self.runner.job_merge({"REPO": "someone-else/secret", "PR": "7"})
        self.assertTrue(result.startswith("refused:"))
        self.assertEqual(self.fake.matching("gh", "pr", "merge"), [])

    def test_merge_job_reports_rule_failure(self):
        self.route_stop_checks()
        self.route_pr_view("apccs", 7, passing_pr(labels=[{"name": "hold"}]))
        result = self.runner.job_merge({"REPO": "apccs", "PR": "7"})
        self.assertIn("Not merged", result)
        self.assertIn("blocked label", result)
        self.assertEqual(self.fake.matching("gh", "pr", "merge"), [])

    def test_unknown_job_gets_comment_and_is_closed(self):
        issue = {"number": 11, "body": "JOB: dance\nREPO: apccs"}
        result = self.runner.process_job(issue)
        self.assertEqual(result, phone_runner.UNKNOWN_JOB)
        comments = self.fake.matching("gh", "issue", "comment", "11")
        self.assertEqual(len(comments), 1)
        self.assertIn(phone_runner.UNKNOWN_JOB, comments[0])
        self.assertEqual(len(self.fake.matching("gh", "issue", "close", "11")), 1)

    def test_processed_job_is_commented_and_closed(self):
        issue = {"number": 12, "body": "JOB: sync\nREPO: apccs"}
        self.fake.route(cmd("git", "clone"), Result())
        self.runner.process_job(issue)
        self.assertEqual(len(self.fake.matching("gh", "issue", "comment", "12")), 1)
        self.assertEqual(len(self.fake.matching("gh", "issue", "close", "12")), 1)

    def test_list_jobs_ignores_wrong_author_or_label(self):
        self.route_issues(
            [
                {"number": 2, "body": "JOB: sync\nREPO: apccs", "author": {"login": OWNER}, "labels": [{"name": "phone-job"}]},
                {"number": 1, "body": "JOB: sync\nREPO: apccs", "author": {"login": "someone-else"}, "labels": [{"name": "phone-job"}]},
                {"number": 3, "body": "JOB: sync\nREPO: apccs", "author": {"login": OWNER}, "labels": [{"name": "other"}]},
            ]
        )
        jobs = self.runner.list_jobs()
        self.assertEqual([job["number"] for job in jobs], [2])

    def test_process_next_job_does_only_the_oldest_job(self):
        self.route_issues(
            [
                {"number": 9, "body": "JOB: sync\nREPO: apccs", "author": {"login": OWNER}, "labels": [{"name": "phone-job"}]},
                {"number": 3, "body": "JOB: sync\nREPO: apccs", "author": {"login": OWNER}, "labels": [{"name": "phone-job"}]},
            ]
        )
        self.fake.route(cmd("git", "clone"), Result())
        self.runner.process_next_job()
        self.assertEqual(len(self.fake.matching("gh", "issue", "comment", "3")), 1)
        self.assertEqual(self.fake.matching("gh", "issue", "comment", "9"), [])

    def test_stop_file_stops_jobs_and_sweeps(self):
        self.runner.stop_file.write_text("stop", encoding="utf-8")
        self.assertTrue(self.runner.is_stopped())
        self.assertIsNone(self.runner.process_next_job())
        self.assertEqual(self.runner.sweep(), [])
        self.assertEqual(self.fake.matching("gh", "issue", "list"), [])
        self.assertEqual(self.fake.matching("gh", "pr", "list"), [])

    def test_stop_issue_stops_jobs_and_sweeps(self):
        self.fake.route(contains("--search", "STOP in:title"), json_result([{"title": "STOP everything"}]))
        self.assertTrue(self.runner.is_stopped())
        self.assertIsNone(self.runner.process_next_job())
        self.assertEqual(self.runner.sweep(), [])
        self.assertEqual(self.fake.matching("gh", "pr", "list"), [])

    def test_merge_rule_1_stop_issue_in_target_repository(self):
        self.fake.route(
            lambda args: contains("--search", "STOP in:title")(args)
            and f"{OWNER}/apccs" in args,
            json_result([{"title": "STOP this repository"}]),
        )
        self.fake.route(contains("--search", "STOP in:title"), json_result([]))
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertFalse(ok)
        self.assertIn("STOP", reason)

    def test_merge_rule_1_stop_issue_in_workflows(self):
        self.fake.route(
            lambda args: contains("--search", "STOP in:title")(args)
            and f"{OWNER}/workflows" in args,
            json_result([{"title": "STOP everything"}]),
        )
        self.fake.route(contains("--search", "STOP in:title"), json_result([]))
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertFalse(ok)
        self.assertIn("STOP", reason)

    def test_merge_rule_1_stop_file(self):
        self.runner.stop_file.write_text("stop", encoding="utf-8")
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertFalse(ok)
        self.assertIn("STOP file", reason)

    def test_merge_rule_2_blocked_labels(self):
        for label in ("hold", "do-not-merge", "do not merge"):
            with self.subTest(label=label):
                self.fake.routes = []
                self.route_stop_checks()
                self.route_pr_view("apccs", 7, passing_pr(labels=[{"name": label}]))
                ok, reason = self.runner.check_merge_rules("apccs", 7)
                self.assertFalse(ok)
                self.assertIn("blocked label", reason)

    def test_merge_rule_3_pending_check(self):
        self.route_stop_checks()
        self.route_pr_view(
            "apccs",
            7,
            passing_pr(statusCheckRollup=[{"__typename": "CheckRun", "name": "tests", "status": "IN_PROGRESS"}]),
        )
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertFalse(ok)
        self.assertIn("still running", reason)

    def test_merge_rule_3_failed_check(self):
        self.route_stop_checks()
        self.route_pr_view(
            "apccs",
            7,
            passing_pr(
                statusCheckRollup=[
                    {"__typename": "CheckRun", "name": "tests", "status": "COMPLETED", "conclusion": "FAILURE"}
                ]
            ),
        )
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertFalse(ok)
        self.assertIn("failed or cancelled", reason)

    def test_merge_rule_3_cancelled_check(self):
        self.route_stop_checks()
        self.route_pr_view(
            "apccs",
            7,
            passing_pr(
                statusCheckRollup=[
                    {"__typename": "CheckRun", "name": "tests", "status": "COMPLETED", "conclusion": "CANCELLED"}
                ]
            ),
        )
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertFalse(ok)
        self.assertIn("failed or cancelled", reason)

    def test_merge_rule_3_status_context_pending(self):
        self.route_stop_checks()
        self.route_pr_view(
            "apccs",
            7,
            passing_pr(statusCheckRollup=[{"__typename": "StatusContext", "context": "ci", "state": "PENDING"}]),
        )
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertFalse(ok)
        self.assertIn("status check", reason)

    def test_merge_rule_3_all_checks_finished(self):
        self.route_stop_checks()
        self.route_pr_view(
            "apccs",
            7,
            passing_pr(
                statusCheckRollup=[
                    {"__typename": "CheckRun", "name": "tests", "status": "COMPLETED", "conclusion": "SUCCESS"},
                    {"__typename": "CheckRun", "name": "lint", "status": "COMPLETED", "conclusion": "NEUTRAL"},
                    {"__typename": "StatusContext", "context": "ci", "state": "SUCCESS"},
                ]
            ),
        )
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertTrue(ok, reason)

    def test_merge_rule_4_fork_is_refused(self):
        self.route_stop_checks()
        self.route_pr_view("apccs", 7, passing_pr(isCrossRepository=True))
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertFalse(ok)
        self.assertIn("fork", reason)

    def test_merge_rule_4_conflict_is_refused(self):
        self.route_stop_checks()
        self.route_pr_view("apccs", 7, passing_pr(mergeable="CONFLICTING"))
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertFalse(ok)
        self.assertIn("does not merge cleanly", reason)

    def test_merge_rule_5_requires_new_owner_comment(self):
        self.route_stop_checks()
        self.route_pr_view(
            "apccs",
            7,
            passing_pr(comments=[{"author": {"login": OWNER}, "body": "Ready to merge.", "createdAt": OLD_TIME}]),
        )
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertFalse(ok)
        self.assertIn("Ready to merge", reason)

    def test_merge_rule_5_requires_exact_text(self):
        self.route_stop_checks()
        self.route_pr_view(
            "apccs",
            7,
            passing_pr(comments=[{"author": {"login": OWNER}, "body": "almost ready", "createdAt": READY_TIME}]),
        )
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertFalse(ok)
        self.assertIn("Ready to merge", reason)

    def test_merge_rule_5_owner_comment_newer_than_commit(self):
        self.route_stop_checks()
        self.route_pr_view("apccs", 7, passing_pr())
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertTrue(ok, reason)

    def test_merge_rule_6_claude_needs_independent_review(self):
        self.route_stop_checks()
        self.route_pr_view("apccs", 7, passing_pr(body="Generated with [Claude Code]"))
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertFalse(ok)
        self.assertIn("independent review", reason)

    def test_merge_rule_6_codex_review_allows_merge(self):
        self.route_stop_checks()
        self.route_pr_view(
            "apccs",
            7,
            passing_pr(
                body="Generated with [Claude Code]",
                comments=[
                    {"author": {"login": OWNER}, "body": "Ready to merge.", "createdAt": READY_TIME},
                    {
                        "author": {"login": "chatgpt-codex-connector[bot]"},
                        "body": "Didn't find any major issues",
                        "createdAt": "2026-12-02T09:45:00Z",
                    },
                ],
            ),
        )
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertTrue(ok, reason)

    def test_merge_rule_6_actions_approval_allows_merge(self):
        self.route_stop_checks()
        self.route_pr_view(
            "apccs",
            7,
            passing_pr(
                body="Generated with [Claude Code]",
                comments=[
                    {"author": {"login": OWNER}, "body": "Ready to merge.", "createdAt": READY_TIME},
                    {
                        "author": {"login": "github-actions[bot]"},
                        "body": "OpenCode: APPROVED",
                        "createdAt": "2026-12-02T09:45:00Z",
                    },
                ],
            ),
        )
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertTrue(ok, reason)

    def test_merge_rule_6_old_review_does_not_count(self):
        self.route_stop_checks()
        self.route_pr_view(
            "apccs",
            7,
            passing_pr(
                body="Generated with [Claude Code]",
                reviews=[
                    {
                        "author": {"login": "chatgpt-codex-connector"},
                        "body": "Didn't find any major issues",
                        "submittedAt": OLD_TIME,
                    }
                ],
            ),
        )
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertFalse(ok)
        self.assertIn("independent review", reason)

    def test_merge_rule_7_draft_is_marked_ready_then_merged(self):
        self.route_stop_checks()
        self.route_pr_view("apccs", 7, passing_pr(isDraft=True))
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertTrue(ok, reason)
        self.runner.merge_pr("apccs", 7)
        ready_calls = self.fake.matching("gh", "pr", "ready", "7")
        merge_calls = self.fake.matching("gh", "pr", "merge", "7", "--merge")
        self.assertEqual(len(ready_calls), 1)
        self.assertEqual(len(merge_calls), 1)
        self.assertLess(self.fake.commands().index(ready_calls[0]), self.fake.commands().index(merge_calls[0]))

    def test_merge_rules_refuse_repository_outside_the_list(self):
        ok, reason = self.runner.check_merge_rules("someone-else/secret", 7)
        self.assertFalse(ok)
        self.assertIn("not allowed", reason)

    def test_sweep_checks_all_five_repositories(self):
        for repo in phone_runner.ALLOWED_REPOS:
            self.fake.route(
                lambda args, repo=repo: args[:3] == ["gh", "pr", "list"] and f"{OWNER}/{repo}" in args,
                json_result([{"number": 7}] if repo == "apccs" else []),
            )
        self.route_stop_checks()
        self.route_pr_view("apccs", 7, passing_pr())
        merged = self.runner.sweep()
        self.assertEqual(merged, [("apccs", 7)])
        listed = {args[args.index("--repo") + 1] for args in self.fake.matching("gh", "pr", "list")}
        self.assertEqual(listed, {f"{OWNER}/{repo}" for repo in phone_runner.ALLOWED_REPOS})

    def test_sweep_backs_off_and_continues_after_an_error(self):
        def first_repo_error(args):
            if args[:3] != ["gh", "pr", "list"]:
                return False
            return f"{OWNER}/{phone_runner.ALLOWED_REPOS[0]}" in args

        self.fake.route(first_repo_error, Result(returncode=1, stderr="network down"))
        for repo in phone_runner.ALLOWED_REPOS[1:]:
            self.fake.route(
                lambda args, repo=repo: args[:3] == ["gh", "pr", "list"] and f"{OWNER}/{repo}" in args,
                json_result([]),
            )
        self.assertEqual(self.runner.sweep(), [])
        self.assertEqual(len(self.fake.matching("gh", "pr", "list")), 5)

    def test_lock_stops_a_second_copy(self):
        self.assertTrue(self.runner.acquire_lock())
        second = phone_runner.PhoneRunner(run=self.fake, home=self.home, sleep=lambda seconds: None)
        self.assertFalse(second.acquire_lock())
        self.runner.release_lock()
        self.assertTrue(second.acquire_lock())
        second.release_lock()

    def test_stale_lock_is_replaced(self):
        self.runner.lock_file.write_text("999999", encoding="utf-8")
        self.assertTrue(self.runner.acquire_lock())
        self.assertEqual(self.runner.lock_file.read_text(encoding="utf-8"), str(os.getpid()))

    def test_redact_hides_tokens_and_addresses(self):
        text = phone_runner._redact("ghp_abc123 10.1.2.3 github_pat_xyz")
        self.assertNotIn("ghp_abc123", text)
        self.assertNotIn("10.1.2.3", text)
        self.assertNotIn("github_pat_xyz", text)


if __name__ == "__main__":
    unittest.main()
