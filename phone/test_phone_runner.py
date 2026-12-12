import contextlib
import hashlib
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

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
        self.timeouts = []

    def route(self, predicate, result):
        self.routes.append((predicate, result))

    def __call__(self, args, cwd=None, input_text=None, timeout=None):
        args = list(args)
        self.calls.append((args, cwd))
        self.timeouts.append(timeout)
        for predicate, result in self.routes:
            if predicate(args):
                if isinstance(result, BaseException):
                    raise result
                if callable(result):
                    return result(args)
                return result
        return Result()

    def commands(self):
        return [args for args, _ in self.calls]

    def matching(self, *parts):
        return [args for args in self.commands() if all(part in args for part in parts)]


class BranchAwareRun(FakeRun):
    def __init__(self):
        super().__init__()
        self.branch = {}

    def __call__(self, args, cwd=None, input_text=None, timeout=None):
        args = list(args)
        self.calls.append((args, cwd))
        self.timeouts.append(timeout)
        key = str(cwd)
        if args[:2] == ["git", "checkout"]:
            if args[2] == "-B":
                self.branch[key] = args[3]
                return Result()
            if args[2] == "main":
                self.branch[key] = "main"
                return Result()
        if args[:3] == ["git", "merge", "--ff-only"] or args[:2] == ["git", "pull"]:
            if self.branch.get(key) != "main":
                return Result(returncode=1, stderr="not on main / no tracking branch")
            return Result()
        for predicate, result in self.routes:
            if predicate(args):
                if isinstance(result, BaseException):
                    raise result
                if callable(result):
                    return result(args)
                return result
        return Result()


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


def file_patch(path, old="old", new="new"):
    return (
        f"diff --git a/{path} b/{path}\n"
        "index 1111111..2222222 100644\n"
        f"--- a/{path}\n"
        f"+++ b/{path}\n"
        "@@ -1 +1 @@\n"
        f"-{old}\n"
        f"+{new}\n"
    )


def symlink_patch(path="link"):
    return (
        f"diff --git a/{path} b/{path}\n"
        "new file mode 120000\n"
        "index 0000000..1111111\n"
        "--- /dev/null\n"
        f"+++ b/{path}\n"
        "@@ -0,0 +1 @@\n"
        "+../target\n"
        "\\ No newline at end of file\n"
    )


APPLY_FIELDS = {
    "REPO": "deepseek-phone-bridge",
    "PATCH": "patches/bridge-37-send-button.patch",
    "BRANCH": "bridge-37-send-button",
    "TITLE": "Folder Agent: wait for DeepSeek's send button before tapping it (#37)",
}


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

    def route_apply_source(self, patch_text, sha="abc123"):
        self.fake.route(
            lambda args: args[:3] == ["git", "rev-parse", "origin/main"],
            Result(stdout=f"{sha}\n"),
        )
        self.fake.route(
            lambda args: args[:2] == ["git", "show"] and any(str(part).startswith("origin/main:") for part in args),
            Result(stdout=patch_text),
        )

    def route_pr_create(self, url="https://github.com/owner/repo/pull/42"):
        self.fake.route(lambda args: args[:3] == ["gh", "pr", "create"], Result(stdout=f"{url}\n"))
        return url

    def apply_fields(self, **overrides):
        fields = dict(APPLY_FIELDS)
        fields.update(overrides)
        return fields

    def pr_create_call(self):
        calls = self.fake.matching("gh", "pr", "create")
        self.assertEqual(len(calls), 1)
        return calls[0]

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

    def test_sync_updates_existing_repository(self):
        destination = self.home / "repos" / "apccs"
        (destination / ".git").mkdir(parents=True)
        result = self.runner.job_sync({"REPO": "apccs"})
        self.assertIn("pulled", result)
        self.assertEqual(self.fake.matching("git", "fetch", "origin"), [["git", "fetch", "origin"]])
        self.assertEqual(self.fake.matching("git", "checkout", "main"), [["git", "checkout", "main"]])
        self.assertEqual(
            self.fake.matching("git", "merge", "--ff-only", "origin/main"),
            [["git", "merge", "--ff-only", "origin/main"]],
        )
        self.assertEqual(self.fake.calls[-1][1], destination)

    def test_sync_recovers_when_clone_is_left_on_another_branch(self):
        destination = self.home / "repos" / "apccs"
        (destination / ".git").mkdir(parents=True)
        fake = BranchAwareRun()
        fake.branch[str(destination)] = "phone/leftover"
        runner = phone_runner.PhoneRunner(
            run=fake,
            home=self.home,
            sleep=lambda seconds: None,
            clock=lambda: 0,
            gh_retries=1,
            base_backoff=0,
        )
        result = runner.job_sync({"REPO": "apccs"})
        self.assertIn("pulled", result)
        self.assertEqual(fake.branch[str(destination)], "main")
        self.assertEqual(len(fake.matching("git", "fetch", "origin")), 1)
        self.assertEqual(len(fake.matching("git", "checkout", "main")), 1)
        self.assertEqual(len(fake.matching("git", "merge", "--ff-only", "origin/main")), 1)

    def test_two_apply_jobs_on_the_same_repository_both_succeed(self):
        destination = self.home / "repos" / "deepseek-phone-bridge"
        (destination / ".git").mkdir(parents=True)
        fake = BranchAwareRun()
        self.fake = fake
        self.route_apply_source(file_patch("bridge.py"))
        self.route_pr_create()
        runner = phone_runner.PhoneRunner(
            run=fake,
            home=self.home,
            sleep=lambda seconds: None,
            clock=lambda: 0,
            gh_retries=1,
            base_backoff=0,
        )
        first = runner.job_apply(self.apply_fields(BRANCH="first-change"))
        self.assertIn("Applied", first)
        self.assertEqual(fake.branch[str(destination)], "main")
        second = runner.job_apply(self.apply_fields(BRANCH="second-change"))
        self.assertIn("Applied", second)
        self.assertEqual(fake.branch[str(destination)], "main")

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

    def test_test_job_for_opencode_runs_the_fixed_three_commands(self):
        destination = self.home / "repos" / "Opencode-"
        (destination / ".git").mkdir(parents=True)
        result = self.runner.job_test({"REPO": "Opencode-"})
        self.assertIn("PASSED", result)
        scripts = self.fake.matching("sh", "-c")
        self.assertEqual(len(scripts), 1)
        script = scripts[0][-1]
        self.assertIn("python3 -m unittest discover -s research/library/tests", script)
        self.assertIn("python3 phone/crush/test_install_text.py", script)
        self.assertIn("python3 phone/test_phone_runner.py", script)
        self.assertEqual(self.fake.calls[-1][1], destination)

    def test_test_job_for_opencode_never_reads_the_issue_for_commands(self):
        destination = self.home / "repos" / "Opencode-"
        (destination / ".git").mkdir(parents=True)
        self.runner.job_test({"REPO": "Opencode-", "CMD": "rm -rf /", "ARGS": "boom"})
        script = self.fake.matching("sh", "-c")[0][-1]
        self.assertNotIn("rm -rf", script)
        self.assertNotIn("boom", script)

    def test_apply_rule_1_refuses_opencode_and_unknown_repositories(self):
        for repo in ("Opencode-", "someone-else/secret"):
            with self.subTest(repo=repo):
                result = self.runner.job_apply(self.apply_fields(REPO=repo))
                self.assertTrue(result.startswith("refused:"))
        self.assertEqual(self.fake.matching("git"), [])

    def test_apply_rule_2_reads_patch_from_origin_main(self):
        self.route_apply_source(file_patch("bridge.py"))
        self.route_pr_create()
        result = self.runner.job_apply(self.apply_fields())
        self.assertIn("Applied", result)
        self.assertEqual(
            len(self.fake.matching("git", "show", "origin/main:patches/bridge-37-send-button.patch")),
            1,
        )

    def test_apply_rule_2_refuses_bad_patch_paths(self):
        for patch in (
            "bridge.patch",
            "patches/../bridge.patch",
            "patches/bridge.txt",
            "/patches/bridge.patch",
            "patches/sub/../../bridge.patch",
        ):
            with self.subTest(patch=patch):
                result = self.runner.job_apply(self.apply_fields(PATCH=patch))
                self.assertTrue(result.startswith("refused:"))
        self.assertEqual(self.fake.matching("git"), [])

    def test_apply_rule_2_refuses_patch_missing_from_origin_main(self):
        self.fake.route(
            lambda args: args[:2] == ["git", "show"],
            Result(returncode=1, stderr="missing patch"),
        )
        result = self.runner.job_apply(self.apply_fields())
        self.assertTrue(result.startswith("refused:"))
        self.assertIn("could not read", result)
        self.assertEqual(self.fake.matching("git", "push"), [])
        self.assertEqual(self.fake.matching("gh", "pr", "create"), [])

    def test_apply_rule_3_refuses_github_outside_and_symlink_paths(self):
        cases = [
            (file_patch(".github/workflows/ci.yml"), ".github"),
            (file_patch("../escape.py"), "outside"),
            (symlink_patch("link"), "symlink"),
        ]
        for patch_text, expected in cases:
            with self.subTest(expected=expected):
                self.fake.routes = []
                self.route_apply_source(patch_text)
                result = self.runner.job_apply(self.apply_fields())
                self.assertTrue(result.startswith("refused:"))
                self.assertIn(expected, result)
        self.assertEqual(self.fake.matching("git", "push"), [])
        self.assertEqual(self.fake.matching("gh", "pr", "create"), [])

    def test_apply_rule_4_refuses_invalid_branch_names(self):
        for branch in ("bad branch", "bad.branch", "bad:branch", ""):
            with self.subTest(branch=branch):
                result = self.runner.job_apply(self.apply_fields(BRANCH=branch))
                self.assertTrue(result.startswith("refused:"))
        self.assertEqual(self.fake.matching("git"), [])

    def test_apply_rule_4_refuses_existing_remote_branch(self):
        self.route_apply_source(file_patch("bridge.py"))
        self.fake.route(
            lambda args: args[:3] == ["git", "ls-remote", "--heads"],
            Result(stdout="abc123\trefs/heads/phone/bridge-37-send-button\n"),
        )
        result = self.runner.job_apply(self.apply_fields())
        self.assertTrue(result.startswith("refused:"))
        self.assertIn("branch already exists", result)
        self.assertEqual(self.fake.matching("git", "push"), [])
        self.assertEqual(self.fake.matching("gh", "pr", "create"), [])

    def test_apply_rule_5_creates_branch_applies_patch_and_commits(self):
        self.route_apply_source(file_patch("bridge.py"), sha="deadbeef")
        self.route_pr_create()
        result = self.runner.job_apply(self.apply_fields())
        self.assertIn("Applied", result)
        checkout = self.fake.matching(
            "git", "checkout", "-B", "phone/bridge-37-send-button", "origin/main"
        )
        self.assertEqual(len(checkout), 1)
        check = self.fake.matching("git", "apply", "--check")
        index = self.fake.matching("git", "apply", "--index")
        commit = self.fake.matching("git", "commit", "-m", APPLY_FIELDS["TITLE"])
        self.assertEqual(len(check), 1)
        self.assertEqual(len(index), 1)
        self.assertEqual(len(commit), 1)
        commands = self.fake.commands()
        self.assertLess(commands.index(checkout[0]), commands.index(check[0]))
        self.assertLess(commands.index(check[0]), commands.index(index[0]))
        self.assertLess(commands.index(index[0]), commands.index(commit[0]))

    def test_apply_rule_6_runs_tests_and_includes_last_40_lines(self):
        self.route_apply_source(file_patch("bridge.py"))
        output = "\n".join(f"line {number}" for number in range(100))
        self.fake.route(cmd("python3", "tools/run_all_tests.py"), Result(stdout=output))
        self.route_pr_create()
        result = self.runner.job_apply(self.apply_fields(REPO="apccs"))
        self.assertIn("Applied", result)
        self.assertEqual(len(self.fake.matching("python3", "tools/run_all_tests.py")), 1)
        args = self.pr_create_call()
        body = args[args.index("--body") + 1]
        self.assertIn("Tests: PASSED", body)
        self.assertIn("line 99", body)
        self.assertNotIn("line 59", body)

    def test_apply_rule_6_test_failure_still_opens_pr_with_top_line(self):
        self.route_apply_source(file_patch("bridge.py"))
        self.fake.route(
            cmd("python3", "tools/run_all_tests.py"),
            Result(returncode=1, stdout="boom\n"),
        )
        self.route_pr_create()
        result = self.runner.job_apply(self.apply_fields(REPO="uclrcde"))
        self.assertIn("Applied", result)
        args = self.pr_create_call()
        body = args[args.index("--body") + 1]
        self.assertTrue(body.startswith("Tests failed"))
        self.assertIn("boom", body)

    def test_apply_rule_6_skips_tests_for_repositories_without_a_command(self):
        self.route_apply_source(file_patch("bridge.py"))
        self.route_pr_create()
        self.runner.job_apply(self.apply_fields())
        self.assertEqual(self.fake.matching("python3"), [])
        args = self.pr_create_call()
        body = args[args.index("--body") + 1]
        self.assertNotIn("Tests:", body)
        self.assertIn("The patch was written by OpenCode.", body)

    def test_apply_rule_7_pushes_only_the_new_branch_without_force(self):
        self.route_apply_source(file_patch("bridge.py"))
        self.route_pr_create()
        self.runner.job_apply(self.apply_fields())
        pushes = self.fake.matching("git", "push")
        self.assertEqual(pushes, [["git", "push", "origin", "phone/bridge-37-send-button"]])
        self.assertNotIn("--force", pushes[0])
        self.assertNotIn("-f", pushes[0])
        self.assertNotIn("main", pushes[0])

    def test_apply_rule_7_opens_normal_pull_request_with_required_body(self):
        self.route_apply_source(file_patch("bridge.py"), sha="deadbeef")
        url = self.route_pr_create("https://example.test/pr/42")
        result = self.runner.job_apply(self.apply_fields())
        args = self.pr_create_call()
        self.assertIn(f"{OWNER}/deepseek-phone-bridge", args)
        self.assertEqual(args[args.index("--base") + 1], "main")
        self.assertEqual(args[args.index("--head") + 1], "phone/bridge-37-send-button")
        self.assertEqual(args[args.index("--title") + 1], APPLY_FIELDS["TITLE"])
        self.assertNotIn("--draft", args)
        body = args[args.index("--body") + 1]
        self.assertIn(
            "Applied by the phone runner from Opencode-/patches/bridge-37-send-button.patch "
            "at commit deadbeef. The patch was written by OpenCode.",
            body,
        )
        self.assertIn(url, result)

    def test_apply_rule_8_comments_pr_link_and_closes_the_issue(self):
        self.route_apply_source(file_patch("bridge.py"))
        url = self.route_pr_create("https://example.test/pr/42")
        issue = {
            "number": 21,
            "body": (
                "JOB: apply\n"
                "REPO: deepseek-phone-bridge\n"
                "PATCH: patches/bridge-37-send-button.patch\n"
                "BRANCH: bridge-37-send-button\n"
                "TITLE: A title\n"
            ),
        }
        result = self.runner.process_job(issue)
        self.assertIn(url, result)
        comments = self.fake.matching("gh", "issue", "comment", "21")
        self.assertEqual(len(comments), 1)
        self.assertIn(url, comments[0][comments[0].index("--body") + 1])
        self.assertEqual(len(self.fake.matching("gh", "issue", "close", "21")), 1)

    def test_apply_refusal_comments_the_reason_and_changes_nothing(self):
        self.route_apply_source(file_patch(".github/workflows/ci.yml"))
        issue = {
            "number": 22,
            "body": (
                "JOB: apply\n"
                "REPO: deepseek-phone-bridge\n"
                "PATCH: patches/bridge-37-send-button.patch\n"
                "BRANCH: bridge-37-send-button\n"
                "TITLE: A title\n"
            ),
        }
        result = self.runner.process_job(issue)
        self.assertTrue(result.startswith("refused:"))
        comments = self.fake.matching("gh", "issue", "comment", "22")
        self.assertEqual(len(comments), 1)
        self.assertIn(".github", comments[0][comments[0].index("--body") + 1])
        self.assertEqual(self.fake.matching("git", "push"), [])
        self.assertEqual(self.fake.matching("gh", "pr", "create"), [])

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

    def test_merge_state_unknown_is_reread_until_known(self):
        self.route_stop_checks()
        responses = [
            passing_pr(mergeable="UNKNOWN", mergeStateStatus="UNKNOWN"),
            passing_pr(mergeable="UNKNOWN", mergeStateStatus="UNKNOWN"),
            passing_pr(),
        ]
        seen = {"count": 0}

        def view(_args):
            index = min(seen["count"], len(responses) - 1)
            seen["count"] += 1
            return json_result(responses[index])

        self.fake.route(
            lambda args: args[:3] == ["gh", "pr", "view"]
            and "7" in args
            and f"{OWNER}/apccs" in args,
            view,
        )
        delays = []
        self.runner.sleep = delays.append
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertTrue(ok, reason)
        self.assertEqual(delays, [5, 5])
        self.assertEqual(seen["count"], 3)

    def test_mergeable_unknown_is_also_reread(self):
        self.route_stop_checks()
        responses = [
            passing_pr(mergeable="UNKNOWN", mergeStateStatus="CLEAN"),
            passing_pr(),
        ]
        seen = {"count": 0}

        def view(_args):
            index = min(seen["count"], len(responses) - 1)
            seen["count"] += 1
            return json_result(responses[index])

        self.fake.route(
            lambda args: args[:3] == ["gh", "pr", "view"]
            and "7" in args
            and f"{OWNER}/apccs" in args,
            view,
        )
        delays = []
        self.runner.sleep = delays.append
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertTrue(ok, reason)
        self.assertEqual(delays, [5])
        self.assertEqual(seen["count"], 2)

    def test_merge_state_unknown_gives_up_after_three_retries(self):
        self.route_stop_checks()
        self.route_pr_view(
            "apccs",
            7,
            passing_pr(mergeable="UNKNOWN", mergeStateStatus="UNKNOWN"),
        )
        delays = []
        self.runner.sleep = delays.append
        ok, reason = self.runner.check_merge_rules("apccs", 7)
        self.assertFalse(ok)
        self.assertIn("merge", reason)
        self.assertEqual(delays, [5, 5, 5])
        self.assertEqual(len(self.fake.matching("gh", "pr", "view", "7")), 4)

    def test_sweep_merges_pull_requests_oldest_first(self):
        for repo in phone_runner.ALLOWED_REPOS:
            numbers = [9, 3] if repo == "apccs" else []
            self.fake.route(
                lambda args, repo=repo, numbers=numbers: args[:3] == ["gh", "pr", "list"]
                and f"{OWNER}/{repo}" in args,
                json_result([{"number": number} for number in numbers]),
            )
        self.route_stop_checks()
        self.route_pr_view("apccs", 3, passing_pr(number=3))
        self.route_pr_view("apccs", 9, passing_pr(number=9))
        merged = self.runner.sweep()
        self.assertEqual(merged, [("apccs", 3), ("apccs", 9)])
        merge_numbers = [args[3] for args in self.fake.matching("gh", "pr", "merge")]
        self.assertEqual(merge_numbers, ["3", "9"])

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

    def test_sweep_pulls_the_opencode_checkout_before_merges(self):
        destination = self.home / "repos" / "Opencode-"
        (destination / ".git").mkdir(parents=True)
        self.route_stop_checks()
        self.runner.sweep()
        commands = self.fake.commands()
        self.assertIn(["git", "fetch", "origin"], commands)
        fetch_index = commands.index(["git", "fetch", "origin"])
        pr_index = next(
            index
            for index, args in enumerate(commands)
            if args[:3] == ["gh", "pr", "list"]
        )
        self.assertLess(fetch_index, pr_index)

    def test_sweep_logs_a_failed_pull_and_still_merges(self):
        destination = self.home / "repos" / "Opencode-"
        (destination / ".git").mkdir(parents=True)
        self.fake.route(
            cmd("git", "fetch", "origin"),
            Result(returncode=1, stderr="network down"),
        )
        for repo in phone_runner.ALLOWED_REPOS:
            numbers = [7] if repo == "apccs" else []
            self.fake.route(
                lambda args, repo=repo, numbers=numbers: args[:3] == ["gh", "pr", "list"]
                and f"{OWNER}/{repo}" in args,
                json_result([{"number": number} for number in numbers]),
            )
        self.route_stop_checks()
        self.route_pr_view("apccs", 7, passing_pr())
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            merged = self.runner.sweep()
        self.assertIn(("apccs", 7), merged)
        self.assertIn("could not pull Opencode-", stream.getvalue())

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


CARD_FILES = [
    {"path": "research/library/cards/2611.00001.md"},
    {"path": "research/library/status.csv"},
]

PAPERS = (
    "2611.00001\nA paper\nAn abstract.\n"
    "\n"
    "2611.00002\nAnother paper\nAnother abstract.\n"
)


class CardLaneTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.fake = FakeRun()
        self.fixed_now = phone_runner._parse_time("2026-12-03T12:00:00Z")
        self.runner = phone_runner.PhoneRunner(
            run=self.fake,
            home=self.home,
            sleep=lambda seconds: None,
            clock=lambda: 0,
            now=lambda: self.fixed_now,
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
            json_result(data) if not callable(data) else data,
        )

    def route_issue_list(self, state, issues):
        self.fake.route(
            lambda args, state=state: args[:3] == ["gh", "issue", "list"]
            and args[args.index("--state") + 1] == state,
            json_result(issues),
        )

    def route_issue_view(self, number, data):
        self.fake.route(
            lambda args: args[:3] == ["gh", "issue", "view"]
            and str(number) in args,
            json_result(data) if not callable(data) else data,
        )

    def route_issue_create(self, url):
        self.fake.route(
            lambda args: args[:3] == ["gh", "issue", "create"],
            Result(stdout=url + "\n"),
        )

    def route_runs(self, in_progress=(), queued=()):
        self.fake.route(
            lambda args: args[:3] == ["gh", "run", "list"] and "in_progress" in args,
            json_result(list(in_progress)),
        )
        self.fake.route(
            lambda args: args[:3] == ["gh", "run", "list"] and "queued" in args,
            json_result(list(queued)),
        )

    def prepare_card_batch(self):
        destination = self.make_repo()
        task_path = destination / phone_runner.CARD_BATCH_TASK_PATH
        task_path.parent.mkdir(parents=True, exist_ok=True)
        task_path.write_text("Fixed task body.\n", encoding="utf-8")
        self.route_issue_list("open", [])
        self.route_issue_list("all", [self.auto_issue(created="2026-12-03T11:59:00Z")])
        self.fake.route(
            cmd("python3", "research/library/tools/next_batch.py"),
            Result(stdout="2611.00001\nA paper\nAn abstract.\n"),
        )
        self.route_issue_create("https://github.com/%s/Opencode-/issues/77" % OWNER)
        return destination

    def prepare_idle_card_lane(self, papers=PAPERS, open_issues=(), in_progress=(), history=()):
        destination = self.make_repo()
        task_path = destination / phone_runner.CARD_BATCH_TASK_PATH
        task_path.parent.mkdir(parents=True, exist_ok=True)
        task_path.write_text("Fixed task body.\n", encoding="utf-8")
        self.route_stop_checks()
        self.route_issue_list("open", list(open_issues))
        self.route_issue_list("all", list(history))
        for issue in open_issues:
            self.route_issue_view(
                issue["number"],
                {"createdAt": issue["createdAt"], "comments": []},
            )
        self.route_runs(in_progress=in_progress)
        self.fake.route(
            cmd("python3", "research/library/tools/next_batch.py"),
            Result(stdout=papers),
        )
        self.route_issue_create("https://github.com/%s/Opencode-/issues/77" % OWNER)
        return destination

    def sweep_log(self):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.runner.sweep()
        return stream.getvalue()

    def start_batch(self):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            title = self.runner.start_next_card_batch()
        return title, stream.getvalue()

    def make_repo(self, repo="Opencode-"):
        destination = self.home / "repos" / repo
        (destination / ".git").mkdir(parents=True)
        return destination

    def card_pr(self, number=5, **overrides):
        data = passing_pr(
            repo="Opencode-",
            number=number,
            headRefName="opencode/cards",
            comments=[],
            body="Card pull request\n\nCloses #60",
            files=CARD_FILES,
        )
        data.update(overrides)
        return data

    def auto_issue(self, number=60, created="2026-12-03T09:00:00Z"):
        return {
            "number": number,
            "title": phone_runner.CARD_BATCH_TITLE_PREFIX
            + "2026-12-03-1 (25 papers)",
            "createdAt": created,
        }

    def test_card_only_detection(self):
        self.assertTrue(phone_runner.PhoneRunner._is_card_only_files(CARD_FILES))
        self.assertFalse(
            phone_runner.PhoneRunner._is_card_only_files(
                [{"path": "research/library/status.csv"}]
            )
        )
        self.assertFalse(
            phone_runner.PhoneRunner._is_card_only_files(
                CARD_FILES + [{"path": "README.md"}]
            )
        )
        self.assertFalse(phone_runner.PhoneRunner._is_card_only_files([]))

    def test_card_merge_rules_skip_ready_and_review(self):
        self.route_stop_checks()
        self.route_pr_view(
            "Opencode-",
            5,
            self.card_pr(body="Generated with [Claude Code]"),
        )
        ok, reason = self.runner.check_merge_rules("Opencode-", 5, card=True)
        self.assertTrue(ok, reason)

        self.fake.routes = []
        self.route_stop_checks()
        self.route_pr_view(
            "Opencode-", 5, self.card_pr(labels=[{"name": "hold"}])
        )
        ok, reason = self.runner.check_merge_rules("Opencode-", 5, card=True)
        self.assertFalse(ok)
        self.assertIn("blocked label", reason)

    def test_process_card_pull_request_checks_out_runs_and_merges(self):
        self.make_repo()
        self.route_pr_view("Opencode-", 5, self.card_pr())
        self.fake.route(cmd("python3", "research/library/tools/check_cards.py"), Result())
        merged, _pr = self.runner.process_card_pull_request("Opencode-", 5)
        self.assertTrue(merged)
        self.assertEqual(
            len(self.fake.matching("python3", "research/library/tools/check_cards.py")),
            1,
        )
        checkout_branch = self.fake.matching(
            "git", "checkout", "-B", "opencode/cards", "origin/opencode/cards"
        )
        checkouts = self.fake.matching("git", "checkout", "main")
        self.assertEqual(len(checkout_branch), 1)
        self.assertGreaterEqual(len(checkouts), 1)
        check = self.fake.matching(
            "python3", "research/library/tools/check_cards.py"
        )[0]
        self.assertLess(
            self.fake.commands().index(checkout_branch[0]),
            self.fake.commands().index(check),
        )
        commands = self.fake.commands()
        last_checkout = len(commands) - 1 - commands[::-1].index(checkouts[-1])
        self.assertLess(commands.index(check), last_checkout)
        bodies = [
            args[args.index("--body") + 1]
            for args in self.fake.matching("gh", "pr", "comment", "5")
        ]
        self.assertIn(phone_runner.CARD_CHECK_PASS, bodies)
        self.assertEqual(len(self.fake.matching("gh", "pr", "merge", "5", "--merge")), 1)

    def test_process_card_pull_request_comments_failure_once(self):
        self.make_repo()
        pr = self.card_pr()
        self.route_pr_view("Opencode-", 5, lambda _args: json_result(pr))
        self.fake.route(
            cmd("python3", "research/library/tools/check_cards.py"),
            Result(returncode=1, stdout="card 2611.00001: missing heading: Claim\n"),
        )
        merged, _pr = self.runner.process_card_pull_request("Opencode-", 5)
        self.assertFalse(merged)
        comments = self.fake.matching("gh", "pr", "comment", "5")
        self.assertEqual(len(comments), 1)
        body = comments[0][comments[0].index("--body") + 1]
        self.assertEqual(body, "card 2611.00001: missing heading: Claim")
        self.assertEqual(self.fake.matching("gh", "pr", "merge", "5"), [])

        pr["comments"] = [{"body": body, "author": {"login": OWNER}}]
        merged, _pr = self.runner.process_card_pull_request("Opencode-", 5)
        self.assertFalse(merged)
        self.assertEqual(len(self.fake.matching("gh", "pr", "comment", "5")), 1)

    def test_sweep_merges_card_pr_and_starts_the_next_batch(self):
        self.make_repo()
        for repo in phone_runner.ALLOWED_REPOS:
            prs = [{"number": 5, "files": CARD_FILES}] if repo == "Opencode-" else []
            self.fake.route(
                lambda args, repo=repo, prs=prs: args[:3] == ["gh", "pr", "list"]
                and f"{OWNER}/{repo}" in args,
                json_result(prs),
            )
        self.route_stop_checks()
        self.route_pr_view("Opencode-", 5, self.card_pr())
        self.fake.route(cmd("python3", "research/library/tools/check_cards.py"), Result())
        self.route_issue_list("open", [])
        after = []
        self.runner.after_card_merge = lambda pr: after.append(pr)
        merged = self.runner.sweep()
        self.assertEqual(merged, [("Opencode-", 5)])
        self.assertEqual(len(after), 1)

    def test_start_next_card_batch_creates_issue_and_comments(self):
        destination = self.make_repo()
        task_path = destination / phone_runner.CARD_BATCH_TASK_PATH
        task_path.parent.mkdir(parents=True, exist_ok=True)
        task_path.write_text("Fixed task body.\n", encoding="utf-8")
        self.route_issue_list("open", [])
        self.route_issue_list("all", [])
        self.fake.route(
            cmd("python3", "research/library/tools/next_batch.py"),
            Result(stdout="2611.00001\nA paper\nAn abstract.\n"),
        )
        url = "https://github.com/%s/Opencode-/issues/77" % OWNER
        self.route_issue_create(url)
        title = self.runner.start_next_card_batch()
        self.assertEqual(
            title,
            "Library: abstract cards, batch auto-2026-12-03-1 (25 papers)",
        )
        creates = self.fake.matching("gh", "issue", "create")
        self.assertEqual(len(creates), 1)
        args = creates[0]
        self.assertEqual(args[args.index("--title") + 1], title)
        self.assertEqual(args[args.index("--body") + 1], "Fixed task body.\n")
        comments = self.fake.matching("gh", "issue", "comment", "77")
        self.assertEqual(len(comments), 1)
        self.assertIn(
            phone_runner.CARD_PROMPT,
            comments[0][comments[0].index("--body") + 1],
        )

    def test_start_next_card_batch_stops_when_no_papers_or_open_issue(self):
        self.make_repo()
        self.route_issue_list("open", [])
        self.route_issue_list("all", [])
        self.fake.route(
            cmd("python3", "research/library/tools/next_batch.py"),
            Result(stdout=""),
        )
        self.assertIsNone(self.runner.start_next_card_batch())
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])

        self.fake.routes = []
        self.route_issue_list("open", [self.auto_issue()])
        self.assertIsNone(self.runner.start_next_card_batch())
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])

    def test_start_next_card_batch_respects_the_daily_limit(self):
        self.make_repo()
        self.route_issue_list("open", [])
        self.route_issue_list(
            "all",
            [self.auto_issue(number=100 + index) for index in range(40)],
        )
        self.assertIsNone(self.runner.start_next_card_batch())
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])

    def test_start_next_card_batch_skips_while_a_run_is_in_progress(self):
        self.prepare_card_batch()
        self.route_runs(in_progress=[{"databaseId": 123}])
        title, log = self.start_batch()
        self.assertIsNone(title)
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])
        self.assertIn("card lane", log)
        self.assertIn("run", log)

    def test_start_next_card_batch_skips_while_a_run_is_queued(self):
        self.prepare_card_batch()
        self.route_runs(queued=[{"databaseId": 456}])
        title, log = self.start_batch()
        self.assertIsNone(title)
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])
        self.assertIn("card lane", log)

    def test_start_next_card_batch_skips_when_the_run_list_fails(self):
        self.prepare_card_batch()
        self.fake.route(
            lambda args: args[:3] == ["gh", "run", "list"],
            Result(returncode=1, stderr="network down"),
        )
        title, _log = self.start_batch()
        self.assertIsNone(title)
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])

    def test_start_next_card_batch_opens_the_batch_when_no_run_is_going(self):
        self.prepare_card_batch()
        self.route_runs()
        title, _log = self.start_batch()
        self.assertEqual(
            title,
            "Library: abstract cards, batch auto-2026-12-03-2 (25 papers)",
        )
        creates = self.fake.matching("gh", "issue", "create")
        self.assertEqual(len(creates), 1)
        args = creates[0]
        self.assertEqual(args[args.index("--title") + 1], title)

    def test_start_next_card_batch_checks_the_opencode_workflow_runs(self):
        self.prepare_card_batch()
        self.route_runs()
        self.start_batch()
        calls = self.fake.matching("gh", "run", "list")
        self.assertEqual(len(calls), 2)
        for args in calls:
            self.assertIn(f"{OWNER}/Opencode-", args)
            self.assertIn("opencode.yml", args)
            self.assertIn("databaseId", args)
        self.assertEqual({args[args.index("--status") + 1] for args in calls},
                         {"queued", "in_progress"})

    def test_card_batch_retry_survives_a_github_error(self):
        self.runner._card_batch_pending = True
        self.fake.route(
            contains("--search", "STOP in:title"),
            Result(returncode=1, stderr="network down"),
        )
        title = self.runner._retry_card_batch()
        self.assertIsNone(title)
        self.assertTrue(self.runner._card_batch_pending)

    def test_sweep_opens_the_next_batch_on_a_later_sweep(self):
        destination = self.make_repo()
        task_path = destination / phone_runner.CARD_BATCH_TASK_PATH
        task_path.parent.mkdir(parents=True, exist_ok=True)
        task_path.write_text("Fixed task body.\n", encoding="utf-8")
        open_issues = []
        self.fake.route(
            lambda args: args[:3] == ["gh", "issue", "list"]
            and args[args.index("--state") + 1] == "open",
            lambda _args: json_result(open_issues),
        )
        self.fake.route(
            lambda args: args[:3] == ["gh", "issue", "view"],
            json_result({"createdAt": "2026-12-03T12:00:00Z", "comments": []}),
        )
        self.route_issue_list("all", [self.auto_issue(created="2026-12-03T11:59:00Z")])
        self.fake.route(
            cmd("python3", "research/library/tools/next_batch.py"),
            Result(stdout="2611.00001\nA paper\nAn abstract.\n"),
        )

        def create_issue(_args):
            open_issues.append(self.auto_issue(number=60))
            return Result(stdout="https://github.com/%s/Opencode-/issues/77\n" % OWNER)

        self.fake.route(
            lambda args: args[:3] == ["gh", "issue", "create"],
            create_issue,
        )
        runs = {"in_progress": [{"databaseId": 123}]}
        self.fake.route(
            lambda args: args[:3] == ["gh", "run", "list"] and "in_progress" in args,
            lambda _args: json_result(runs["in_progress"]),
        )
        self.fake.route(
            lambda args: args[:3] == ["gh", "run", "list"] and "queued" in args,
            json_result([]),
        )
        pull_requests = {"Opencode-": [{"number": 5, "files": CARD_FILES}]}
        for repo in phone_runner.ALLOWED_REPOS:
            self.fake.route(
                lambda args, repo=repo: args[:3] == ["gh", "pr", "list"]
                and f"{OWNER}/{repo}" in args,
                lambda _args, repo=repo: json_result(pull_requests.get(repo, [])),
            )
        self.route_stop_checks()
        self.route_pr_view("Opencode-", 5, self.card_pr())
        self.fake.route(cmd("python3", "research/library/tools/check_cards.py"), Result())
        self.runner.sweep()
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])
        pull_requests["Opencode-"] = []
        runs["in_progress"] = []
        self.runner.sweep()
        creates = self.fake.matching("gh", "issue", "create")
        self.assertEqual(len(creates), 1)
        args = creates[0]
        self.assertEqual(
            args[args.index("--title") + 1],
            "Library: abstract cards, batch auto-2026-12-03-2 (25 papers)",
        )

    def test_sweep_starts_the_card_lane_when_papers_are_waiting(self):
        self.prepare_idle_card_lane()
        log = self.sweep_log()
        creates = self.fake.matching("gh", "issue", "create")
        self.assertEqual(len(creates), 1)
        args = creates[0]
        self.assertEqual(
            args[args.index("--title") + 1],
            "Library: abstract cards, batch auto-2026-12-03-1 (25 papers)",
        )
        self.assertIn("card lane: restarted, 2 unread waiting", log)

    def test_sweep_does_not_start_a_card_batch_when_one_is_open(self):
        self.prepare_idle_card_lane(
            open_issues=[self.auto_issue(created="2026-12-03T12:00:00Z")]
        )
        log = self.sweep_log()
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])
        self.assertNotIn("card lane: restarted", log)

    def test_sweep_does_not_start_a_card_batch_when_stopped(self):
        self.prepare_idle_card_lane()
        self.runner.stop_file.write_text("stop", encoding="utf-8")
        log = self.sweep_log()
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])
        self.assertNotIn("card lane: restarted", log)

        self.runner.stop_file.unlink()
        self.fake.routes = []
        self.fake.route(
            contains("--search", "STOP in:title"),
            json_result([{"title": "STOP everything"}]),
        )
        log = self.sweep_log()
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])
        self.assertNotIn("card lane: restarted", log)

    def test_sweep_does_not_start_a_card_batch_while_a_run_is_going(self):
        self.prepare_idle_card_lane(
            in_progress=[{"databaseId": 123}],
            history=[self.auto_issue(created="2026-12-03T11:59:00Z")],
        )
        log = self.sweep_log()
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])
        self.assertNotIn("card lane: restarted", log)

    def test_sweep_does_not_start_a_card_batch_when_no_papers_wait(self):
        self.prepare_idle_card_lane(papers="")
        log = self.sweep_log()
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])
        self.assertNotIn("card lane: restarted", log)

    def test_check_card_lane_retries_then_stalls_once(self):
        self.route_issue_list("open", [self.auto_issue()])
        self.fake.route(
            lambda args: args[:3] == ["gh", "pr", "list"]
            and f"{OWNER}/Opencode-" in args,
            json_result([]),
        )
        comments = []
        self.route_issue_view(
            60,
            lambda _args: json_result(
                {"createdAt": "2026-12-03T09:00:00Z", "comments": list(comments)}
            ),
        )
        self.assertEqual(self.runner.check_card_lane(), [("retry", 60)])
        comments.append(
            {
                "body": phone_runner.CARD_PROMPT_RETRY,
                "createdAt": "2026-12-03T09:30:00Z",
            }
        )
        self.assertEqual(self.runner.check_card_lane(), [("stalled", 60)])
        comments.append(
            {"body": phone_runner.CARD_STALLED, "createdAt": "2026-12-03T11:00:00Z"}
        )
        self.assertEqual(self.runner.check_card_lane(), [])
        bodies = [
            args[args.index("--body") + 1]
            for args in self.fake.matching("gh", "issue", "comment", "60")
        ]
        self.assertEqual(
            bodies, [phone_runner.CARD_PROMPT_RETRY, phone_runner.CARD_STALLED]
        )

    def test_sweep_replaces_stale_issue_even_with_unrelated_run(self):
        issue = self.auto_issue(created="2026-12-03T08:59:00Z")
        open_issues = [issue]
        self.fake.route(
            lambda args: args[:3] == ["gh", "issue", "list"] and "--state" in args
            and args[args.index("--state") + 1] == "open" and "--label" not in args,
            lambda _args: json_result(open_issues),
        )
        self.route_issue_view(60, {"comments": [{"body": phone_runner.CARD_STALLED}]})
        self.prepare_idle_card_lane(
            history=[issue],
            in_progress=[{"databaseId": 123, "displayTitle": "Public research sweep"}],
        )

        def close(_args):
            open_issues.clear()
            return Result()

        self.fake.route(cmd("gh", "issue", "close", "60"), close)
        self.sweep_log()
        closes = self.fake.matching("gh", "issue", "close", "60")
        self.assertEqual(len(closes), 1)
        self.assertEqual(closes[0][closes[0].index("--comment") + 1], phone_runner.CARD_REPLACED)
        creates = self.fake.matching("gh", "issue", "create")
        self.assertEqual(len(creates), 1)
        self.assertLess(self.fake.commands().index(closes[0]), self.fake.commands().index(creates[0]))

    def test_check_card_lane_keeps_stale_issue_with_card_work_in_flight(self):
        issue = self.auto_issue(created="2026-12-03T08:59:00Z")
        self.route_issue_list("open", [issue])
        self.route_issue_view(60, {"comments": []})
        self.route_runs(queued=[{"databaseId": 123, "displayTitle": issue["title"]}])
        self.assertEqual(self.runner.check_card_lane(), [])
        self.assertEqual(self.fake.matching("gh", "issue", "close"), [])

    def test_check_card_lane_keeps_stale_issue_with_linked_pr(self):
        issue = self.auto_issue(created="2026-12-03T08:59:00Z")
        self.route_issue_list("open", [issue])
        self.route_issue_view(60, {"comments": []})
        self.fake.route(
            cmd("gh", "pr", "list"),
            json_result([{"number": 88, "closingIssuesReferences": [{"number": 60}]}]),
        )
        self.assertEqual(self.runner.check_card_lane(), [])
        self.assertEqual(self.fake.matching("gh", "issue", "close"), [])

    def test_card_prompts_allow_public_gemini_fallback(self):
        self.assertTrue(phone_runner.CARD_PROMPT.endswith(" /gemini-public"))
        self.assertTrue(phone_runner.CARD_PROMPT_RETRY.endswith(" /gemini-public"))

    def test_after_card_merge_closes_the_issue_then_starts_the_next(self):
        self.route_issue_list("open", [self.auto_issue()])
        started = []
        self.runner.start_next_card_batch = lambda: started.append(True)
        self.runner.after_card_merge({"body": "Closes #60"})
        closes = self.fake.matching("gh", "issue", "close", "60")
        self.assertEqual(len(closes), 1)
        self.assertIn(f"{OWNER}/Opencode-", closes[0])
        self.assertEqual(started, [True])


class LegalMatcherTest(unittest.TestCase):
    def test_title_and_body(self):
        self.assertTrue(phone_runner.is_legal(title="Build a PIPEDA citator"))
        self.assertTrue(phone_runner.is_legal(body="Summarize a fictional self-represented plaintiff's case."))
        self.assertTrue(phone_runner.is_legal(title="Caselaw prototype"))

    def test_changed_paths(self):
        for path in (
            "uclrcde/README.md",
            "docs/legal.md",
            "research/prototypes/caselaw_v0/engine.py",
            "research/prototypes/certification/check.py",
        ):
            with self.subTest(path=path):
                self.assertTrue(phone_runner.is_legal(paths=[path]))

    def test_nonlegal(self):
        self.assertFalse(phone_runner.is_legal("Update the parser", "Add a regression test", ["phone/test_parser.py"]))

    def test_hold_label_and_trigger_comment(self):
        self.assertTrue(phone_runner.is_legal(labels=[{"name": "hold-legal"}]))
        self.assertTrue(phone_runner.is_legal(comments=["/oc Research Canadian tribunals"]))


class QueueDispatchTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.fake = FakeRun()
        self.fixed_now = phone_runner._parse_time("2026-12-06T12:00:00Z")
        self.runner = phone_runner.PhoneRunner(
            run=self.fake,
            home=self.home,
            sleep=lambda seconds: None,
            clock=lambda: 0,
            now=lambda: self.fixed_now,
            gh_retries=1,
            base_backoff=0,
        )

    def tearDown(self):
        self.temp.cleanup()

    def route_stop_checks(self):
        self.fake.route(contains("--search", "STOP in:title"), json_result([]))

    def route_queue(self, issues):
        self.fake.route(
            lambda args: args[:3] == ["gh", "issue", "list"]
            and "--label" in args
            and "oc-queue" in args,
            json_result(list(issues)),
        )

    def route_events(self, number, events):
        self.fake.route(
            lambda args, number=number: args[:2] == ["gh", "api"]
            and f"/issues/{number}/events" in args[2],
            json_result(list(events)),
        )

    def route_runs(self, in_progress=(), queued=()):
        self.fake.route(
            lambda args: args[:3] == ["gh", "run", "list"] and "in_progress" in args,
            json_result(list(in_progress)),
        )
        self.fake.route(
            lambda args: args[:3] == ["gh", "run", "list"] and "queued" in args,
            json_result(list(queued)),
        )

    def route_other_issue_lists(self):
        self.fake.route(
            lambda args: args[:3] == ["gh", "issue", "list"],
            json_result([]),
        )

    def route_pr_lists(self):
        for repo in phone_runner.ALLOWED_REPOS:
            self.fake.route(
                lambda args, repo=repo: args[:3] == ["gh", "pr", "list"]
                and f"{OWNER}/{repo}" in args,
                json_result([]),
            )

    def owner_labeled(self, number, actor=OWNER):
        return {
            "event": "labeled",
            "label": {"name": "oc-queue"},
            "actor": {"login": actor},
        }

    def queue_issue(self, number, title=None, position=None):
        body = "A queued issue."
        if position is not None:
            body = f"Queue position: {position}\n{body}"
        return {
            "number": number,
            "title": title or f"Queued issue {number}",
            "body": body,
            "author": {"login": OWNER},
            "labels": [{"name": "oc-queue"}],
        }

    def comment_bodies(self, number):
        return [
            args[args.index("--body") + 1]
            for args in self.fake.matching("gh", "issue", "comment", str(number))
        ]

    def make_repo(self):
        destination = self.home / "repos" / "Opencode-"
        (destination / ".git").mkdir(parents=True)
        return destination

    def test_queue_dispatch_order_uses_queue_position(self):
        self.route_queue(
            [
                self.queue_issue(10, position=2),
                self.queue_issue(11, position=1),
                self.queue_issue(12),
            ]
        )
        for number in (10, 11, 12):
            self.route_events(number, [self.owner_labeled(number)])
        queued = self.runner.list_queued_jobs()
        self.assertEqual([item["number"] for item in queued], [11, 10, 12])

    def test_priority_queue_dispatches_oldest_priority_issue_first(self):
        older_priority = self.queue_issue(11, position=4)
        newer_priority = self.queue_issue(12, position=1)
        for issue in (older_priority, newer_priority):
            issue["labels"].append({"name": "oc-priority"})
        self.route_queue([newer_priority, self.queue_issue(10), older_priority])
        for number in (10, 11, 12):
            self.route_events(number, [self.owner_labeled(number)])
        self.route_runs()

        queued = self.runner.list_queued_jobs()
        self.assertEqual([item["number"] for item in queued], [11, 12, 10])
        self.assertEqual(self.runner.dispatch_next_queued_job()["number"], 11)

    def test_queue_dispatch_takes_the_first_item_and_relabels_it(self):
        self.route_queue(
            [self.queue_issue(10, position=2), self.queue_issue(11, position=1)]
        )
        for number in (10, 11):
            self.route_events(number, [self.owner_labeled(number)])
        self.route_runs()
        dispatched = self.runner.dispatch_next_queued_job()
        self.assertEqual(dispatched["number"], 11)
        self.assertEqual(self.comment_bodies(11), [phone_runner.QUEUE_PROMPT])
        self.assertEqual(self.comment_bodies(10), [])
        edits = self.fake.matching("gh", "issue", "edit", "11")
        self.assertEqual(len(edits), 1)
        args = edits[0]
        self.assertIn("--remove-label", args)
        self.assertIn("oc-queue", args)
        self.assertIn("--add-label", args)
        self.assertIn("oc-started", args)

    def test_queue_ignores_a_label_added_by_someone_else(self):
        self.route_queue([self.queue_issue(10)])
        self.route_events(10, [self.owner_labeled(10, actor="someone-else")])
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.assertEqual(self.runner.list_queued_jobs(), [])
            self.assertIsNone(self.runner.dispatch_next_queued_job())
        self.assertIn("not added by", stream.getvalue())
        self.assertEqual(self.comment_bodies(10), [])

    def test_queue_label_counts_only_when_the_latest_label_event_is_the_owner(self):
        self.route_queue([self.queue_issue(10)])
        self.route_events(
            10,
            [
                self.owner_labeled(10),
                self.owner_labeled(10, actor="someone-else"),
            ],
        )
        self.assertEqual(self.runner.list_queued_jobs(), [])

        self.fake.routes = []
        self.route_queue([self.queue_issue(10)])
        self.route_events(
            10,
            [
                self.owner_labeled(10, actor="someone-else"),
                self.owner_labeled(10),
            ],
        )
        self.assertEqual([item["number"] for item in self.runner.list_queued_jobs()], [10])

    def test_queue_reads_every_page_of_issue_events(self):
        self.route_queue([self.queue_issue(10)])
        self.route_events(10, [self.owner_labeled(10)])
        self.runner.list_queued_jobs()
        api_calls = [args for args in self.fake.matching("gh", "api")
                     if "/issues/10/events?" in args[2]]
        self.assertEqual(len(api_calls), 1)
        self.assertIn("--paginate", api_calls[0])

    def test_waiting_lane_retries_after_six_hours_and_keeps_the_prompt(self):
        issue = self.queue_issue(10)
        issue["labels"] = [{"name": "waiting-lane"}]
        prompt = "/oc Update the caselaw index."
        comments = [
            {"user": {"login": OWNER}, "body": prompt},
            {"user": {"login": "github-actions[bot]"},
             "body": phone_runner.WAITING_MESSAGE, "created_at": "2026-12-06T06:00:01Z"},
        ]
        self.route_queue([])
        self.route_runs()
        self.fake.route(
            lambda args: any("labels=waiting-lane" in arg for arg in args),
            json_result([[issue]]),
        )
        endpoint = f"repos/{OWNER}/Opencode-/issues/10/comments"
        self.fake.route(contains(endpoint + "?per_page=100"),
                        lambda args: json_result([comments]))
        self.assertIsNone(self.runner.dispatch_next_queued_job())
        self.fixed_now = phone_runner._parse_time("2026-12-06T12:00:01Z")
        self.assertEqual(self.runner.dispatch_next_queued_job()["number"], 10)
        self.assertEqual(len(self.fake.matching("gh", "api", endpoint, f"body={prompt}")), 1)
        comments.append({"user": {"login": OWNER}, "body": prompt})
        self.assertIsNone(self.runner.dispatch_next_queued_job())

    def test_waiting_lane_retry_matches_the_longer_author_lane_message(self):
        # opencode.yml's author lane adds a clause to the waiting message.
        issue = self.queue_issue(10)
        issue["labels"] = [{"name": "waiting-lane"}]
        prompt = "/oc Update the caselaw index."
        comments = [
            {"user": {"login": OWNER}, "body": prompt},
            {"user": {"login": "github-actions[bot]"},
             "body": phone_runner.WAITING_MESSAGE + " or on Gemini for owner-cleared public work",
             "created_at": "2026-12-06T06:00:01Z"},
        ]
        self.route_queue([])
        self.route_runs()
        self.fake.route(
            lambda args: any("labels=waiting-lane" in arg for arg in args),
            json_result([[issue]]),
        )
        endpoint = f"repos/{OWNER}/Opencode-/issues/10/comments"
        self.fake.route(contains(endpoint + "?per_page=100"),
                        lambda args: json_result([comments]))
        self.fixed_now = phone_runner._parse_time("2026-12-06T12:00:01Z")
        self.assertEqual(self.runner.dispatch_next_queued_job()["number"], 10)

    def test_hold_legal_stays_out_of_the_dispatch_queue(self):
        issue = self.queue_issue(10)
        issue["labels"].extend([{"name": "hold-legal"}, {"name": "oc-priority"}])
        self.route_queue([issue])
        self.route_events(10, [self.owner_labeled(10)])
        self.assertEqual(self.runner.list_queued_jobs(), [])

    def test_muse_lane_stays_out_of_the_dispatch_queue(self):
        issue = self.queue_issue(10)
        issue["labels"].append({"name": "muse-lane"})
        self.route_queue([issue])
        self.route_events(10, [self.owner_labeled(10)])
        self.assertEqual(self.runner.list_queued_jobs(), [])

    def test_queue_dispatches_while_one_run_is_in_progress(self):
        self.route_queue([self.queue_issue(10)])
        self.route_events(10, [self.owner_labeled(10)])
        self.route_runs(in_progress=[{"databaseId": 123}])
        self.assertEqual(self.runner.dispatch_next_queued_job()["number"], 10)

    def test_queue_does_not_dispatch_a_third_run(self):
        self.route_queue([self.queue_issue(10)])
        self.route_events(10, [self.owner_labeled(10)])
        self.route_runs(in_progress=[{"databaseId": 123}], queued=[{"databaseId": 124}])
        self.assertIsNone(self.runner.dispatch_next_queued_job())
        self.assertEqual(self.comment_bodies(10), [])
        self.assertEqual(self.fake.matching("gh", "issue", "edit", "10"), [])

    def test_stop_prevents_queue_dispatch(self):
        self.route_queue([self.queue_issue(10)])
        self.route_events(10, [self.owner_labeled(10)])
        self.route_runs()
        self.runner.stop_file.write_text("stop", encoding="utf-8")
        self.assertIsNone(self.runner.dispatch_next_queued_job())
        self.assertEqual(self.comment_bodies(10), [])

    def test_queue_respects_the_daily_dispatch_limit(self):
        self.route_queue([self.queue_issue(10)])
        self.route_events(10, [self.owner_labeled(10)])
        self.route_runs()
        state = {
            "dispatches": [self.fixed_now.timestamp()] * 23,
            "last": None,
        }
        (self.home / phone_runner.QUEUE_STATE_NAME).write_text(
            json.dumps(state), encoding="utf-8"
        )
        self.assertEqual(self.runner.dispatch_next_queued_job()["number"], 10)
        self.assertEqual(self.runner._queue_dispatches_today(), 24)
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.assertIsNone(self.runner.dispatch_next_queued_job())
        self.assertIn("daily", stream.getvalue())
        self.assertEqual(self.comment_bodies(10), [phone_runner.QUEUE_PROMPT])

    def test_sweep_opens_an_overdue_card_batch_with_queued_and_running_work(self):
        destination = self.make_repo()
        task_path = destination / phone_runner.CARD_BATCH_TASK_PATH
        task_path.parent.mkdir(parents=True, exist_ok=True)
        task_path.write_text("Fixed task body.\n", encoding="utf-8")
        self.route_stop_checks()
        self.route_queue([self.queue_issue(10)])
        self.route_events(10, [self.owner_labeled(10)])
        self.route_runs(in_progress=[{"databaseId": 123}])
        self.fake.route(
            contains("--state", "all"),
            json_result([{
                "number": 60,
                "title": phone_runner.CARD_BATCH_TITLE.format(date="2026-12-06", n=1),
                "createdAt": "2026-12-06T09:00:00Z",
            }]),
        )
        self.route_other_issue_lists()
        self.route_pr_lists()
        self.fake.route(
            cmd("python3", "research/library/tools/next_batch.py"),
            Result(stdout=PAPERS),
        )
        self.fake.route(
            cmd("gh", "issue", "create"),
            Result(stdout="https://github.com/%s/Opencode-/issues/77\n" % OWNER),
        )
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.runner.sweep()
        self.assertEqual(self.comment_bodies(10), [phone_runner.QUEUE_PROMPT])
        self.assertEqual(len(self.fake.matching("gh", "issue", "create")), 1)
        self.assertIn("dispatched", stream.getvalue())


class HarvestLaneTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.fake = FakeRun()
        self.fixed_now = phone_runner._parse_time("2026-12-06T09:00:00Z")
        self.runner = phone_runner.PhoneRunner(
            run=self.fake,
            home=self.home,
            sleep=lambda seconds: None,
            clock=lambda: 0,
            now=lambda: self.fixed_now,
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
            json_result(data) if not callable(data) else data,
        )

    def make_repo(self, repo="Opencode-"):
        destination = self.home / "repos" / repo
        (destination / ".git").mkdir(parents=True)
        return destination

    def harvest_pr(self, number=8, **overrides):
        data = passing_pr(
            repo="Opencode-",
            number=number,
            headRefName="harvest/2026-12-06",
            comments=[],
            body="Night harvest 2026-12-06",
        )
        data.update(overrides)
        return data

    def harvest_calls(self):
        return self.fake.matching("python3", phone_runner.HARVEST_SCRIPT)

    def prepare_card_batch_after_harvest(self):
        destination = self.make_repo()
        task_path = destination / phone_runner.CARD_BATCH_TASK_PATH
        task_path.parent.mkdir(parents=True, exist_ok=True)
        task_path.write_text("Fixed task body.\n", encoding="utf-8")
        open_issues = []

        def create_issue(_args):
            open_issues.append(
                {
                    "number": 60,
                    "title": phone_runner.CARD_BATCH_TITLE_PREFIX
                    + "2026-12-06-1 (25 papers)",
                    "createdAt": "2026-12-06T09:00:00Z",
                }
            )
            return Result(stdout="https://github.com/%s/Opencode-/issues/77\n" % OWNER)

        self.route_stop_checks()
        self.fake.route(
            lambda args: args[:3] == ["gh", "issue", "list"]
            and args[args.index("--state") + 1] == "open",
            lambda _args: json_result(open_issues),
        )
        self.fake.route(
            lambda args: args[:3] == ["gh", "issue", "view"],
            json_result({"createdAt": "2026-12-06T09:00:00Z", "comments": []}),
        )
        self.route_issue_list("all", [])
        self.route_runs()
        self.fake.route(
            cmd("python3", "research/library/tools/next_batch.py"),
            Result(stdout="2611.00001\nA paper\nAn abstract.\n"),
        )
        self.fake.route(
            lambda args: args[:3] == ["gh", "issue", "create"],
            create_issue,
        )
        return destination

    def route_issue_list(self, state, issues):
        self.fake.route(
            lambda args, state=state: args[:3] == ["gh", "issue", "list"]
            and args[args.index("--state") + 1] == state,
            json_result(issues),
        )

    def route_runs(self, in_progress=(), queued=()):
        self.fake.route(
            lambda args: args[:3] == ["gh", "run", "list"] and "in_progress" in args,
            json_result(list(in_progress)),
        )
        self.fake.route(
            lambda args: args[:3] == ["gh", "run", "list"] and "queued" in args,
            json_result(list(queued)),
        )

    def test_the_harvest_job_runs_the_fixed_command(self):
        self.make_repo()
        self.route_stop_checks()
        self.fake.route(
            cmd("python3", phone_runner.HARVEST_SCRIPT),
            Result(stdout="Night harvest 2026-12-06\nNew papers: 3\n"),
        )
        text = self.runner.job_harvest({"LIMIT": "3"})
        calls = self.harvest_calls()
        self.assertEqual(len(calls), 1)
        self.assertIn("--limit", calls[0])
        self.assertEqual(calls[0][calls[0].index("--limit") + 1], "3")
        self.assertIn("New papers: 3", text)

    def test_the_harvest_job_takes_five_by_default(self):
        self.make_repo()
        self.route_stop_checks()
        self.runner.job_harvest({})
        calls = self.harvest_calls()
        self.assertEqual(calls[0][calls[0].index("--limit") + 1], "5")

    def test_a_bad_limit_falls_back_to_five(self):
        self.make_repo()
        self.route_stop_checks()
        self.runner.job_harvest({"LIMIT": "lots"})
        calls = self.harvest_calls()
        self.assertEqual(calls[0][calls[0].index("--limit") + 1], "5")

    def test_a_huge_limit_is_capped(self):
        self.make_repo()
        self.route_stop_checks()
        self.runner.job_harvest({"LIMIT": "99999"})
        calls = self.harvest_calls()
        self.assertEqual(
            calls[0][calls[0].index("--limit") + 1],
            str(phone_runner.HARVEST_MAX_LIMIT),
        )

    def test_the_harvest_job_type_is_known(self):
        self.assertEqual(
            self.runner.run_job({"body": "JOB: harvest\nLIMIT: 2\n"}),
            self.runner.job_harvest({"LIMIT": "2"}),
        )

    def test_harvest_merge_rules_skip_ready_and_review(self):
        self.route_stop_checks()
        self.route_pr_view(
            "Opencode-",
            8,
            self.harvest_pr(body="Generated with [Claude Code]"),
        )
        ok, reason = self.runner.check_merge_rules("Opencode-", 8, harvest=True)
        self.assertTrue(ok, reason)

        self.fake.routes = []
        self.route_stop_checks()
        self.route_pr_view(
            "Opencode-", 8, self.harvest_pr(labels=[{"name": "hold"}])
        )
        ok, reason = self.runner.check_merge_rules("Opencode-", 8, harvest=True)
        self.assertFalse(ok)
        self.assertIn("blocked label", reason)

    def test_a_harvest_branch_is_recognised(self):
        self.assertTrue(phone_runner.PhoneRunner._is_harvest_branch("harvest/2026-12-06"))
        self.assertFalse(phone_runner.PhoneRunner._is_harvest_branch("opencode/cards"))
        self.assertFalse(phone_runner.PhoneRunner._is_harvest_branch(""))

    def test_process_harvest_pull_request_checks_out_runs_and_merges(self):
        self.make_repo()
        self.route_pr_view("Opencode-", 8, self.harvest_pr())
        self.fake.route(cmd("python3", phone_runner.HARVEST_CHECK), Result())
        merged, _pr = self.runner.process_harvest_pull_request("Opencode-", 8)
        self.assertTrue(merged)
        checks = self.fake.matching("python3", phone_runner.HARVEST_CHECK)
        self.assertEqual(len(checks), 1)
        checkout = self.fake.matching(
            "git", "checkout", "-B", "harvest/2026-12-06", "origin/harvest/2026-12-06"
        )
        self.assertEqual(len(checkout), 1)
        bodies = [
            args[args.index("--body") + 1]
            for args in self.fake.matching("gh", "pr", "comment", "8")
        ]
        self.assertIn(phone_runner.HARVEST_CHECK_PASS, bodies)
        self.assertEqual(len(self.fake.matching("gh", "pr", "merge", "8", "--merge")), 1)

    def test_process_harvest_pull_request_comments_failure_once(self):
        self.make_repo()
        pr = self.harvest_pr()
        self.route_pr_view("Opencode-", 8, lambda _args: json_result(pr))
        self.fake.route(
            cmd("python3", phone_runner.HARVEST_CHECK),
            Result(returncode=1, stdout="index.csv: row 2 was changed\n"),
        )
        merged, _pr = self.runner.process_harvest_pull_request("Opencode-", 8)
        self.assertFalse(merged)
        comments = self.fake.matching("gh", "pr", "comment", "8")
        self.assertEqual(len(comments), 1)
        self.assertEqual(self.fake.matching("gh", "pr", "merge", "8"), [])

        pr["comments"] = [
            {
                "body": "index.csv: row 2 was changed",
                "author": {"login": OWNER},
            }
        ]
        merged, _pr = self.runner.process_harvest_pull_request("Opencode-", 8)
        self.assertFalse(merged)
        self.assertEqual(len(self.fake.matching("gh", "pr", "comment", "8")), 1)

    def test_sweep_merges_a_harvest_pull_request(self):
        self.make_repo()
        for repo in phone_runner.ALLOWED_REPOS:
            prs = [{"number": 8, "headRefName": "harvest/2026-12-06"}] if repo == "Opencode-" else []
            self.fake.route(
                lambda args, repo=repo, prs=prs: args[:3] == ["gh", "pr", "list"]
                and f"{OWNER}/{repo}" in args,
                json_result(prs),
            )
        self.route_stop_checks()
        self.route_pr_view("Opencode-", 8, self.harvest_pr())
        self.fake.route(cmd("python3", phone_runner.HARVEST_CHECK), Result())
        self.fake.route(contains("--label", "phone-job"), json_result([]))
        merged = self.runner.sweep()
        self.assertIn(("Opencode-", 8), merged)

    def test_a_harvest_pull_request_with_a_stranger_verdict_still_uses_harvest(self):
        self.make_repo()
        for repo in phone_runner.ALLOWED_REPOS:
            prs = [{"number": 8, "headRefName": "harvest/2026-12-06"}] if repo == "Opencode-" else []
            self.fake.route(
                lambda args, repo=repo, prs=prs: args[:3] == ["gh", "pr", "list"]
                and f"{OWNER}/{repo}" in args,
                json_result(prs),
            )
        self.route_stop_checks()
        stranger = {
            "author": {"login": "some-stranger"},
            "body": phone_runner.REVIEW_PASS,
            "createdAt": "2026-12-06T09:00:00Z",
        }
        self.route_pr_view(
            "Opencode-",
            8,
            self.harvest_pr(comments=[stranger], statusCheckRollup=[]),
        )
        self.fake.route(cmd("python3", phone_runner.HARVEST_CHECK), Result())
        self.fake.route(contains("--label", "phone-job"), json_result([]))
        merged = self.runner.sweep()
        self.assertIn(("Opencode-", 8), merged)
        self.assertEqual(len(self.harvest_calls()), 0)
        self.assertEqual(
            len(self.fake.matching("python3", phone_runner.HARVEST_CHECK)), 1
        )

    def test_sweep_merges_a_harvest_pull_request_and_starts_the_card_lane(self):
        self.prepare_card_batch_after_harvest()
        for repo in phone_runner.ALLOWED_REPOS:
            prs = [{"number": 8, "headRefName": "harvest/2026-12-06"}] if repo == "Opencode-" else []
            self.fake.route(
                lambda args, repo=repo, prs=prs: args[:3] == ["gh", "pr", "list"]
                and f"{OWNER}/{repo}" in args,
                json_result(prs),
            )
        self.route_pr_view("Opencode-", 8, self.harvest_pr())
        self.fake.route(cmd("python3", phone_runner.HARVEST_CHECK), Result())
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            merged = self.runner.sweep()
        log = stream.getvalue()
        self.assertIn(("Opencode-", 8), merged)
        creates = self.fake.matching("gh", "issue", "create")
        self.assertEqual(len(creates), 1)
        args = creates[0]
        self.assertEqual(
            args[args.index("--title") + 1],
            "Library: abstract cards, batch auto-2026-12-06-1 (25 papers)",
        )
        self.assertIn("card lane: restarted after harvest", log)

    def test_night_bench_vancouver_window(self):
        self.route_stop_checks()
        bench = mock.Mock()
        with mock.patch.dict(sys.modules, {"night_bench": bench}):
            for hour in (8, 9, 13, 14):
                self.runner.now = lambda: phone_runner._parse_time(
                    f"2026-12-06T{hour:02}:00:00Z")
                self.runner.maybe_night_qwen4_bench()
                self.assertEqual(bench.night.called, hour in (9, 13))
                bench.reset_mock()

    def test_the_night_harvest_runs_once_a_night(self):
        self.make_repo()
        self.route_stop_checks()
        self.runner.maybe_night_harvest()
        self.assertEqual(len(self.harvest_calls()), 1)
        self.runner.maybe_night_harvest()
        self.assertEqual(len(self.harvest_calls()), 1)
        state = json.loads((self.home / phone_runner.HARVEST_STATE_NAME).read_text())
        self.assertEqual(state["last_night"], "2026-12-06")

    def test_the_night_harvest_does_not_run_in_the_day(self):
        self.make_repo()
        self.route_stop_checks()
        self.runner.now = lambda: phone_runner._parse_time("2026-12-06T18:00:00Z")
        self.assertIsNone(self.runner.maybe_night_harvest())
        self.assertEqual(self.harvest_calls(), [])

    def test_the_night_harvest_does_not_run_after_six(self):
        self.make_repo()
        self.route_stop_checks()
        self.runner.now = lambda: phone_runner._parse_time("2026-12-06T14:00:00Z")
        self.assertIsNone(self.runner.maybe_night_harvest())
        self.assertEqual(self.harvest_calls(), [])

    def test_the_night_harvest_is_skipped_when_the_stop_file_exists(self):
        self.make_repo()
        self.route_stop_checks()
        (self.home / "STOP-phone-runner").write_text("", encoding="utf-8")
        self.assertIsNone(self.runner.maybe_night_harvest())
        self.assertEqual(self.harvest_calls(), [])

    def test_a_failed_night_run_can_be_tried_again(self):
        self.make_repo()
        self.route_stop_checks()
        self.fake.route(
            cmd("python3", phone_runner.HARVEST_SCRIPT),
            Result(returncode=1, stdout="stopped\n"),
        )
        self.assertIsNone(self.runner.maybe_night_harvest())
        self.fake.routes = []
        self.route_stop_checks()
        self.runner.maybe_night_harvest()
        self.assertEqual(len(self.harvest_calls()), 2)

    def test_the_fixed_test_command_runs_the_harvest_tests(self):
        self.assertIn("phone/harvest/tests", phone_runner.OPENCODE_TEST_SCRIPT)


class StatusJobTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.proc = Path(self.temp.name) / "proc"
        self.proc.mkdir()
        self.fake = FakeRun()
        self.fake.route(
            lambda args: args[:2] == ["git", "-C"],
            Result(stdout="abc1234\n"),
        )
        self.runner = phone_runner.PhoneRunner(
            run=self.fake,
            home=self.home,
            sleep=lambda seconds: None,
            clock=lambda: 0,
            gh_retries=1,
            base_backoff=0,
            proc_root=self.proc,
            own_commit="run5678",
        )

    def tearDown(self):
        self.temp.cleanup()

    def add_process(self, pid, command, start_ticks=100):
        directory = self.proc / str(pid)
        directory.mkdir()
        (directory / "cmdline").write_bytes(
            command.replace(" ", "\0").encode("utf-8") + b"\0"
        )
        fields = ["0"] * 50
        fields[0] = "S"
        fields[19] = str(start_ticks)
        (directory / "stat").write_text(
            f"{pid} (bridge) " + " ".join(fields) + "\n",
            encoding="utf-8",
        )

    def set_uptime(self, seconds):
        (self.proc / "uptime").write_text(
            f"{seconds:.2f} {seconds:.2f}\n",
            encoding="utf-8",
        )

    def write_log(self, text):
        (self.home / "bridge.log").write_text(text, encoding="utf-8")

    def write_heartbeat(self, **fields):
        folder = self.home / "storage" / "shared" / "code_requests"
        folder.mkdir(parents=True, exist_ok=True)
        data = {
            "updated_at": WATCHDOG_NOW - 120,
            "last_ok_at": WATCHDOG_NOW - 300,
            "failure_streak": 2,
            "pid": 42,
        }
        data.update(fields)
        (folder / "bridge-status.json").write_text(json.dumps(data), encoding="utf-8")

    def write_watchdog_state(self, **fields):
        state = {
            "restarts": [WATCHDOG_NOW - 600],
            "last": {"at": WATCHDOG_NOW - 600, "reason": "heartbeat is stale (12m old)"},
            "gave_up_at": None,
        }
        state.update(fields)
        (self.home / "phone-runner-watchdog.json").write_text(
            json.dumps(state),
            encoding="utf-8",
        )

    def use_fixed_clock(self):
        self.runner.now = lambda: datetime.fromtimestamp(WATCHDOG_NOW, timezone.utc)

    def test_status_job_reports_the_heartbeat_age_and_streak(self):
        self.use_fixed_clock()
        self.add_process(42, "python3 /home/user/deepseek-github-bridge/bridge.py")
        self.write_heartbeat()
        result = self.runner.job_status({})
        self.assertIn("Bridge heartbeat", result)
        self.assertIn("2m", result)
        self.assertIn("failure streak 2", result)

    def test_status_job_reports_the_last_ok_time(self):
        self.use_fixed_clock()
        self.add_process(42, "python3 /home/user/deepseek-github-bridge/bridge.py")
        self.write_heartbeat()
        result = self.runner.job_status({})
        last_ok = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(WATCHDOG_NOW - 300))
        self.assertIn(last_ok, result)

    def test_status_job_reports_no_heartbeat(self):
        self.use_fixed_clock()
        self.add_process(42, "python3 /home/user/deepseek-github-bridge/bridge.py")
        result = self.runner.job_status({})
        self.assertIn("Bridge heartbeat: none", result)

    def test_status_job_reports_the_last_watchdog_restart(self):
        self.use_fixed_clock()
        self.write_watchdog_state()
        result = self.runner.job_status({})
        self.assertIn("Watchdog last restart", result)
        self.assertIn("stale", result)
        stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(WATCHDOG_NOW - 600))
        self.assertIn(stamp, result)

    def test_status_job_reports_no_watchdog_restart(self):
        self.use_fixed_clock()
        result = self.runner.job_status({})
        self.assertIn("Watchdog last restart: none", result)

    def test_status_job_reports_running_bridge_worker(self):
        self.add_process(42, "python3 /home/user/deepseek-github-bridge/bridge.py")
        result = self.runner.job_status({})
        self.assertIn("running", result)
        self.assertNotIn("DeepSeek bridge worker: stopped", result)

    def test_status_job_reports_stopped_when_bridge_worker_is_absent(self):
        self.add_process(42, "python3 /home/user/phone/phone_runner.py")
        result = self.runner.job_status({})
        self.assertIn("stopped", result)
        self.assertNotIn("running", result)

    def test_status_job_reports_the_age_of_the_bridge_worker(self):
        self.set_uptime(10000)
        self.add_process(42, "python3 /home/user/deepseek-github-bridge/bridge.py")
        result = self.runner.job_status({})
        self.assertIn("2h 46m", result)

    def test_status_job_redacts_secrets_and_addresses_in_the_log(self):
        self.write_log(
            "token ghp_FakeTokenValue1234567890abcdefghij\n"
            "key nvapi-FakeKeyValue1234567890abcdefgh\n"
            "address 10.1.2.3\n"
            "sk-FakeSecretKey1234567890abcdefghij\n"
            "header Bearer FakeBearerValue\n"
            "setting token=fakeTokenValue\n"
            "other key=fakeKeyValue\n"
            "long aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n"
        )
        result = self.runner.job_status({})
        for secret in (
            "ghp_FakeTokenValue1234567890abcdefghij",
            "nvapi-FakeKeyValue1234567890abcdefgh",
            "10.1.2.3",
            "sk-FakeSecretKey1234567890abcdefghij",
            "FakeBearerValue",
            "fakeTokenValue",
            "fakeKeyValue",
            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        ):
            self.assertNotIn(secret, result)
        self.assertIn("[redacted]", result)
        self.assertIn("[ip]", result)

    def test_status_job_reports_a_missing_log(self):
        result = self.runner.job_status({})
        self.assertIn("no ~/bridge.log", result)

    def test_status_job_shows_only_the_last_20_lines_of_the_log(self):
        self.write_log(
            "".join(f"log line {number:03d}\n" for number in range(1, 101))
        )
        result = self.runner.job_status({})
        self.assertIn("log line 100", result)
        self.assertIn("log line 081", result)
        self.assertNotIn("log line 080", result)
        self.assertNotIn("log line 001", result)

    def test_status_job_comment_is_at_most_40_lines(self):
        self.write_log("".join(f"log line {number:03d}\n" for number in range(1, 501)))
        result = self.runner.job_status({})
        self.assertLessEqual(len(result.splitlines()), 40)

    def test_status_job_reports_the_checkout_and_the_running_code_commits(self):
        result = self.runner.job_status({})
        self.assertIn("abc1234", result)
        self.assertIn("run5678", result)
        checkout = [call for call in self.fake.matching("git", "-C")
                    if not call[2].endswith(phone_runner.BRIDGE_HOME_DIR)]
        self.assertEqual(len(checkout), 2)
        self.assertTrue(checkout[0][2].endswith("Opencode-"))
        self.assertIn("origin/main", checkout[1])

    def test_status_job_reports_the_github_main_commit(self):
        result = self.runner.job_status({})
        self.assertIn("Opencode- main on GitHub: abc1234", result)

    def test_status_job_reports_no_runner_update_yet(self):
        result = self.runner.job_status({})
        self.assertIn("Runner updates: none yet", result)

    def test_status_job_reports_the_last_runner_update(self):
        (self.home / phone_runner.PHONE_RUNNER_LOG_NAME).write_text(
            "2026-12-06 08:00:00 local: runner update skipped: "
            "new code failed its check at aaa1111\n"
            "2026-12-06 09:00:00 local: runner update: the checkout's "
            "phone_runner.py (bbb2222) differs from the running code\n",
            encoding="utf-8",
        )
        result = self.runner.job_status({})
        self.assertIn("Runner updates: 2026-12-06 09:00:00 local: runner update:", result)
        self.assertNotIn("08:00:00", result)

    def test_status_job_lists_the_queue_and_the_last_dispatch(self):
        issues = [
            {
                "number": 12,
                "title": "Second job",
                "body": "Queue position: 2\nA queued issue.",
                "labels": [{"name": "oc-queue"}],
            },
            {
                "number": 11,
                "title": "First job",
                "body": "Queue position: 1\nA queued issue.",
                "labels": [{"name": "oc-queue"}],
            },
        ]
        self.fake.route(
            lambda args: args[:3] == ["gh", "issue", "list"]
            and "--label" in args
            and "oc-queue" in args,
            json_result(issues),
        )
        for number in (11, 12):
            self.fake.route(
                lambda args, number=number: args[:2] == ["gh", "api"]
                and f"/issues/{number}/events" in args[2],
                json_result(
                    [
                        {
                            "event": "labeled",
                            "label": {"name": "oc-queue"},
                            "actor": {"login": OWNER},
                        }
                    ]
                ),
            )
        (self.home / phone_runner.QUEUE_STATE_NAME).write_text(
            json.dumps(
                {
                    "dispatches": [WATCHDOG_NOW],
                    "last": {
                        "at": WATCHDOG_NOW,
                        "number": 9,
                        "title": "Earlier job",
                    },
                }
            ),
            encoding="utf-8",
        )
        result = self.runner.job_status({})
        self.assertIn("1. #11 First job", result)
        self.assertIn("2. #12 Second job", result)
        self.assertIn("Last dispatch: #9 Earlier job", result)

    def test_status_job_reports_an_empty_queue_and_no_dispatch(self):
        result = self.runner.job_status({})
        self.assertIn("Queue: none", result)
        self.assertIn("Last dispatch: none yet", result)

    def test_status_job_never_reads_auth_json_or_the_environment(self):
        (self.home / "auth.json").write_text(
            '{"token": "ghp_FakeAuthTokenValue1234567890"}\n',
            encoding="utf-8",
        )
        result = self.runner.job_status({})
        self.assertNotIn("FakeAuthTokenValue", result)
        self.assertEqual(self.fake.matching("env"), [])
        self.assertEqual(self.fake.matching("printenv"), [])
        self.assertEqual(self.fake.matching("gh", "auth"), [])

    def test_status_job_comments_and_closes_the_issue(self):
        issue = {"number": 41, "body": "JOB: status"}
        result = self.runner.process_job(issue)
        comments = self.fake.matching("gh", "issue", "comment", "41")
        self.assertEqual(len(comments), 1)
        body = comments[0][comments[0].index("--body") + 1]
        self.assertEqual(body, result)
        self.assertLessEqual(len(body.splitlines()), 40)
        self.assertEqual(len(self.fake.matching("gh", "issue", "close", "41")), 1)


BRIDGE_ORIGIN = f"https://github.com/{OWNER}/deepseek-phone-bridge.git"
BRIDGE_WORKER_ARGS = [
    "python3",
    "~/deepseek-github-bridge/bridge.py",
    "--repo",
    f"{OWNER}/deepseek-phone-bridge",
    "--owner",
    OWNER,
    "--enable-apk-build",
]


class BridgeUpdateJobTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.proc = Path(self.temp.name) / "proc"
        self.proc.mkdir()
        self.set_uptime(60)
        self.checkout = self.home / phone_runner.BRIDGE_HOME_DIR
        self.checkout.mkdir()
        script = self.checkout / "bridge.py"
        script.touch()
        os.utime(script, (100, 100))
        self.fake = FakeRun()
        self.events = []
        self.spawns = []
        self.signals = []
        self.alive = set()
        self.ignore_term = set()
        self.spawn_result = {"exit": None}
        self.route_bridge_versions()
        self.runner = phone_runner.PhoneRunner(
            run=self.fake_run,
            home=self.home,
            sleep=lambda seconds: None,
            clock=lambda: 0,
            gh_retries=1,
            base_backoff=0,
            proc_root=self.proc,
            own_commit="run5678",
            spawn=self.fake_spawn,
            kill=self.fake_kill,
        )

    def tearDown(self):
        self.temp.cleanup()

    def fake_run(self, args, cwd=None, input_text=None):
        self.events.append(("run", list(args)))
        return self.fake(args, cwd=cwd, input_text=input_text)

    def fake_spawn(self, argv, log_path):
        self.events.append(("spawn", list(argv)))
        self.spawns.append((list(argv), Path(log_path)))
        pid = 900 + len(self.spawns)
        self.alive.add(pid)
        self.add_process(pid, argv)
        self.write_bridge_heartbeat(pid, "bbb2222")
        return SimpleNamespace(pid=pid, poll=lambda: self.spawn_result["exit"])

    def fake_kill(self, pid, sig):
        self.signals.append((pid, sig))
        if sig == 0:
            if pid in self.alive:
                return
            raise ProcessLookupError(pid)
        if sig == signal.SIGKILL:
            self.alive.discard(pid)
            self.remove_process(pid)
        elif sig == signal.SIGTERM and pid not in self.ignore_term:
            self.alive.discard(pid)
            self.remove_process(pid)

    def remove_process(self, pid):
        directory = self.proc / str(pid)
        if directory.exists():
            shutil.rmtree(directory)

    def add_process(self, pid, args, start_ticks=100, cwd=None):
        directory = self.proc / str(pid)
        directory.mkdir(exist_ok=True)
        (directory / "cmdline").write_bytes(
            b"".join(part.encode("utf-8") + b"\0" for part in args)
        )
        fields = ["0"] * 50
        fields[0] = "S"
        fields[19] = str(start_ticks)
        (directory / "stat").write_text(
            f"{pid} (bridge) " + " ".join(fields) + "\n",
            encoding="utf-8",
        )
        if cwd is not None:
            (directory / "cwd").symlink_to(cwd, target_is_directory=True)
        self.alive.add(pid)

    def set_uptime(self, seconds):
        (self.proc / "uptime").write_text(
            f"{seconds:.2f} {seconds:.2f}\n",
            encoding="utf-8",
        )

    def route_bridge_git(
        self,
        status="",
        origin=BRIDGE_ORIGIN,
        commits=("aaa1111", "bbb2222"),
        merge_ok=True,
    ):
        self.fake.route(
            lambda args: args[:2] == ["git", "-C"] and "status" in args,
            Result(stdout=status),
        )
        self.fake.route(
            lambda args: args[:2] == ["git", "-C"] and "remote" in args,
            Result(stdout=origin + "\n"),
        )
        seen = {"count": 0}

        def rev_parse(args):
            seen["count"] += 1
            index = min(seen["count"] - 1, len(commits) - 1)
            return Result(stdout=commits[index] + "\n")

        self.fake.route(
            lambda args: args[:2] == ["git", "-C"] and "rev-parse" in args,
            rev_parse,
        )
        self.fake.route(
            lambda args: args[:2] == ["git", "-C"] and "fetch" in args,
            Result(),
        )
        self.fake.route(
            lambda args: args[:2] == ["git", "-C"] and "merge" in args,
            Result()
            if merge_ok
            else Result(returncode=1, stderr="fatal: Not possible to fast-forward"),
        )

    def route_bridge_versions(self):
        versions = {"aaa1111": (14, "0.4.10"), "bbb2222": (37, "0.7.0"), "ccc3333": (38, "0.7.1")}
        def gradle(args):
            code, name = versions[args[-1].split(":", 1)[0]]
            return Result(stdout=f'versionCode {code}\nversionName "{name}"\n')
        self.fake.route(lambda args: args[:2] == ["git", "-C"] and "show" in args, gradle)

    def route_bridge_issues(self, issues):
        self.fake.route(
            lambda args: args[:3] == ["gh", "issue", "list"]
            and f"{OWNER}/deepseek-phone-bridge" in args,
            json_result(issues),
        )

    def route_bridge_create(self, url="https://example.test/issues/5"):
        self.fake.route(
            lambda args: args[:3] == ["gh", "issue", "create"]
            and f"{OWNER}/deepseek-phone-bridge" in args,
            Result(stdout=f"{url}\n"),
        )
        return url

    def write_bridge_heartbeat(self, pid, commit):
        folder = self.home / "storage/shared/code_requests"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "bridge-status.json").write_text(json.dumps({"pid": pid, "commit": commit}))

    def route_build_worker(self, worker_commit="bbb2222"):
        self.route_bridge_git(commits=("bbb2222",))
        self.add_process(42, self.runner._bridge_worker_start_argv())
        self.write_bridge_heartbeat(42, worker_commit)

    def test_bridge_build_refuses_an_old_version(self):
        self.route_build_worker()
        self.route_bridge_issues([])
        history = {"jobs": {"12": {"kind": "apk", "status": "complete",
                                   "result": "APK built.\nSource: ccc3333\n"}}}
        (self.home / ".deepseek_phone_bridge_state.json").write_text(json.dumps(history))
        result = self.runner.job_bridge_build({})
        self.assertIn("versionName 0.7.0, versionCode 37", result)
        self.assertIn("highest successfully built versionCode (38)", result)
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])

    def test_status_warns_when_approved_commit_differs_from_checkout(self):
        self.route_build_worker("aaa1111")
        result = self.runner.job_status({})
        self.assertIn("Bridge worker source: commit aaa1111, versionName 0.4.10, versionCode 14", result)
        self.assertIn("Warning: running bridge commit aaa1111 differs from checkout bbb2222", result)

    def test_bridge_update_stops_both_workers_and_starts_the_fixed_command(self):
        self.route_bridge_git()
        args = self.runner._bridge_worker_start_argv()
        args[1] = str(self.home / "old-copy" / "bridge.py")
        self.add_process(42, args)
        self.add_process(43, ["python", "bridge.py"], cwd=self.checkout)
        self.ignore_term.add(43)

        result = self.runner.job_bridge_update({})

        self.assertIn("stopped 2 old worker(s):", result)
        self.assertIn("pid 42, cwd", result)
        self.assertIn(f'pid 43, cwd "{self.checkout}", started ', result)
        self.assertEqual(
            [(pid, sig) for pid, sig in self.signals if sig != 0],
            [(42, signal.SIGTERM), (43, signal.SIGTERM), (43, signal.SIGKILL)],
        )
        self.assertEqual(self.alive, {901})
        self.assertEqual(self.spawns, [(self.runner._bridge_worker_start_argv(), self.home / "bridge.log")])

    def test_bridge_build_refuses_two_workers(self):
        self.route_build_worker()
        self.add_process(43, ["python", "bridge.py"], cwd=self.checkout)
        self.route_bridge_issues([])

        result = self.runner.job_bridge_build({})

        self.assertIn("refused: 2 bridge workers are running", result)
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])

    def test_bridge_build_refuses_worker_started_before_checkout_update(self):
        self.route_build_worker()
        self.route_bridge_issues([])
        reflog = self.checkout / ".git" / "logs" / "HEAD"
        reflog.parent.mkdir(parents=True)
        reflog.touch()

        result = self.runner.job_bridge_build({})

        self.assertIn("worker started before the checkout's last update", result)
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])

    def test_status_lists_marker_and_relative_workers_with_safe_arguments(self):
        self.add_process(42, BRIDGE_WORKER_ARGS, cwd=self.home)
        self.add_process(
            43, ["python3", "bridge.py", "--custom", "placeholder-credential"],
            cwd=self.checkout,
        )
        self.add_process(44, ["python", "bridge.py"], cwd=self.home)

        result = self.runner.job_status({})

        self.assertIn("Warning: 2 bridge workers are running.", result)
        self.assertIn(f'pid 42, cwd "{self.home}", started ', result)
        self.assertIn(f'pid 43, cwd "{self.checkout}", started ', result)
        self.assertIn('argv ["python3", "bridge.py", "[redacted]", "[redacted]"]', result)
        self.assertNotIn("started unknown", result)
        self.assertNotIn("placeholder-credential", result)
        self.assertNotIn("pid 44", result)

    def test_bridge_build_creates_exact_issue(self):
        self.route_build_worker()
        self.route_bridge_issues([])
        url = self.route_bridge_create()
        result = self.runner.job_bridge_build({})
        creates = self.fake.matching("gh", "issue", "create")
        self.assertEqual(len(creates), 1)
        args = creates[0]
        self.assertEqual(args[args.index("--repo") + 1], f"{OWNER}/deepseek-phone-bridge")
        self.assertEqual(args[args.index("--title") + 1], "[Build-APK]")
        self.assertEqual(args[args.index("--body") + 1], "PHONE-BRIDGE-BUILD-APK/1")
        self.assertIn(url, result)

    def test_bridge_build_refuses_when_open_issue_exists(self):
        self.route_build_worker()
        self.route_bridge_issues(
            [{"number": 5, "title": "[Build-APK]", "url": "https://example.test/issues/5"}]
        )
        result = self.runner.job_bridge_build({})
        self.assertTrue(result.startswith("refused:"))
        self.assertIn("already exists", result)
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])

    def test_bridge_build_ignores_similar_titles(self):
        self.route_build_worker()
        self.route_bridge_issues([{"number": 5, "title": "Build-APK notes", "url": "https://example.test/issues/5"}])
        self.route_bridge_create()
        result = self.runner.job_bridge_build({})
        self.assertIn("Opened build request", result)
        self.assertEqual(len(self.fake.matching("gh", "issue", "create")), 1)

    def test_bridge_build_job_comments_link_and_closes(self):
        self.route_build_worker()
        self.route_bridge_issues([])
        url = self.route_bridge_create("https://example.test/issues/5")
        issue = {"number": 31, "body": "JOB: bridge-build"}
        result = self.runner.process_job(issue)
        self.assertIn(url, result)
        comments = self.fake.matching("gh", "issue", "comment", "31")
        self.assertEqual(len(comments), 1)
        self.assertIn(url, comments[0][comments[0].index("--body") + 1])
        self.assertEqual(len(self.fake.matching("gh", "issue", "close", "31")), 1)

    def test_bridge_update_is_a_known_job(self):
        issue = {"number": 50, "body": "JOB: bridge-update"}
        self.route_bridge_git()
        result = self.runner.run_job(issue)
        self.assertNotEqual(result, phone_runner.UNKNOWN_JOB)

    def test_bridge_update_stashes_local_changes_before_reset(self):
        worker_dir = self.home / "old-copy"
        worker_dir.mkdir()
        (worker_dir / ".git").mkdir()
        (worker_dir / "bridge.py").touch()
        self.add_process(42, ["python", "bridge.py", "--repo", f"{OWNER}/deepseek-phone-bridge"],
                         cwd=worker_dir)
        self.fake.route(
            lambda args: args[:4] == ["git", "-C", str(worker_dir), "status"],
            lambda args: Result(stdout="" if "--ignored" in args else " M bridge.py\n?? local.txt\n"),
        )
        self.route_bridge_git()

        result = self.runner.job_bridge_update({})

        stash, = self.fake.matching("stash", "push", "--all")
        reset, = self.fake.matching("reset", "--hard")
        self.assertEqual(stash[2], str(worker_dir))
        self.assertEqual(reset, ["git", "-C", str(worker_dir), "reset", "--hard", "bbb2222"])
        self.assertLess(self.events.index(("run", stash)), self.events.index(("run", reset)))
        self.assertLess(self.events.index(("run", reset)), len(self.events) - 1)
        self.assertIn(f"Backed up local changes in {worker_dir} to Git stash ({stash[-1]}).", result)
        self.assertRegex(stash[-1], r"backup/\d{8}T\d{12}$")
        self.assertEqual(self.alive, {901})

    def test_bridge_update_fast_forwards_both_folders_before_starting_one_worker(self):
        worker_dir = self.home / "old-copy"
        worker_dir.mkdir()
        (worker_dir / ".git").mkdir()
        (worker_dir / "bridge.py").touch()
        self.add_process(42, ["python", "bridge.py", "--repo", f"{OWNER}/deepseek-phone-bridge"],
                         cwd=worker_dir)
        heads = {str(self.checkout): "aaa1111", str(worker_dir): "239e9474cd"}
        target = "37a636b10f" + "0" * 30

        def git_head(args):
            return Result(stdout=heads[args[2]])

        def fast_forward(args):
            self.assertIn("--ff-only", args)
            self.assertEqual(args[-1], "origin/main" if args[2] == str(self.checkout) else target)
            heads[args[2]] = target
            return Result()

        self.fake.route(
            lambda args: args[:2] == ["git", "-C"] and args[2] in heads and args[3] == "rev-parse",
            git_head,
        )
        self.fake.route(lambda args: args[:2] == ["git", "-C"] and args[3] == "merge", fast_forward)
        self.route_bridge_git()

        status = self.runner.job_status({})
        self.assertIn(f"Bridge checkout {self.checkout}: HEAD aaa1111", status)
        self.assertIn(f"Bridge worker folder {worker_dir}: HEAD 239e9474cd", status)

        result = self.runner.job_bridge_update({})

        self.assertEqual(heads, {str(self.checkout): target, str(worker_dir): target})
        self.assertIn(["git", "-C", str(worker_dir), "fetch", str(self.checkout), target],
                      self.fake.commands())
        merge_calls = self.fake.matching("merge", "--ff-only")
        self.assertEqual(len(merge_calls), 2)
        spawn = ("spawn", self.runner._bridge_worker_start_argv())
        self.assertLess(self.events.index(("run", merge_calls[-1])), self.events.index(spawn))
        self.assertIn(f"Bridge checkout {self.checkout} differs from worker folder {worker_dir}.", result)
        self.assertIn(f"worker folder {worker_dir} now at 37a636b10f", result)
        self.assertIn("Bridge worker confirmed: pid 901", result)
        self.assertEqual(self.alive, {901})

    def test_bridge_update_ignores_an_untracked_file(self):
        self.route_bridge_git(status="?? __pycache__/\n")
        result = self.runner.job_bridge_update({})
        self.assertFalse(result.startswith("refused:"))
        self.assertEqual(len(self.spawns), 1)

    def test_bridge_update_refuses_a_wrong_origin(self):
        self.route_bridge_git(origin="https://github.com/someonee12345678-hue/other-repo.git")
        result = self.runner.job_bridge_update({})
        self.assertTrue(result.startswith("refused:"))
        self.assertIn("origin", result)
        self.assertEqual(self.spawns, [])

    def test_bridge_update_refuses_a_non_fast_forward(self):
        self.route_bridge_git(merge_ok=False)
        result = self.runner.job_bridge_update({})
        self.assertTrue(result.startswith("refused:"))
        self.assertIn("fast-forward", result)
        self.assertEqual(self.spawns, [])

    def test_bridge_update_reports_the_old_and_the_new_commit(self):
        self.route_bridge_git(commits=("aaa1111", "bbb2222"))
        result = self.runner.job_bridge_update({})
        self.assertIn("aaa1111", result)
        self.assertIn("bbb2222", result)

    def test_bridge_update_restarts_the_worker_with_the_fixed_arguments(self):
        self.route_bridge_git()
        self.add_process(42, BRIDGE_WORKER_ARGS)
        result = self.runner.job_bridge_update({})
        self.assertEqual(len(self.spawns), 1)
        argv, log_path = self.spawns[0]
        self.assertEqual(argv, self.runner._bridge_worker_start_argv())
        self.assertEqual(log_path, self.home / "bridge.log")
        self.assertIn((42, signal.SIGTERM), self.signals)
        self.assertNotIn((42, signal.SIGKILL), self.signals)

    def test_bridge_update_kills_a_worker_that_ignores_sigterm(self):
        self.route_bridge_git()
        self.add_process(42, BRIDGE_WORKER_ARGS)
        self.ignore_term.add(42)
        self.runner.job_bridge_update({})
        self.assertIn((42, signal.SIGTERM), self.signals)
        self.assertIn((42, signal.SIGKILL), self.signals)

    def test_bridge_update_uses_the_fixed_start_command_when_no_worker_runs(self):
        self.route_bridge_git()
        result = self.runner.job_bridge_update({})
        self.assertEqual(len(self.spawns), 1)
        argv, _ = self.spawns[0]
        self.assertEqual(
            argv,
            [
                "python",
                str(self.home / "deepseek-github-bridge" / "bridge.py"),
                "--repo",
                f"{OWNER}/deepseek-phone-bridge",
                "--owner",
                OWNER,
                "--enable-apk-build",
            ],
        )

    def test_bridge_update_reports_the_new_pid_age_and_commit(self):
        self.route_bridge_git(commits=("aaa1111", "bbb2222"))
        self.set_uptime(10000)
        result = self.runner.job_bridge_update({})
        self.assertIn("901", result)
        self.assertIn("2h 46m", result)
        self.assertIn("bbb2222", result)

    def test_bridge_update_reports_a_worker_that_died_at_once(self):
        self.route_bridge_git()
        self.spawn_result["exit"] = 1
        result = self.runner.job_bridge_update({})
        self.assertIn("not running", result)

    def test_bridge_update_build_chaining_runs_the_build_after_the_restart(self):
        self.route_bridge_git()
        self.route_bridge_issues([])
        url = self.route_bridge_create()
        result = self.runner.job_bridge_update({"BUILD": "yes"})
        self.assertIn(url, result)
        self.assertIn("commit bbb2222, versionName 0.7.0, versionCode 37", result)
        self.assertEqual(len(self.fake.matching("gh", "issue", "create")), 1)
        kinds = [kind for kind, _ in self.events]
        spawn_index = kinds.index("spawn")
        create_index = next(
            index
            for index, (_, args) in enumerate(self.events)
            if args[:3] == ["gh", "issue", "create"]
        )
        self.assertLess(spawn_index, create_index)

    def test_bridge_update_build_runs_when_the_phone_hides_process_start_times(self):
        # 11 Dec: Android hid /proc/uptime, so the build refused with
        # "could not determine when the bridge worker started".
        self.route_bridge_git()
        self.route_bridge_issues([])
        url = self.route_bridge_create()
        (self.proc / "uptime").unlink(missing_ok=True)
        result = self.runner.job_bridge_update({"BUILD": "yes"})
        self.assertNotIn("could not determine when the bridge worker started", result)
        self.assertIn(url, result)
        self.assertEqual(len(self.fake.matching("gh", "issue", "create")), 1)

    def test_bridge_build_still_refuses_an_unknown_start_for_a_worker_it_did_not_start(self):
        self.route_build_worker()
        self.route_bridge_issues([])
        (self.proc / "uptime").unlink(missing_ok=True)
        result = self.runner.job_bridge_build({})
        self.assertIn("could not determine when the bridge worker started", result)
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])

    def test_bridge_update_without_build_opens_no_build_request(self):
        self.route_bridge_git()
        result = self.runner.job_bridge_update({})
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])

    def test_bridge_update_never_runs_a_command_from_the_issue(self):
        self.route_bridge_git()
        self.runner.job_bridge_update({"CMD": "rm -rf /", "BUILD": "no"})
        self.assertEqual(self.fake.matching("rm"), [])
        for argv, _ in self.spawns:
            self.assertNotIn("rm", argv)

    def test_bridge_update_job_comments_and_closes_the_issue(self):
        self.route_bridge_git()
        issue = {"number": 51, "body": "JOB: bridge-update"}
        result = self.runner.process_job(issue)
        comments = self.fake.matching("gh", "issue", "comment", "51")
        self.assertEqual(len(comments), 1)
        body = comments[0][comments[0].index("--body") + 1]
        self.assertEqual(body, result)
        self.assertEqual(len(self.fake.matching("gh", "issue", "close", "51")), 1)


    # 10-11 Dec 2026: a hidden 28 Nov copy held the lock, so every new worker
    # quit at start while the report said "running again".

    def hold_lock(self, pid, name=".deepseek_phone_bridge_state.json.lock"):
        lock = self.home / name
        lock.touch()
        fd = self.proc / str(pid) / "fd"
        fd.mkdir(exist_ok=True)
        (fd / "3").symlink_to(lock)

    def test_lock_holder_with_unfamiliar_command_is_found_and_stopped(self):
        self.route_bridge_git()
        old = self.home / "old-copy"
        old.mkdir()
        self.add_process(55, ["python3", "-u", "bridge.py"], cwd=old)
        self.hold_lock(55)
        self.assertIn(55, [worker.pid for worker in self.runner._bridge_workers()])
        result = self.runner.job_bridge_update({})
        self.assertIn("stopped 1 old worker(s):", result)
        self.assertIn((55, signal.SIGTERM), self.signals)
        self.assertIn("Bridge worker confirmed: pid 901 reports commit bbb2222.", result)

    def test_worker_that_quits_at_start_is_reported_with_the_log_line(self):
        self.route_bridge_git()
        (self.home / "bridge.log").write_text("x another worker is running (pid 55)\n")
        original = self.fake_spawn

        def quitting_spawn(argv, log_path):
            process = original(argv, log_path)
            self.alive.discard(process.pid)
            self.remove_process(process.pid)
            return process
        self.runner.spawn = quitting_spawn
        result = self.runner.job_bridge_update({"BUILD": "yes"})
        self.assertIn("Bridge worker quit right after starting", result)
        self.assertIn("~/bridge.log: x another worker is running (pid 55)", result)
        self.assertNotIn("confirmed", result)
        self.assertEqual(self.fake.matching("gh", "issue", "create"), [])

    def test_update_reports_a_copy_that_came_back_and_its_parent(self):
        self.route_bridge_git()
        self.add_process(70, ["bash", "loop.sh"])
        real = self.runner._bridge_workers

        def workers():
            if self.spawns and not (self.proc / "71").exists():
                self.add_process(71, ["python", "bridge.py", "--repo", f"{OWNER}/deepseek-phone-bridge"])
                stat = self.proc / "71" / "stat"
                stat.write_text(stat.read_text().replace("(bridge) S 0", "(bridge) S 70"))
            return real()
        self.runner._bridge_workers = workers
        result = self.runner.job_bridge_update({})
        self.assertIn("Bridge worker confirmed: pid 901 reports commit bbb2222.", result)
        self.assertIn("Another bridge copy came back: pid 71", result)
        self.assertIn('parent pid 70: ["bash", "loop.sh"]', result)

    def test_autostart_lines_for_other_bridge_copies_are_reported(self):
        boot = self.home / ".termux" / "boot"
        boot.mkdir(parents=True)
        (boot / "phone-runner").write_text("nohup python3 runner.py &\n")
        (boot / "old-bridge").write_text("cd ~/old && python bridge.py --repo x/y &\n")
        (self.home / ".bashrc").write_text("python ~/deepseek-github-bridge/bridge.py --repo x/y\n")
        lines = self.runner._bridge_autostart_lines()
        self.assertEqual(len(lines), 1)
        self.assertIn("~/.termux/boot/old-bridge line 1", lines[0])

    def route_v2_build(self, comment):
        full = "bbb2222" + "0" * 33
        self.fake.route(
            lambda args: args[:2] == ["git", "-C"] and "rev-parse" in args
            and not any(arg.startswith("--short") for arg in args),
            Result(stdout=full + "\n"),
        )
        self.route_build_worker()
        (self.checkout / "apk_job.py").write_text('PREFIX = "PHONE-BRIDGE-BUILD-APK/2 commit="\n')
        self.route_bridge_issues([])
        self.route_bridge_create("https://example.test/issues/130")
        self.fake.route(
            lambda args: args[:3] == ["gh", "issue", "view"] and "130" in args,
            json_result({"comments": [{"body": comment}]}),
        )
        return full

    def test_build_request_names_the_exact_commit_and_checks_the_result(self):
        full = "bbb2222" + "0" * 33
        comment = (f"APK built and signature verified. Downloads/a.apk\nSource: {full}\n"
                   "In-app update: version 0.7.0 (37) is ready; the Folder Agent shows an Install update button.\n"
                   "<!-- phone-bridge:130:apk-result:abc -->")
        self.route_v2_build(comment)
        result = self.runner.job_bridge_build({})
        create = self.fake.matching("gh", "issue", "create")[0]
        self.assertEqual(create[create.index("--body") + 1], "PHONE-BRIDGE-BUILD-APK/2 commit=" + full)
        self.assertIn("Build check: OK: Folder Agent 0.7.0 (37) from bbb2222000", result)

    def test_build_check_flags_an_app_built_from_the_wrong_commit(self):
        comment = ("APK built and signature verified.\nSource: " + "2" * 40 + "\n"
                   "<!-- phone-bridge:130:apk-result:abc -->")
        self.route_v2_build(comment)
        result = self.runner.job_bridge_build({})
        self.assertIn("Build check: WRONG APP: built from 2222222222", result)
        self.assertIn("Don't install it.", result)

    def test_build_check_reports_an_old_copy_refusing_the_request(self):
        self.route_v2_build("Build request refused.\n<!-- phone-bridge:130:apk-invalid:abc -->")
        result = self.runner.job_bridge_build({})
        self.assertIn("Build check: WRONG WORKER", result)

    def test_build_check_gives_up_after_the_wait(self):
        self.route_v2_build("Building APK from locally approved revision x.")
        result = self.runner.job_bridge_build({})
        self.assertIn("Build check: no result after 5 minutes.", result)

    def test_build_check_shows_the_end_of_a_failed_build_log(self):
        # 11 Dec: "APK build failed: bash failed" with the cause only in the phone's log.
        lines = [f"line {i}" for i in range(60)] + [
            "MainActivity.java:12: error: cannot find symbol",
            "token ghp_abcdefghijklmnopqrstuvwxyz0123456789 in a line",
        ]
        (self.home / "apk-build-130.log").write_text("\n".join(lines) + "\n")
        self.route_v2_build("APK build failed: bash failed. See the local build log.\n"
                            "<!-- phone-bridge:130:apk-result:abc -->")
        result = self.runner.job_bridge_build({})
        self.assertIn("Build check: FAILED: APK build failed: bash failed.", result)
        self.assertIn("Last 40 lines of ~/apk-build-130.log:", result)
        self.assertIn("MainActivity.java:12: error: cannot find symbol", result)
        self.assertNotIn("line 21\n", result)
        self.assertNotIn("ghp_abcdefghijklmnopqrstuvwxyz0123456789", result)

    def test_status_shows_the_newest_build_log(self):
        old = self.home / "apk-build-128.log"
        old.write_text("old build\n")
        os.utime(old, (1, 1))
        (self.home / "apk-build-129.log").write_text("> Task :app:compileDebugJavaWithJavac FAILED\n")
        result = self.runner.job_status({})
        self.assertIn("Last 1 lines of ~/apk-build-129.log:", result)
        self.assertIn("compileDebugJavaWithJavac FAILED", result)
        self.assertNotIn("old build", result)

    def test_status_cap_never_cuts_the_end_of_the_build_log(self):
        lines = [f"> Task :app:step{i}" for i in range(60)] + ["> Task :app:compileDebugJavaWithJavac FAILED"]
        (self.home / "apk-build-129.log").write_text("\n".join(lines) + "\n")
        (self.home / "bridge.log").write_text("".join(f"bridge line {i}\n" for i in range(80)))
        result = self.runner.job_status({})
        self.assertIn("Last 40 lines of ~/apk-build-129.log:", result)
        self.assertTrue(result.rstrip().endswith("compileDebugJavaWithJavac FAILED"), result[-300:])

    def test_old_bridge_checkout_still_gets_the_old_request_text(self):
        self.route_build_worker()
        self.route_bridge_issues([])
        self.route_bridge_create()
        result = self.runner.job_bridge_build({})
        create = self.fake.matching("gh", "issue", "create")[0]
        self.assertEqual(create[create.index("--body") + 1], phone_runner.BRIDGE_BODY)
        self.assertIn("Build check: skipped", result)

WATCHDOG_NOW = 1767225600
HEARTBEAT_FOLDER = Path("storage") / "shared" / "code_requests"


class BridgeWatchdogTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.proc = Path(self.temp.name) / "proc"
        self.proc.mkdir()
        self.fake = FakeRun()
        self.events = []
        self.spawns = []
        self.signals = []
        self.alive = set()
        self.ignore_term = set()
        self.now_epoch = WATCHDOG_NOW
        self.runner = phone_runner.PhoneRunner(
            run=self.fake,
            home=self.home,
            sleep=lambda seconds: None,
            clock=lambda: 0,
            gh_retries=1,
            base_backoff=0,
            proc_root=self.proc,
            own_commit="run5678",
            spawn=self.fake_spawn,
            kill=self.fake_kill,
            now=lambda: datetime.fromtimestamp(self.now_epoch, timezone.utc),
        )

    def tearDown(self):
        self.temp.cleanup()

    def fake_spawn(self, argv, log_path):
        self.events.append(("spawn", list(argv)))
        self.spawns.append((list(argv), Path(log_path)))
        pid = 900 + len(self.spawns)
        self.alive.add(pid)
        self.add_process(pid, argv)
        return SimpleNamespace(pid=pid, poll=lambda: None)

    def fake_kill(self, pid, sig):
        self.signals.append((pid, sig))
        if sig == 0:
            if pid in self.alive:
                return
            raise ProcessLookupError(pid)
        if sig == signal.SIGKILL:
            self.alive.discard(pid)
            self.remove_process(pid)
        elif sig == signal.SIGTERM and pid not in self.ignore_term:
            self.alive.discard(pid)
            self.remove_process(pid)

    def remove_process(self, pid):
        directory = self.proc / str(pid)
        if directory.exists():
            for child in directory.iterdir():
                child.unlink()
            directory.rmdir()

    def add_process(self, pid, args, start_ticks=100):
        directory = self.proc / str(pid)
        directory.mkdir(exist_ok=True)
        (directory / "cmdline").write_bytes(
            b"".join(part.encode("utf-8") + b"\0" for part in args)
        )
        fields = ["0"] * 50
        fields[0] = "S"
        fields[19] = str(start_ticks)
        (directory / "stat").write_text(
            f"{pid} (bridge) " + " ".join(fields) + "\n",
            encoding="utf-8",
        )
        self.alive.add(pid)

    def worker_args(self, input_folder=None, extra=()):
        if input_folder is None:
            input_folder = str(self.home / HEARTBEAT_FOLDER)
        return [
            "python",
            str(self.home / "deepseek-github-bridge" / "bridge.py"),
            "--repo",
            f"{OWNER}/deepseek-phone-bridge",
            "--owner",
            OWNER,
            "--input",
            input_folder,
            *extra,
        ]

    def write_heartbeat(self, folder=None, **fields):
        folder = folder or (self.home / HEARTBEAT_FOLDER)
        folder.mkdir(parents=True, exist_ok=True)
        data = {
            "updated_at": self.now_epoch,
            "last_ok_at": self.now_epoch,
            "failure_streak": 0,
            "pid": 42,
        }
        data.update(fields)
        (folder / "bridge-status.json").write_text(
            json.dumps(data),
            encoding="utf-8",
        )
        return data

    def test_heartbeat_path_comes_from_the_worker_input_folder(self):
        path = self.runner._bridge_heartbeat_path(self.worker_args())
        self.assertEqual(path, self.home / HEARTBEAT_FOLDER / "bridge-status.json")

    def test_heartbeat_path_uses_the_default_input_folder(self):
        args = [part for part in self.worker_args() if part != "--input"]
        args = [part for part in args if part != str(self.home / HEARTBEAT_FOLDER)]
        path = self.runner._bridge_heartbeat_path(args)
        self.assertEqual(path, self.home / HEARTBEAT_FOLDER / "bridge-status.json")

    def test_heartbeat_path_expands_a_tilde_input_folder(self):
        args = self.worker_args(input_folder="~/storage/shared/code_requests")
        path = self.runner._bridge_heartbeat_path(args)
        self.assertEqual(path, self.home / HEARTBEAT_FOLDER / "bridge-status.json")

    def test_heartbeat_path_accepts_an_equals_input_folder(self):
        args = self.worker_args()
        args[args.index("--input")] = "--input=" + str(self.home / HEARTBEAT_FOLDER)
        path = self.runner._bridge_heartbeat_path(args)
        self.assertEqual(path, self.home / HEARTBEAT_FOLDER / "bridge-status.json")

    def test_missing_heartbeat_file_reads_as_none(self):
        self.assertIsNone(self.runner._read_bridge_heartbeat(self.worker_args()))

    def test_heartbeat_file_is_read(self):
        written = self.write_heartbeat(failure_streak=2, pid=42)
        heartbeat = self.runner._read_bridge_heartbeat(self.worker_args())
        self.assertEqual(heartbeat, written)

    def test_reason_says_the_worker_is_not_running(self):
        reason = self.runner._bridge_restart_reason(None, None)
        self.assertIn("not running", reason)

    def test_no_reason_for_a_healthy_worker(self):
        self.add_process(42, self.worker_args())
        heartbeat = self.write_heartbeat()
        self.assertIsNone(self.runner._bridge_restart_reason(42, heartbeat))

    def test_reason_says_the_heartbeat_is_stale(self):
        self.add_process(42, self.worker_args())
        heartbeat = self.write_heartbeat(updated_at=self.now_epoch - 601)
        reason = self.runner._bridge_restart_reason(42, heartbeat)
        self.assertIn("stale", reason)

    def test_reason_says_the_heartbeat_pid_is_not_running(self):
        self.add_process(42, self.worker_args())
        heartbeat = self.write_heartbeat(pid=999)
        reason = self.runner._bridge_restart_reason(42, heartbeat)
        self.assertIn("999", reason)

    def test_reason_says_the_worker_is_stuck_when_the_network_worked(self):
        self.add_process(42, self.worker_args())
        heartbeat = self.write_heartbeat(
            failure_streak=3,
            last_ok_at=self.now_epoch - 601,
        )
        self.runner._github_ok = True
        reason = self.runner._bridge_restart_reason(42, heartbeat)
        self.assertIn("stuck", reason)

    def test_no_reason_for_a_stuck_worker_when_the_network_did_not_work(self):
        self.add_process(42, self.worker_args())
        heartbeat = self.write_heartbeat(
            failure_streak=3,
            last_ok_at=self.now_epoch - 601,
        )
        self.runner._github_ok = False
        self.assertIsNone(self.runner._bridge_restart_reason(42, heartbeat))

    def test_no_reason_when_the_worker_runs_without_a_heartbeat(self):
        self.add_process(42, self.worker_args())
        self.assertIsNone(self.runner._bridge_restart_reason(42, None))

    def fixed_start_command(self):
        return [
            "python",
            str(self.home / "deepseek-github-bridge" / "bridge.py"),
            "--repo",
            f"{OWNER}/deepseek-phone-bridge",
            "--owner",
            OWNER,
            "--enable-apk-build",
        ]

    def test_watchdog_starts_the_worker_when_it_is_not_running(self):
        reason = self.runner.watchdog()
        self.assertEqual(len(self.spawns), 1)
        argv, log_path = self.spawns[0]
        self.assertEqual(argv, self.fixed_start_command())
        self.assertEqual(log_path, self.home / "bridge.log")
        self.assertIn("not running", reason)

    def test_watchdog_restarts_the_worker_with_the_same_arguments(self):
        args = self.worker_args()
        self.add_process(42, args)
        self.write_heartbeat(updated_at=self.now_epoch - 601)
        self.runner.watchdog()
        self.assertIn((42, signal.SIGTERM), self.signals)
        self.assertEqual(len(self.spawns), 1)
        argv, _ = self.spawns[0]
        self.assertEqual(argv, args)

    def test_watchdog_kills_a_worker_that_ignores_sigterm(self):
        self.add_process(42, self.worker_args())
        self.write_heartbeat(updated_at=self.now_epoch - 601)
        self.ignore_term.add(42)
        self.runner.watchdog()
        self.assertIn((42, signal.SIGTERM), self.signals)
        self.assertIn((42, signal.SIGKILL), self.signals)

    def test_watchdog_leaves_a_worker_without_a_heartbeat_alone(self):
        self.add_process(42, self.worker_args())
        self.runner.watchdog()
        self.assertEqual(self.spawns, [])
        self.assertEqual(self.signals, [])

    def test_watchdog_never_pulls_the_bridge_checkout(self):
        self.add_process(42, self.worker_args())
        self.write_heartbeat(updated_at=self.now_epoch - 601)
        self.runner.watchdog()
        for args in self.fake.commands():
            self.assertNotIn("fetch", args)
            self.assertNotIn("merge", args)
            self.assertNotIn("pull", args)

    def test_watchdog_logs_the_restart_in_both_logs(self):
        self.add_process(42, self.worker_args())
        self.write_heartbeat(updated_at=self.now_epoch - 601)
        self.runner.watchdog()
        stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(WATCHDOG_NOW))
        for name in ("phone-runner.log", "bridge.log"):
            text = (self.home / name).read_text(encoding="utf-8")
            self.assertIn(stamp, text)
            self.assertIn("stale", text)
            self.assertIn("restart", text)

    def test_watchdog_waits_ten_minutes_between_restarts(self):
        self.add_process(42, self.worker_args())
        self.write_heartbeat(updated_at=self.now_epoch - 601)
        self.runner.watchdog()
        self.now_epoch += 300
        self.runner.watchdog()
        self.assertEqual(len(self.spawns), 1)

    def test_watchdog_restarts_again_after_ten_minutes(self):
        self.add_process(42, self.worker_args())
        self.write_heartbeat(updated_at=self.now_epoch - 601)
        self.runner.watchdog()
        self.now_epoch += 601
        self.runner.watchdog()
        self.assertEqual(len(self.spawns), 2)

    def test_watchdog_gives_up_after_three_restarts_in_an_hour(self):
        self.add_process(42, self.worker_args())
        self.write_heartbeat(updated_at=self.now_epoch - 601)
        for _ in range(3):
            self.runner.watchdog()
            self.now_epoch += 601
        self.assertEqual(len(self.spawns), 3)
        self.runner.watchdog()
        self.assertEqual(len(self.spawns), 3)
        for name in ("phone-runner.log", "bridge.log"):
            text = (self.home / name).read_text(encoding="utf-8")
            self.assertIn("gave up", text)

    def test_watchdog_gives_up_only_once(self):
        self.add_process(42, self.worker_args())
        self.write_heartbeat(updated_at=self.now_epoch - 601)
        for _ in range(3):
            self.runner.watchdog()
            self.now_epoch += 601
        self.runner.watchdog()
        self.runner.watchdog()
        text = (self.home / "phone-runner.log").read_text(encoding="utf-8")
        self.assertEqual(text.count("gave up"), 1)

    def test_watchdog_restarts_again_after_the_hour_is_over(self):
        self.add_process(42, self.worker_args())
        self.write_heartbeat(updated_at=self.now_epoch - 601)
        for _ in range(4):
            self.runner.watchdog()
            self.now_epoch += 601
        self.assertEqual(len(self.spawns), 3)
        self.now_epoch += 3601
        self.runner.watchdog()
        self.assertEqual(len(self.spawns), 4)

    def test_watchdog_pauses_while_the_stop_file_exists(self):
        (self.home / "STOP-phone-runner").write_text("", encoding="utf-8")
        self.runner.watchdog()
        self.assertEqual(self.spawns, [])

    def test_watchdog_pauses_while_a_stop_issue_is_open(self):
        self.fake.route(
            contains("--search", "STOP in:title"),
            json_result([{"title": "STOP the runner"}]),
        )
        self.runner.watchdog()
        self.assertEqual(self.spawns, [])

    def test_watchdog_starts_the_worker_when_no_stop_is_set(self):
        self.fake.route(contains("--search", "STOP in:title"), json_result([]))
        self.runner.watchdog()
        self.assertEqual(len(self.spawns), 1)

    def route_github_ok(self):
        self.fake.route(contains("--search", "STOP in:title"), json_result([]))
        self.fake.route(contains("--label", "phone-job"), json_result([]))

    def route_github_down(self):
        self.fake.route(
            contains("--search", "STOP in:title"),
            Result(returncode=1, stderr="network down"),
        )

    def test_poll_restarts_a_stuck_worker_when_the_github_call_worked(self):
        self.route_github_ok()
        self.add_process(42, self.worker_args())
        self.write_heartbeat(failure_streak=3, last_ok_at=self.now_epoch - 601)
        self.runner.poll()
        self.assertEqual(len(self.spawns), 1)

    def test_poll_does_not_restart_a_stuck_worker_when_the_github_call_failed(self):
        self.route_github_down()
        self.add_process(42, self.worker_args())
        self.write_heartbeat(failure_streak=3, last_ok_at=self.now_epoch - 601)
        self.runner.poll()
        self.assertEqual(self.spawns, [])

    def test_poll_does_not_start_the_worker_while_the_stop_file_exists(self):
        self.route_github_ok()
        (self.home / "STOP-phone-runner").write_text("", encoding="utf-8")
        self.runner.poll()
        self.assertEqual(self.spawns, [])

    def test_poll_starts_the_worker_when_it_is_not_running(self):
        self.route_github_ok()
        self.runner.poll()
        self.assertEqual(len(self.spawns), 1)

    def test_poll_marks_the_github_call_as_worked(self):
        self.route_github_ok()
        self.runner.poll()
        self.assertTrue(self.runner._github_ok)

    def test_poll_marks_the_github_call_as_failed(self):
        self.route_github_down()
        self.runner.poll()
        self.assertFalse(self.runner._github_ok)


class RunnerSelfUpdateTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.checkout = self.home / "repos" / "Opencode-" / "phone"
        self.checkout.mkdir(parents=True)
        self.runner_file = self.checkout / "phone_runner.py"
        self.runner_file.write_text("# the runner code\n", encoding="utf-8")
        self.fake = FakeRun()
        self.re_execs = []
        self.spawns = []
        self.runner = phone_runner.PhoneRunner(
            run=self.fake,
            home=self.home,
            sleep=lambda seconds: None,
            clock=lambda: 0,
            gh_retries=1,
            base_backoff=0,
            own_commit="run5678",
            spawn=self.fake_spawn,
            kill=self.fake_kill,
            runner_file=self.runner_file,
            re_exec=self.fake_re_exec,
        )

    def tearDown(self):
        self.temp.cleanup()

    def fake_spawn(self, argv, log_path):
        self.spawns.append((list(argv), Path(log_path)))
        return SimpleNamespace(pid=999, poll=lambda: None)

    def fake_kill(self, pid, sig):
        raise ProcessLookupError(pid)

    def fake_re_exec(self, path, args):
        self.re_execs.append((path, list(args)))

    def route_github_ok(self, jobs=()):
        self.fake.route(contains("--search", "STOP in:title"), json_result([]))
        self.fake.route(contains("--label", "phone-job"), json_result(list(jobs)))

    def route_checkout_commit(self, commit="abc1234"):
        self.fake.route(
            lambda args: args[:2] == ["git", "-C"] and "rev-parse" in args,
            Result(stdout=f"{commit}\n"),
        )

    def route_compile_failure(self):
        self.fake.route(
            lambda args: args[:3] == ["python3", "-m", "py_compile"],
            Result(returncode=1, stderr="SyntaxError: invalid syntax\n"),
        )

    def route_test_failure(self):
        self.fake.route(
            lambda args: args[:3] == ["python3", "-m", "py_compile"],
            Result(),
        )
        self.fake.route(
            lambda args: args[:2] == ["python3", "phone/test_phone_runner.py"],
            Result(returncode=1, stderr="FAILED (failures=1)\n"),
        )

    def write_new_runner_code(self):
        self.runner_file.write_text("# the new runner code\n", encoding="utf-8")

    def write_broken_runner_code(self):
        self.runner_file.write_text("def broken(:\n", encoding="utf-8")

    def runner_log(self):
        return (self.home / "phone-runner.log").read_text(encoding="utf-8")

    def test_runner_re_executes_when_the_checkout_differs(self):
        self.write_new_runner_code()
        self.assertTrue(self.runner.maybe_self_update())
        self.assertEqual(len(self.re_execs), 1)
        path, args = self.re_execs[0]
        self.assertEqual(path, sys.executable)
        self.assertEqual(args, [sys.executable] + list(sys.argv))

    def test_runner_checks_the_new_code_before_it_re_executes(self):
        self.write_new_runner_code()
        self.assertTrue(self.runner.maybe_self_update())
        compile_calls = self.fake.matching("python3", "-m", "py_compile")
        test_calls = self.fake.matching("python3", "phone/test_phone_runner.py")
        self.assertEqual(len(compile_calls), 1)
        self.assertEqual(len(test_calls), 1)
        checkout = self.home / "repos" / "Opencode-"
        self.assertEqual(self.fake.calls[-2][1], checkout)
        self.assertEqual(self.fake.calls[-1][1], checkout)

    def test_runner_gives_the_new_code_check_a_120_second_timeout(self):
        self.write_new_runner_code()
        self.runner.maybe_self_update()
        timeouts = [value for value in self.fake.timeouts if value is not None]
        self.assertEqual(timeouts, [120, 120])

    def test_runner_does_not_re_exec_when_the_new_code_does_not_compile(self):
        self.route_checkout_commit()
        self.route_compile_failure()
        self.write_broken_runner_code()
        self.assertFalse(self.runner.maybe_self_update())
        self.assertEqual(self.re_execs, [])
        self.assertIn(
            "runner update skipped: new code failed its check at abc1234",
            self.runner_log(),
        )

    def test_runner_does_not_run_the_tests_when_the_new_code_does_not_compile(self):
        self.route_compile_failure()
        self.write_broken_runner_code()
        self.runner.maybe_self_update()
        self.assertEqual(self.fake.matching("python3", "phone/test_phone_runner.py"), [])

    def test_runner_does_not_re_exec_when_the_new_code_fails_its_tests(self):
        self.route_checkout_commit()
        self.route_test_failure()
        self.write_new_runner_code()
        self.assertFalse(self.runner.maybe_self_update())
        self.assertEqual(self.re_execs, [])
        self.assertIn(
            "runner update skipped: new code failed its check at abc1234",
            self.runner_log(),
        )

    def test_runner_checks_the_new_code_twice_before_skipping_it(self):
        self.route_checkout_commit()
        self.write_new_runner_code()
        results = [False, True]
        self.runner._new_runner_code_passes = lambda: results.pop(0)
        self.runner.maybe_self_update()
        self.assertEqual(len(self.re_execs), 1)
        self.assertNotIn("runner update skipped", self.runner_log())

    def test_runner_does_not_re_exec_when_the_new_code_check_times_out(self):
        self.route_checkout_commit()
        self.fake.route(
            lambda args: args[:3] == ["python3", "-m", "py_compile"],
            subprocess.TimeoutExpired(cmd="python3 -m py_compile", timeout=120),
        )
        self.write_broken_runner_code()
        self.assertFalse(self.runner.maybe_self_update())
        self.assertEqual(self.re_execs, [])
        self.assertIn("runner update skipped", self.runner_log())

    def test_runner_keeps_running_the_old_code_after_a_skipped_update(self):
        self.route_compile_failure()
        old_hash = self.runner.own_source_hash
        self.write_broken_runner_code()
        self.assertFalse(self.runner.maybe_self_update())
        self.assertEqual(self.runner.own_source_hash, old_hash)
        self.assertNotEqual(
            self.runner.own_source_hash,
            phone_runner._file_hash(self.runner_file),
        )

    def test_runner_does_not_check_the_same_broken_file_twice(self):
        self.route_compile_failure()
        self.write_broken_runner_code()
        self.assertFalse(self.runner.maybe_self_update())
        self.assertFalse(self.runner.maybe_self_update())
        # Checked twice in the first sweep (9 Dec), never again after that.
        self.assertEqual(len(self.fake.matching("python3", "-m", "py_compile")), 2)
        self.assertEqual(self.re_execs, [])

    def test_runner_remembers_the_broken_file_hash(self):
        self.route_compile_failure()
        self.write_broken_runner_code()
        self.runner.maybe_self_update()
        state = json.loads(
            (self.home / "phone-runner-watchdog.json").read_text(encoding="utf-8")
        )
        self.assertIn(phone_runner._file_hash(self.runner_file), state["skipped_updates"])

    def test_runner_checks_a_different_file_after_a_skipped_update(self):
        self.route_compile_failure()
        self.write_broken_runner_code()
        self.runner.maybe_self_update()
        self.fake.routes = []
        self.write_new_runner_code()
        self.assertTrue(self.runner.maybe_self_update())
        self.assertEqual(len(self.re_execs), 1)
        # Two checks of the broken file, then one of the new file.
        self.assertEqual(len(self.fake.matching("python3", "-m", "py_compile")), 3)

    def test_runner_does_not_re_exec_when_the_checkout_is_the_same(self):
        self.assertFalse(self.runner.maybe_self_update())
        self.assertEqual(self.re_execs, [])

    def test_runner_does_not_re_exec_when_it_does_not_run_from_the_checkout(self):
        other = self.home / "phone" / "phone_runner.py"
        other.parent.mkdir(parents=True)
        other.write_text("# the runner code\n", encoding="utf-8")
        runner = phone_runner.PhoneRunner(
            run=self.fake,
            home=self.home,
            sleep=lambda seconds: None,
            own_commit="run5678",
            spawn=self.fake_spawn,
            kill=self.fake_kill,
            runner_file=other,
            re_exec=self.fake_re_exec,
        )
        self.write_new_runner_code()
        self.assertFalse(runner.maybe_self_update())
        self.assertEqual(self.re_execs, [])

    def test_runner_releases_the_lock_before_it_re_executes(self):
        self.assertTrue(self.runner.acquire_lock())
        self.write_new_runner_code()
        self.runner.maybe_self_update()
        self.assertFalse(self.runner.lock_file.exists())

    def test_runner_logs_the_update(self):
        self.write_new_runner_code()
        self.runner.maybe_self_update()
        text = (self.home / "phone-runner.log").read_text(encoding="utf-8")
        self.assertIn("runner update", text)

    def test_poll_re_executes_the_runner_when_no_job_is_running(self):
        self.route_github_ok()
        self.write_new_runner_code()
        self.runner.poll()
        self.assertEqual(len(self.re_execs), 1)

    def test_poll_self_updates_after_a_sweep_pulls_new_code(self):
        self.runner.now = lambda: datetime(2026, 12, 6, 20, 0, tzinfo=timezone.utc)
        self.route_github_ok()
        for repo in phone_runner.ALLOWED_REPOS:
            self.fake.route(
                lambda args, repo=repo: args[:3] == ["gh", "pr", "list"]
                and f"{OWNER}/{repo}" in args,
                json_result([]),
            )

        def pull(repo):
            if repo == "Opencode-":
                self.write_new_runner_code()
            return "ok"

        self.runner.sync_repo = pull
        self.runner.poll()
        self.assertEqual(len(self.re_execs), 1)

    def test_poll_does_not_re_executes_while_a_job_is_running(self):
        self.route_github_ok(
            jobs=[
                {
                    "number": 61,
                    "body": "JOB: status",
                    "author": {"login": OWNER},
                    "labels": [{"name": "phone-job"}],
                }
            ]
        )
        self.write_new_runner_code()
        self.runner.poll()
        self.assertEqual(self.re_execs, [])


class ShellParseTest(unittest.TestCase):
    def test_parse_shell_job_reads_the_fields_and_the_script(self):
        fields, script, problem = phone_runner.parse_shell_job(
            "JOB: shell\n"
            "CWD: ~/repos/Opencode-\n"
            "TIMEOUT: 60\n"
            "BACKGROUND: yes\n"
            "WHY: count the files\n"
            "```sh\n"
            "ls -1\n"
            "```\n"
        )
        self.assertIsNone(problem)
        self.assertEqual(fields["CWD"], "~/repos/Opencode-")
        self.assertEqual(fields["TIMEOUT"], "60")
        self.assertEqual(fields["BACKGROUND"], "yes")
        self.assertEqual(fields["WHY"], "count the files")
        self.assertEqual(script, "ls -1")

    def test_parse_shell_job_ignores_field_lines_inside_the_script(self):
        fields, script, problem = phone_runner.parse_shell_job(
            "JOB: shell\n"
            "CWD: /tmp\n"
            "WHY: test the parser\n"
            "```sh\n"
            "CWD: /etc\n"
            "WHY: not a field\n"
            "```\n"
        )
        self.assertIsNone(problem)
        self.assertEqual(fields["CWD"], "/tmp")
        self.assertEqual(fields["WHY"], "test the parser")
        self.assertIn("CWD: /etc", script)
        self.assertIn("WHY: not a field", script)

    def test_parse_shell_job_accepts_the_claude_footer_after_the_block(self):
        fields, script, problem = phone_runner.parse_shell_job(
            "JOB: shell\nWHY: listen\n```sh\necho hi\n```\n\n---\n"
            "_Generated by [Claude Code](https://claude.ai/code)_"
        )
        self.assertIsNone(problem)
        self.assertEqual(script, "echo hi")

    def test_parse_shell_job_refuses_other_text_after_the_block(self):
        for tail in ("\nrm -rf /\n",
                     "\n---\n_Generated by [Claude Code](https://claude.ai/code)_\nrm -rf /\n",
                     "\n---\n"):
            _fields, _script, problem = phone_runner.parse_shell_job(
                "JOB: shell\nWHY: listen\n```sh\necho hi\n```" + tail)
            self.assertEqual(problem, "unexpected text after the fenced sh block", tail)

    def test_parse_shell_job_refuses_a_body_without_a_script(self):
        _fields, _script, problem = phone_runner.parse_shell_job(
            "JOB: shell\nWHY: run nothing\n"
        )
        self.assertIsNotNone(problem)

    def test_parse_shell_job_refuses_an_unclosed_block(self):
        _fields, _script, problem = phone_runner.parse_shell_job(
            "JOB: shell\nWHY: run something\n```sh\nls\n"
        )
        self.assertIsNotNone(problem)

    def test_parse_shell_job_refuses_a_second_block(self):
        _fields, _script, problem = phone_runner.parse_shell_job(
            "JOB: shell\nWHY: run something\n```sh\nls\n```\n```sh\nrm -rf /\n```\n"
        )
        self.assertIsNotNone(problem)

    def test_parse_shell_job_refuses_a_body_that_is_not_a_shell_job(self):
        _fields, _script, problem = phone_runner.parse_shell_job(
            "JOB: sync\nREPO: apccs\n"
        )
        self.assertIsNotNone(problem)

    def test_parse_shell_job_refuses_an_empty_script(self):
        _fields, _script, problem = phone_runner.parse_shell_job(
            "JOB: shell\nWHY: run nothing\n```sh\n\n```\n"
        )
        self.assertIsNotNone(problem)

    def test_redact_shell_hides_tokens_environment_values_addresses_and_emails(self):
        text = (
            "token ghp_FakeTokenValue1234567890abcdefghij\n"
            "pat github_pat_FakePatValue1234567890\n"
            "secret MY_API_KEY=fakeKeyValue\n"
            "other OPENAI_TOKEN: fakeTokenValue\n"
            "address 10.1.2.3\n"
            "address6 2001:0db8:85a3:0000:0000:8a2e:0370:7334\n"
            "mail someone@example.com\n"
        )
        redacted = phone_runner._redact_shell(text)
        for secret in (
            "ghp_FakeTokenValue1234567890abcdefghij",
            "github_pat_FakePatValue1234567890",
            "fakeKeyValue",
            "fakeTokenValue",
            "10.1.2.3",
            "2001:0db8:85a3:0000:0000:8a2e:0370:7334",
            "someone@example.com",
        ):
            self.assertNotIn(secret, redacted)
        self.assertIn("[redacted]", redacted)

    def test_redact_shell_keeps_ordinary_output(self):
        text = "built 3 files in 12.5s at 12:34:56\n"
        self.assertEqual(phone_runner._redact_shell(text), text)

    def test_redact_shell_hides_a_token_split_across_a_line(self):
        text = "token ghp_\nFakeTokenValue1234567890\n"
        redacted = phone_runner._redact_shell(text)
        self.assertNotIn("ghp_", redacted)
        self.assertNotIn("FakeTokenValue1234567890", redacted)

    def test_redact_shell_hides_a_bare_token_prefix_at_the_end_of_a_line(self):
        redacted = phone_runner._redact_shell("prefix ghp_\nnext line\n")
        self.assertNotIn("ghp_", redacted)

    def test_redact_shell_hides_a_token_split_across_a_line_with_spaces(self):
        text = "token ghp_   \nFakeTokenValue1234567890\n"
        redacted = phone_runner._redact_shell(text)
        self.assertNotIn("ghp_", redacted)
        self.assertNotIn("FakeTokenValue1234567890", redacted)

    def test_redact_shell_hides_a_bare_token_prefix_anywhere(self):
        redacted = phone_runner._redact_shell("token ghp_ value\n")
        self.assertNotIn("ghp_", redacted)

    def test_redact_shell_hides_mixed_case_named_secrets(self):
        text = "my_key=fakeKeyValue\nApi_Token: fakeTokenValue\n"
        redacted = phone_runner._redact_shell(text)
        self.assertNotIn("fakeKeyValue", redacted)
        self.assertNotIn("fakeTokenValue", redacted)
        self.assertIn("[redacted]", redacted)


class FakeShellProcess:
    def __init__(self, output="", returncode=0, pid=4242, timeout_times=0):
        self.output = output
        self.returncode = returncode
        self.pid = pid
        self.timeout_times = timeout_times
        self.timeouts = []
        self.communicated = 0
        self.stdout = io.StringIO(output)

    def communicate(self, timeout=None):
        self.timeouts.append(timeout)
        self.communicated += 1
        if self.timeout_times > 0:
            self.timeout_times -= 1
            raise subprocess.TimeoutExpired(cmd="bash", timeout=timeout)
        return self.output, None


class ShellJobTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.proc = Path(self.temp.name) / "proc"
        self.proc.mkdir()
        self.fake = FakeRun()
        self.fixed_now = phone_runner._parse_time("2026-12-06T10:00:00Z")
        self.access_folder = self.home / "storage" / "shared" / "code_requests"
        self.access_folder.mkdir(parents=True)
        self.next_processes = []
        self.popen_calls = []
        self.killpg_calls = []
        self.clock_value = 0.0
        self.runner = phone_runner.PhoneRunner(
            run=self.fake,
            home=self.home,
            sleep=lambda seconds: None,
            clock=self.fake_clock,
            now=lambda: self.fixed_now,
            gh_retries=1,
            base_backoff=0,
            proc_root=self.proc,
            shell_popen=self.fake_popen,
            shell_killpg=self.fake_killpg,
        )
        self.runner.spawn = lambda args, log_path: SimpleNamespace(pid=None)

    def tearDown(self):
        # Let background output threads finish before the folder goes, or they
        # race the cleanup ("Directory not empty", about 1 run in 6 on 9 Dec).
        for thread in list(getattr(self.runner, "background_threads", [])):
            thread.join(timeout=10)
        self.temp.cleanup()

    def fake_clock(self):
        self.clock_value += 0.5
        return self.clock_value

    def fake_popen(self, args, **kwargs):
        self.popen_calls.append((list(args), dict(kwargs)))
        return self.next_processes.pop(0)

    def fake_killpg(self, pgid, sig):
        self.killpg_calls.append((pgid, sig))

    def shell_body(self, script="echo hi", why="check the phone", cwd=None, timeout=None, background=None):
        lines = ["JOB: shell"]
        if cwd is not None:
            lines.append(f"CWD: {cwd}")
        if timeout is not None:
            lines.append(f"TIMEOUT: {timeout}")
        if background is not None:
            lines.append(f"BACKGROUND: {background}")
        if why is not None:
            lines.append(f"WHY: {why}")
        lines.append("```sh")
        lines.append(script)
        lines.append("```")
        return "\n".join(lines) + "\n"

    def shell_issue(self, body=None, number=12, author=OWNER, repo="workflows", labels=("phone-job",)):
        return {
            "number": number,
            "body": self.shell_body() if body is None else body,
            "author": {"login": author},
            "repo": repo,
            "labels": [{"name": name} for name in labels],
        }

    def write_access(self, **overrides):
        payload = {
            "schema": 1,
            "shell_enabled": True,
            "allowed_authors": [OWNER],
            "updated_at": "2026-12-06T10:00:00Z",
            "updated_by": "Folder Agent app",
        }
        payload.update(overrides)
        (self.access_folder / "bot-access.json").write_text(json.dumps(payload), encoding="utf-8")

    def add_process(self, output="hello\n", returncode=0, pid=4242, timeout_times=0):
        process = FakeShellProcess(output=output, returncode=returncode, pid=pid, timeout_times=timeout_times)
        self.next_processes.append(process)
        return process

    def access_log(self):
        path = self.access_folder / "bot-access-log.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def audit_log(self):
        return (self.home / "phone-shell-audit.log").read_text(encoding="utf-8").splitlines()

    def test_missing_access_file_means_on_and_owner_only(self):
        access = self.runner._read_shell_access()
        self.assertTrue(access["enabled"])
        self.assertEqual(access["allowed"], {OWNER.lower()})

    def test_invalid_access_file_turns_shell_off_and_logs_once(self):
        (self.access_folder / "bot-access.json").write_text("not json", encoding="utf-8")
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            access = self.runner._read_shell_access()
        self.assertFalse(access["enabled"])
        self.assertIn("bot-access.json", stream.getvalue())
        self.assertIn("off", stream.getvalue())

    def test_unreadable_access_file_turns_shell_off(self):
        (self.access_folder / "bot-access.json").mkdir()
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            access = self.runner._read_shell_access()
        self.assertFalse(access["enabled"])
        self.assertIn("off", stream.getvalue())

    def test_missing_allowed_authors_falls_back_to_owner(self):
        (self.access_folder / "bot-access.json").write_text(
            json.dumps({"schema": 1, "shell_enabled": True}),
            encoding="utf-8",
        )
        access = self.runner._read_shell_access()
        self.assertTrue(access["enabled"])
        self.assertEqual(access["allowed"], {OWNER.lower()})

    def test_allowed_authors_is_read(self):
        self.write_access(allowed_authors=["someone-else"])
        access = self.runner._read_shell_access()
        self.assertEqual(access["allowed"], {"someone-else"})

    def test_shell_enabled_false_is_off(self):
        self.write_access(shell_enabled=False)
        access = self.runner._read_shell_access()
        self.assertFalse(access["enabled"])

    def test_shell_disabled_refuses_with_a_comment(self):
        self.write_access(shell_enabled=False)
        result = self.runner.job_shell(self.shell_issue())
        self.assertIn("shell is switched off in the Folder Agent app", result)
        self.assertEqual(self.popen_calls, [])
        self.assertEqual(self.access_log()[-1]["event"], "refused")
        self.assertEqual(self.access_log()[-1]["reason"], "shell off")

    def test_shell_refuses_an_author_who_is_not_allowed(self):
        self.write_access(allowed_authors=["someone-else"])
        result = self.runner.job_shell(self.shell_issue(author="intruder"))
        self.assertIn("not allowed", result)
        self.assertEqual(self.popen_calls, [])
        self.assertEqual(self.access_log()[-1]["reason"], "not allowed")

    def test_shell_allows_an_author_on_the_list(self):
        self.write_access(allowed_authors=["some-bot"])
        self.add_process(output="ok\n")
        result = self.runner.job_shell(self.shell_issue(author="some-bot"))
        self.assertIn("exit 0", result)
        self.assertEqual(len(self.popen_calls), 1)

    def test_shell_refuses_the_public_repository(self):
        result = self.runner.job_shell(self.shell_issue(repo="Opencode-"))
        self.assertIn("workflows", result)
        self.assertEqual(self.popen_calls, [])
        self.assertEqual(self.access_log()[-1]["reason"], "wrong repo")

    def test_shell_refuses_a_job_without_why(self):
        result = self.runner.job_shell(self.shell_issue(body=self.shell_body(why=None)))
        self.assertIn("WHY", result)
        self.assertEqual(self.popen_calls, [])
        self.assertEqual(self.access_log()[-1]["reason"], "no WHY")

    def test_shell_refuses_a_job_without_a_script(self):
        result = self.runner.job_shell(self.shell_issue(body="JOB: shell\nWHY: no script here\n"))
        self.assertIn("bad format", result)
        self.assertEqual(self.popen_calls, [])
        self.assertEqual(self.access_log()[-1]["reason"], "bad format")

    def test_list_jobs_requires_the_phone_job_label_for_shell(self):
        self.fake.route(contains("--label", "phone-job"), json_result([
            {"number": 1, "body": self.shell_body(), "author": {"login": "some-bot"}, "labels": [{"name": "phone-job"}]},
            {"number": 2, "body": self.shell_body(), "author": {"login": "some-bot"}, "labels": []},
        ]))
        jobs = self.runner.list_jobs()
        self.assertEqual([job["number"] for job in jobs], [1])

    def test_list_jobs_includes_shell_from_another_author(self):
        self.fake.route(contains("--label", "phone-job"), json_result([
            {"number": 3, "body": self.shell_body(), "author": {"login": "some-bot"}, "labels": [{"name": "phone-job"}]},
        ]))
        jobs = self.runner.list_jobs()
        self.assertEqual([job["number"] for job in jobs], [3])

    def test_timeout_defaults_to_300_and_caps_at_1800(self):
        self.assertEqual(phone_runner.PhoneRunner._shell_timeout(None), 300)
        self.assertEqual(phone_runner.PhoneRunner._shell_timeout("lots"), 300)
        self.assertEqual(phone_runner.PhoneRunner._shell_timeout("10"), 10)
        self.assertEqual(phone_runner.PhoneRunner._shell_timeout("99999"), 1800)

    def test_shell_runs_bash_login_with_the_script_and_cwd(self):
        self.add_process()
        result = self.runner.job_shell(self.shell_issue(
            body=self.shell_body(script="echo hi", cwd="~/repos/Opencode-"),
        ))
        args, kwargs = self.popen_calls[0]
        self.assertEqual(args, ["bash", "-lc", "echo hi"])
        self.assertEqual(Path(kwargs["cwd"]), self.home / "repos" / "Opencode-")
        self.assertIn("exit 0", result)

    def test_shell_comment_has_exit_code_duration_and_output(self):
        self.add_process(output="hello\n", returncode=3)
        result = self.runner.job_shell(self.shell_issue())
        self.assertIn("exit 3", result)
        self.assertIn("0.5s", result)
        self.assertIn("hello", result)

    def test_shell_writes_the_full_output_to_the_log(self):
        output = "first\n" + ("x" * 70000) + "\nlast\n"
        self.add_process(output=output)
        self.runner.job_shell(self.shell_issue(number=12))
        log = (self.home / "phone-shell-logs" / "12.log").read_text(encoding="utf-8")
        self.assertIn("first", log)
        self.assertIn("last", log)
        self.assertIn("x" * 70000, log)

    def test_shell_comment_uses_only_the_last_60kb(self):
        output = "HEAD-MARKER\n" + ("y" * 70000) + "\nTAIL-MARKER\n"
        self.add_process(output=output)
        result = self.runner.job_shell(self.shell_issue())
        self.assertIn("TAIL-MARKER", result)
        self.assertNotIn("HEAD-MARKER", result)

    def test_timeout_kills_the_whole_process_group(self):
        self.add_process(output="partial\n", returncode=-9, pid=777, timeout_times=1)
        result = self.runner.job_shell(self.shell_issue(body=self.shell_body(timeout="5")))
        self.assertEqual(self.killpg_calls, [(777, signal.SIGKILL)])
        self.assertIn("timed out", result)
        self.assertIn("partial", result)

    def test_timeout_defaults_to_300_for_the_process(self):
        process = self.add_process()
        self.runner.job_shell(self.shell_issue())
        self.assertEqual(process.timeouts, [300])

    def test_timeout_field_is_capped_at_1800(self):
        process = self.add_process()
        self.runner.job_shell(self.shell_issue(body=self.shell_body(timeout="99999")))
        self.assertEqual(process.timeouts, [1800])

    def test_background_runs_nohup_and_replies_with_pid_and_log_path(self):
        process = self.add_process(pid=555)
        result = self.runner.job_shell(self.shell_issue(number=21, body=self.shell_body(background="yes")))
        args, _kwargs = self.popen_calls[0]
        self.assertEqual(args[:3], ["nohup", "bash", "-lc"])
        self.assertIn("555", result)
        self.assertIn(str(self.home / "phone-shell-logs" / "21.log"), result)
        self.assertEqual(process.timeouts, [])
        self.assertIn("exit=running", self.audit_log()[-1])

    def background_jobs(self):
        path = self.home / "phone-shell-background.json"
        if not path.exists():
            return []
        return json.loads(path.read_text(encoding="utf-8"))

    def wait_for_background_output(self):
        for thread in list(self.runner.background_threads):
            thread.join(timeout=10)

    def test_background_output_is_redacted_before_it_reaches_the_log(self):
        self.add_process(
            output="ghp_FakeTokenValue1234567890\nmail user@example.com\nkey=10.1.2.3\n",
            pid=987654321,
        )
        self.runner.job_shell(self.shell_issue(number=21, body=self.shell_body(background="yes")))
        self.wait_for_background_output()
        log = (self.home / "phone-shell-logs" / "21.log").read_text(encoding="utf-8")
        self.assertNotIn("ghp_FakeTokenValue1234567890", log)
        self.assertNotIn("user@example.com", log)
        self.assertNotIn("10.1.2.3", log)
        self.assertIn("[redacted]", log)

    def test_background_job_is_recorded_with_its_pid_and_process_group(self):
        pid = os.getpid()
        self.add_process(pid=pid)
        self.runner.job_shell(self.shell_issue(number=21, body=self.shell_body(background="yes")))
        jobs = self.background_jobs()
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["pid"], pid)
        self.assertEqual(jobs[0]["pgid"], os.getpgid(pid))
        self.assertEqual(jobs[0]["issue"], 21)
        self.assertEqual(jobs[0]["author"], OWNER)

    def test_background_group_is_killed_when_stop_is_set(self):
        pid = os.getpid()
        self.add_process(pid=pid)
        self.runner.job_shell(self.shell_issue(number=21, body=self.shell_body(background="yes")))
        (self.home / "STOP-phone-runner").write_text("stop", encoding="utf-8")
        self.runner.poll()
        self.assertEqual(self.killpg_calls, [(os.getpgid(pid), signal.SIGKILL)])
        self.assertEqual(self.background_jobs(), [])
        events = self.access_log()
        self.assertEqual(events[-1]["event"], "finished")
        self.assertEqual(events[-1]["reason"], "stopped")

    def test_background_group_is_killed_when_shell_is_switched_off(self):
        pid = os.getpid()
        self.add_process(pid=pid)
        self.runner.job_shell(self.shell_issue(number=21, body=self.shell_body(background="yes")))
        self.write_access(shell_enabled=False)
        result = self.runner.job_shell(self.shell_issue(number=22))
        self.assertIn("switched off", result)
        self.assertEqual(self.killpg_calls, [(os.getpgid(pid), signal.SIGKILL)])
        self.assertEqual(self.background_jobs(), [])
        events = self.access_log()
        self.assertEqual(events[-1]["event"], "finished")
        self.assertEqual(events[-1]["reason"], "stopped")

    def test_poll_kills_background_groups_when_the_app_switches_shell_off(self):
        pid = os.getpid()
        self.add_process(pid=pid)
        self.runner.job_shell(self.shell_issue(number=21, body=self.shell_body(background="yes")))
        self.write_access(shell_enabled=False)
        self.fixed_now = phone_runner._parse_time("2026-12-06T20:00:00Z")
        self.runner.poll()
        self.assertEqual(self.killpg_calls, [(os.getpgid(pid), signal.SIGKILL)])
        self.assertEqual(self.background_jobs(), [])

    def test_a_background_job_that_exits_on_its_own_is_pruned_and_not_reported_stopped(self):
        self.add_process(pid=987654321)
        self.runner.job_shell(self.shell_issue(number=21, body=self.shell_body(background="yes")))
        self.wait_for_background_output()
        self.assertEqual(self.background_jobs(), [])
        (self.home / "STOP-phone-runner").write_text("stop", encoding="utf-8")
        self.runner.poll()
        self.assertEqual(self.killpg_calls, [])
        self.assertFalse(
            any(event.get("reason") == "stopped" for event in self.access_log())
        )

    def test_a_stale_background_entry_is_not_killed_or_reported_stopped(self):
        self.runner._write_background_jobs([
            {"pid": 987654321, "pgid": 987654321, "issue": 21, "author": OWNER},
        ])
        (self.home / "STOP-phone-runner").write_text("stop", encoding="utf-8")
        self.runner.poll()
        self.assertEqual(self.killpg_calls, [])
        self.assertEqual(self.background_jobs(), [])
        self.assertFalse(
            any(event.get("reason") == "stopped" for event in self.access_log())
        )

    def test_background_output_reaps_the_process_before_pruning(self):
        polled = []

        class ReapingProcess(FakeShellProcess):
            def poll(self):
                polled.append(True)
                return 0

        self.runner._write_background_jobs([
            {"pid": 987654321, "pgid": 987654321, "issue": 21, "author": OWNER},
        ])
        process = ReapingProcess(output="hi\n", pid=987654321)
        self.runner._write_background_output(process, self.home / "phone-shell-logs" / "21.log")
        self.assertTrue(polled)
        self.assertEqual(self.background_jobs(), [])

    def test_a_recycled_pid_in_a_different_group_is_not_killed(self):
        pid = os.getpid()
        self.runner._write_background_jobs([
            {"pid": pid, "pgid": pid + 1, "issue": 21, "author": OWNER},
        ])
        with mock.patch.object(phone_runner.os, "getpgid", return_value=pid + 2):
            self.runner._kill_background_jobs()
        self.assertEqual(self.killpg_calls, [])
        self.assertEqual(self.background_jobs(), [])
        self.assertFalse(any(event.get("reason") == "stopped" for event in self.access_log()))

    def test_the_runner_kills_background_groups_when_it_exits(self):
        pid = os.getpid()
        self.add_process(pid=pid)
        self.runner.job_shell(self.shell_issue(number=21, body=self.shell_body(background="yes")))
        self.fixed_now = phone_runner._parse_time("2026-12-06T20:00:00Z")

        def stop_the_runner(_seconds):
            raise KeyboardInterrupt()

        self.runner.sleep = stop_the_runner
        with self.assertRaises(KeyboardInterrupt):
            self.runner.run_forever()
        self.assertEqual(self.killpg_calls, [(os.getpgid(pid), signal.SIGKILL)])
        self.assertEqual(self.background_jobs(), [])

    def test_sigterm_handler_kills_recorded_background_groups(self):
        pid = os.getpid()
        self.add_process(pid=pid)
        self.runner.job_shell(self.shell_issue(number=21, body=self.shell_body(background="yes")))
        with self.assertRaises(SystemExit):
            self.runner._handle_sigterm(signal.SIGTERM, None)
        self.assertEqual(self.killpg_calls, [(os.getpgid(pid), signal.SIGKILL)])
        self.assertEqual(self.background_jobs(), [])

    def test_run_forever_installs_a_sigterm_handler(self):
        calls = []

        def fake_signal(signum, handler):
            calls.append((signum, handler))
            return None

        def stop_the_runner(_seconds):
            raise KeyboardInterrupt()

        self.runner.sleep = stop_the_runner
        with mock.patch.object(phone_runner.signal, "signal", side_effect=fake_signal):
            with self.assertRaises(KeyboardInterrupt):
                self.runner.run_forever()
        self.assertTrue(
            any(
                signum == signal.SIGTERM and handler == self.runner._handle_sigterm
                for signum, handler in calls
            )
        )

    def test_invalid_access_file_turns_the_toggle_off(self):
        (self.access_folder / "bot-access.json").write_text("not json", encoding="utf-8")
        self.assertTrue(self.runner._shell_toggle_is_off())

    def test_unreadable_access_file_turns_the_toggle_off(self):
        (self.access_folder / "bot-access.json").mkdir()
        self.assertTrue(self.runner._shell_toggle_is_off())

    def test_missing_access_file_leaves_the_toggle_on(self):
        self.assertFalse(self.runner._shell_toggle_is_off())

    def test_poll_kills_background_groups_when_the_access_file_is_corrupt(self):
        pid = os.getpid()
        self.add_process(pid=pid)
        self.runner.job_shell(self.shell_issue(number=21, body=self.shell_body(background="yes")))
        (self.access_folder / "bot-access.json").write_text("not json", encoding="utf-8")
        self.fixed_now = phone_runner._parse_time("2026-12-06T20:00:00Z")
        self.runner.poll()
        self.assertEqual(self.killpg_calls, [(os.getpgid(pid), signal.SIGKILL)])
        self.assertEqual(self.background_jobs(), [])

    def test_audit_line_has_the_job_details(self):
        self.add_process(returncode=0)
        self.runner.job_shell(self.shell_issue(number=12, author=OWNER))
        line = self.audit_log()[-1]
        self.assertIn("issue=12", line)
        self.assertIn(f"author={OWNER}", line)
        self.assertIn(hashlib.sha256(b"echo hi").hexdigest(), line)
        self.assertIn("exit=0", line)
        self.assertIn("duration=0.50s", line)

    def test_access_log_granted_and_finished_events(self):
        self.add_process(returncode=0)
        self.runner.job_shell(self.shell_issue(number=12, author=OWNER, body=self.shell_body(why="look around")))
        events = self.access_log()
        self.assertEqual([event["event"] for event in events], ["granted", "finished"])
        granted, finished = events
        self.assertEqual(granted["issue"], 12)
        self.assertEqual(granted["author"], OWNER)
        self.assertEqual(granted["why"], "look around")
        self.assertEqual(granted["sha256"], hashlib.sha256(b"echo hi").hexdigest())
        self.assertIn("echo hi", granted["script"])
        self.assertEqual(finished["exit_code"], 0)
        self.assertIn("duration", finished)

    def test_access_log_redacts_the_script_preview(self):
        with mock.patch.dict(os.environ, {"MY_SECRET_TOKEN": "topsecretvalue"}):
            self.add_process()
            self.runner.job_shell(self.shell_issue(body=self.shell_body(script="echo topsecretvalue ghp_abcdef")))
        granted = self.access_log()[0]
        self.assertNotIn("topsecretvalue", granted["script"])
        self.assertNotIn("ghp_abcdef", granted["script"])

    def test_shell_output_redacts_tokens_env_ips_and_emails(self):
        text = "ghp_abcdef github_pat_xyz topsecretvalue 10.1.2.3 2001:db8::1 user@example.com"
        with mock.patch.dict(os.environ, {"MY_SECRET_TOKEN": "topsecretvalue"}):
            self.add_process(output=text)
            result = self.runner.job_shell(self.shell_issue())
        for secret in ("ghp_abcdef", "github_pat_xyz", "topsecretvalue", "10.1.2.3", "2001:db8::1", "user@example.com"):
            self.assertNotIn(secret, result)
        self.assertIn("[redacted]", result)
        log = (self.home / "phone-shell-logs" / "12.log").read_text(encoding="utf-8")
        self.assertNotIn("topsecretvalue", log)

    def test_access_log_keeps_the_last_1000_lines(self):
        path = self.access_folder / "bot-access-log.jsonl"
        path.write_text(
            "".join(json.dumps({"event": "old", "n": n}) + "\n" for n in range(1005)),
            encoding="utf-8",
        )
        self.runner._append_access_log({"event": "new"})
        lines = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1000)
        self.assertEqual(json.loads(lines[-1])["event"], "new")
        self.assertNotIn('"n": 0', lines[0])

    def test_status_shows_shell_state_and_allowed_accounts(self):
        self.write_access(shell_enabled=True, allowed_authors=["some-bot"])
        result = self.runner.job_status({})
        self.assertIn("Shell: on", result)
        self.assertIn("some-bot", result)

    def test_status_shows_shell_off(self):
        self.write_access(shell_enabled=False)
        result = self.runner.job_status({})
        self.assertIn("Shell: off", result)

    def test_status_shows_the_last_five_audit_lines(self):
        path = self.home / "phone-shell-audit.log"
        path.write_text("".join(f"audit line {n}\n" for n in range(1, 7)), encoding="utf-8")
        result = self.runner.job_status({})
        self.assertIn("audit line 6", result)
        self.assertIn("audit line 2", result)
        self.assertNotIn("audit line 1", result)

    def test_stop_file_prevents_a_shell_job(self):
        (self.home / "STOP-phone-runner").write_text("stop", encoding="utf-8")
        self.fake.route(contains("--label", "phone-job"), json_result([
            {"number": 12, "body": self.shell_body(), "author": {"login": OWNER}, "labels": [{"name": "phone-job"}]},
        ]))
        self.assertIsNone(self.runner.process_next_job())
        self.assertEqual(self.popen_calls, [])

    def test_shell_job_comments_and_closes(self):
        self.add_process(output="ok\n")
        self.runner.process_job(self.shell_issue(number=12))
        comments = self.fake.matching("gh", "issue", "comment", "12")
        self.assertEqual(len(comments), 1)
        self.assertIn("ok", comments[0][comments[0].index("--body") + 1])
        self.assertEqual(len(self.fake.matching("gh", "issue", "close", "12")), 1)

    def test_empty_allowed_authors_falls_back_to_owner(self):
        self.write_access(allowed_authors=[])
        access = self.runner._read_shell_access()
        self.assertEqual(access["allowed"], {OWNER.lower()})

    def test_shell_allows_the_owner_with_an_empty_allowed_authors_list(self):
        self.write_access(allowed_authors=[])
        self.add_process()
        result = self.runner.job_shell(self.shell_issue(author=OWNER))
        self.assertIn("exit 0", result)

    def test_shell_refuses_an_issue_without_the_phone_job_label(self):
        self.add_process()
        result = self.runner.job_shell(self.shell_issue(labels=()))
        self.assertIn("phone-job", result)
        self.assertEqual(self.popen_calls, [])
        self.assertEqual(self.access_log()[-1]["reason"], "bad format")

    def test_a_symlinked_job_log_is_refused_and_the_target_is_unchanged(self):
        target = self.home / "target.txt"
        target.write_text("original\n", encoding="utf-8")
        log_dir = self.home / "phone-shell-logs"
        log_dir.mkdir()
        (log_dir / "12.log").symlink_to(target)
        self.add_process(output="secret output\n")
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            result = self.runner.job_shell(self.shell_issue(number=12))
        self.assertEqual(target.read_text(encoding="utf-8"), "original\n")
        self.assertIn("symlink", result)
        self.assertIn("symlink", stream.getvalue())
        self.assertEqual(self.popen_calls, [])

    def test_a_symlinked_log_folder_is_refused_and_the_target_is_unchanged(self):
        target_dir = self.home / "elsewhere"
        target_dir.mkdir()
        (target_dir / "12.log").write_text("original\n", encoding="utf-8")
        (self.home / "phone-shell-logs").symlink_to(target_dir)
        self.add_process(output="secret output\n")
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            result = self.runner.job_shell(self.shell_issue(number=12))
        self.assertEqual((target_dir / "12.log").read_text(encoding="utf-8"), "original\n")
        self.assertIn("symlink", result)
        self.assertEqual(self.popen_calls, [])

    def test_a_symlinked_audit_log_is_refused_and_the_target_is_unchanged(self):
        target = self.home / "audit-target.txt"
        target.write_text("original\n", encoding="utf-8")
        (self.home / "phone-shell-audit.log").symlink_to(target)
        self.add_process()
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.runner.job_shell(self.shell_issue())
        self.assertEqual(target.read_text(encoding="utf-8"), "original\n")
        self.assertIn("symlink", stream.getvalue())

    def test_a_symlinked_access_log_is_refused_and_the_target_is_unchanged(self):
        target = self.home / "access-target.txt"
        target.write_text("original\n", encoding="utf-8")
        (self.access_folder / "bot-access-log.jsonl").symlink_to(target)
        self.add_process()
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.runner.job_shell(self.shell_issue())
        self.assertEqual(target.read_text(encoding="utf-8"), "original\n")
        self.assertIn("symlink", stream.getvalue())

    def test_a_symlinked_background_file_is_refused_and_the_target_is_unchanged(self):
        target = self.home / "background-target.json"
        target.write_text("original\n", encoding="utf-8")
        (self.home / "phone-shell-background.json").symlink_to(target)
        self.add_process(pid=987654321)
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.runner.job_shell(self.shell_issue(number=21, body=self.shell_body(background="yes")))
        self.assertEqual(target.read_text(encoding="utf-8"), "original\n")
        self.assertIn("symlink", stream.getvalue())


AUTO_BRANCH = "opencode/issue500-20261207120000"
AUTO_COMMIT_TIME = "2026-12-07T10:00:00Z"
AUTO_RECORD_TIME = "2026-12-07T10:15:00Z"
AUTO_REQUEST_TIME = "2026-12-07T10:30:00Z"
AUTO_REVIEW_TIME = "2026-12-07T11:00:00Z"
AUTO_REQUEST_NUMBER = "7530000001"
AUTO_RUN_NUMBER = "48123456789"
AUTO_NOW = phone_runner._parse_time("2026-12-07T12:00:00Z")


class AutoMergeTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.proc = self.home / "proc"
        self.proc.mkdir()
        self.fake = FakeRun()
        self.fake.route(
            lambda args: args[:2] == ["git", "-C"],
            Result(stdout="abc1234\n"),
        )
        self.runner = phone_runner.PhoneRunner(
            run=self.fake,
            home=self.home,
            sleep=lambda seconds: None,
            clock=lambda: 0,
            now=lambda: AUTO_NOW,
            gh_retries=1,
            base_backoff=0,
            proc_root=self.proc,
            own_commit="run5678",
        )
        self.make_repo()

    def tearDown(self):
        self.temp.cleanup()

    def make_repo(self):
        destination = self.home / "repos" / "Opencode-"
        (destination / ".git").mkdir(parents=True)

    def route_stop_checks(self):
        self.fake.route(contains("--search", "STOP in:title"), json_result([]))

    def route_pr_list(self, items):
        self.fake.route(
            lambda args: args[:3] == ["gh", "pr", "list"]
            and f"{OWNER}/Opencode-" in args,
            json_result(list(items)),
        )

    def route_pr_view(self, number, data):
        self.fake.route(
            lambda args, number=number: args[:3] == ["gh", "pr", "view"]
            and str(number) in args
            and f"{OWNER}/Opencode-" in args,
            json_result(data),
        )

    def route_runs(self, in_progress=(), queued=()):
        self.fake.route(
            lambda args: args[:3] == ["gh", "run", "list"] and "in_progress" in args,
            json_result(list(in_progress)),
        )
        self.fake.route(
            lambda args: args[:3] == ["gh", "run", "list"] and "queued" in args,
            json_result(list(queued)),
        )

    def auto_pr(self, number=500, **overrides):
        data = {
            "number": number,
            "title": "Auto merge me",
            "body": "Fixes #500\n\nAuthor lane: nvidia",
            "isDraft": False,
            "isCrossRepository": False,
            "mergeable": "MERGEABLE",
            "mergeStateStatus": "CLEAN",
            "labels": [],
            "headRefName": AUTO_BRANCH,
            "headRefOid": "a" * 40,
            "headRepository": {"name": "Opencode-"},
            "headRepositoryOwner": {"login": OWNER},
            "commits": [{"committedDate": AUTO_COMMIT_TIME}],
            "statusCheckRollup": [
                {
                    "__typename": "CheckRun",
                    "name": "tests",
                    "status": "COMPLETED",
                    "conclusion": "SUCCESS",
                },
                {
                    "__typename": "StatusContext",
                    "context": "PR tests",
                    "state": "SUCCESS",
                },
            ],
            "comments": [],
            "reviews": [],
            "files": [{"path": "phone/README.md"}],
            "url": f"https://github.com/{OWNER}/Opencode-/pull/{number}",
        }
        data.update(overrides)
        return data

    def review_comment(
        self,
        verdict="PASS",
        author="nvidia",
        review="groq",
        created=AUTO_REVIEW_TIME,
        by="github-actions[bot]",
        run=AUTO_RUN_NUMBER,
    ):
        link = (
            f"\nReview run: https://github.com/{OWNER}/Opencode-/actions/runs/{run}"
            if run
            else ""
        )
        return {
            "author": {"login": by},
            "body": (
                f"REVIEW VERDICT: {verdict}\n"
                f"Author lane: {author}\n"
                f"Review lane: {review}\n"
                "Reviewer's list:\n- fix the thing"
                f"{link}"
            ),
            "createdAt": created,
        }

    def lane_record_comment(
        self, author="nvidia", created=AUTO_RECORD_TIME, by=OWNER
    ):
        return {
            "author": {"login": by},
            "body": (
                f"{phone_runner.AUTO_MERGE_LANE_MARKER}\n"
                f"{phone_runner.AUTHOR_LANE_LABEL} {author}"
            ),
            "createdAt": created,
        }

    def request_comment(
        self,
        author="nvidia",
        review="groq",
        created=AUTO_REQUEST_TIME,
        number=AUTO_REQUEST_NUMBER,
        by=OWNER,
    ):
        return {
            "author": {"login": by},
            "url": (
                f"https://github.com/{OWNER}/Opencode-/pull/500"
                f"#issuecomment-{number}"
            ),
            "body": (
                f"{phone_runner.AUTO_MERGE_REVIEW_MARKER}\n"
                "/oc You are the independent review run for this pull request.\n"
                f"{phone_runner.AUTHOR_LANE_LABEL} {author}\n"
                f"{phone_runner.REVIEW_LANE_LABEL} {review}\n"
            ),
            "createdAt": created,
        }

    def route_review_run(
        self, run_id=AUTO_RUN_NUMBER, job_name=None, conclusion="success"
    ):
        job_name = job_name or f"auto-merge-review-{AUTO_REQUEST_NUMBER}"
        jobs = {
            "total_count": 1,
            "jobs": [
                {
                    "name": job_name,
                    "status": "completed",
                    "conclusion": conclusion,
                }
            ],
        }
        self.fake.route(
            lambda args: args[:2] == ["gh", "api"]
            and any(f"/actions/runs/{run_id}/jobs" in str(arg) for arg in args),
            json_result(jobs),
        )

    def trusted_comments(
        self,
        verdict="PASS",
        author_lane="nvidia",
        review_lane="groq",
        verdict_author=None,
        verdict_review=None,
    ):
        return [
            self.lane_record_comment(author_lane),
            self.request_comment(author=author_lane, review=review_lane),
            self.review_comment(
                verdict=verdict,
                author=verdict_author if verdict_author is not None else author_lane,
                review=verdict_review if verdict_review is not None else review_lane,
            ),
        ]

    def merge_bodies(self):
        return [body for body in self.comment_bodies() if "Auto-merged" in body]

    def request_bodies(self):
        return [
            body
            for body in self.comment_bodies()
            if phone_runner.AUTO_MERGE_REVIEW_MARKER in body
        ]

    def route_auto(self, pr, files=None):
        files = files if files is not None else pr.get("files")
        pr["files"] = files
        self.route_stop_checks()
        self.route_pr_list(
            [
                {
                    "number": pr["number"],
                    "headRefName": pr.get("headRefName", AUTO_BRANCH),
                    "files": files,
                    "body": pr.get("body"),
                }
            ]
        )
        self.route_pr_view(pr["number"], pr)
        self.route_runs()

    def merge_calls(self):
        return self.fake.matching("gh", "pr", "merge")

    def comment_bodies(self, number=500):
        return [
            args[args.index("--body") + 1]
            for args in self.fake.matching("gh", "pr", "comment", str(number))
        ]

    def write_auto_state(self, merges):
        (self.home / phone_runner.AUTO_MERGE_STATE_NAME).write_text(
            json.dumps({"merges": merges}), encoding="utf-8"
        )

    def route_notes_files(self, pr, entries):
        pr["changedFiles"] = len(entries)
        self.fake.route(
            contains(f"repos/{OWNER}/Opencode-/pulls/500/files?per_page=100"),
            json_result([entries]),
        )
        self.route_auto(pr)

    def test_notes_only_merges_on_green_pr_tests_without_a_review(self):
        paths = ["research/report.md", "docs/reference.markdown", "plan/notes.txt"]
        pr = self.auto_pr(files=[{"path": path} for path in paths])
        self.route_notes_files(pr, [{"filename": path} for path in paths])
        self.assertIn(("Opencode-", 500), self.runner.sweep())
        self.assertEqual(len(self.merge_calls()), 1)
        self.assertIn("--match-head-commit", self.merge_calls()[0])
        self.assertEqual(len(self.comment_bodies()), 1)
        self.assertIn("notes-only PR without an AI review", self.comment_bodies()[0])
        self.assertEqual(self.request_bodies(), [])

    def test_gemini_artifacts_follow_notes_checks(self):
        branch = "opencode/issue-gemini-triage-2026-12-11"
        paths = sorted(phone_runner.GEMINI_NOTES)
        pr = self.auto_pr(headRefName=branch, files=[{"path": path} for path in paths])
        self.route_notes_files(pr, [{"filename": path} for path in paths])
        self.assertIn(("Opencode-", 500), self.runner.sweep())
        draft = dict(pr, isDraft=True)
        self.assertEqual(self.runner._auto_merge_common_checks("Opencode-", draft),
                         (False, "pull request is a draft"))
        self.assertFalse(self.runner._notes_files({"headRefName": "opencode/issue123"}, paths))
        self.assertFalse(self.runner._notes_files({"headRefName": branch}, paths + ["docs/other.md"]))

    def test_notes_only_waits_for_pr_tests(self):
        pr = self.auto_pr(files=[{"path": "docs/notes.md"}], statusCheckRollup=[])
        self.route_notes_files(pr, [{"filename": "docs/notes.md"}])
        self.assertEqual(self.runner.sweep(), [])
        self.assertEqual(self.merge_calls(), [])
        self.assertEqual(self.comment_bodies(), [])

    def test_mixed_notes_and_code_request_a_review(self):
        pr = self.auto_pr(files=[{"path": "docs/notes.md"}, {"path": "docs/example.py"}])
        self.route_auto(pr)
        self.assertEqual(self.runner.sweep(), [])
        self.assertEqual(len(self.request_bodies()), 1)

    def test_renaming_code_to_markdown_requires_a_review(self):
        pr = self.auto_pr(files=[{"path": "docs/example.md"}])
        self.route_notes_files(pr, [
            {"filename": "docs/example.md", "previous_filename": "docs/example.py"},
        ])
        self.assertEqual(self.runner.sweep(), [])
        self.assertEqual(len(self.request_bodies()), 1)

    def test_renaming_a_control_file_to_markdown_requires_micah(self):
        pr = self.auto_pr(files=[{"path": "docs/example.md"}])
        self.route_notes_files(pr, [
            {"filename": "docs/example.md", "previous_filename": "runner/workflow.yml"},
        ])
        self.assertEqual(self.runner.sweep(), [])
        self.assertEqual(self.comment_bodies(), [phone_runner.PROTECTED_COMMENT])

    def test_large_diff_goes_to_micah_without_waiting_for_ci(self):
        pr = self.auto_pr(statusCheckRollup=[])
        self.route_auto(pr)
        self.fake.route(cmd("gh", "pr", "diff"), Result(stdout="é" * 75001))
        self.assertEqual(self.runner.sweep(), [])
        self.assertEqual(self.request_bodies(), [])
        self.assertEqual(len(self.comment_bodies()), 1)
        self.assertIn("too big for the free reviewer", self.comment_bodies()[0])
        pr["comments"].append({"body": self.comment_bodies()[0]})
        self.runner.process_auto_merge_pull_request("Opencode-", 500, pr)
        self.assertEqual(len(self.comment_bodies()), 1)

    def test_auto_merges_when_every_rule_passes(self):
        pr = self.auto_pr(comments=self.trusted_comments())
        self.route_auto(pr)
        self.route_review_run()
        merged = self.runner.sweep()
        self.assertIn(("Opencode-", 500), merged)
        self.assertEqual(len(self.merge_calls()), 1)
        bodies = self.comment_bodies()
        self.assertTrue(any("To undo: tap Revert" in body for body in bodies), bodies)
        self.assertTrue(any("Author lane: nvidia" in body for body in bodies), bodies)
        self.assertTrue(any("Review lane: groq" in body for body in bodies), bodies)
        log = (self.home / phone_runner.AUTO_MERGE_LOG_NAME).read_text(encoding="utf-8")
        self.assertIn("#500", log)

    def test_skips_each_protected_path(self):
        protected = [
            ".github/workflows/ci.yml",
            "runner/pr-tests.yml",
            "AGENTS.md",
            "TASK.md",
            "opencode.json",
            "phone/phone_runner.py",
            "bot-access.json",
            "some/secret.txt",
            "some/token.txt",
            "some/auth.json",
        ]
        for path in protected:
            with self.subTest(path=path):
                self.fake.routes = []
                self.fake.calls = []
                pr = self.auto_pr(comments=[self.review_comment()])
                self.route_auto(pr, files=[{"path": path}])
                self.runner.sweep()
                self.assertEqual(self.merge_calls(), [], path)
                bodies = self.comment_bodies()
                self.assertTrue(
                    any(phone_runner.PROTECTED_COMMENT in body for body in bodies),
                    bodies,
                )

    def test_protected_comment_is_posted_once(self):
        pr = self.auto_pr(
            comments=[
                self.review_comment(),
                {
                    "author": {"login": "github-actions[bot]"},
                    "body": phone_runner.PROTECTED_COMMENT,
                    "createdAt": AUTO_REVIEW_TIME,
                },
            ]
        )
        self.route_auto(pr, files=[{"path": "AGENTS.md"}])
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])
        self.assertEqual(self.comment_bodies(), [])

    def test_skips_claude_marked_pull_requests(self):
        pr = self.auto_pr(
            body="Fixes #500\n\nGenerated with [Claude Code]",
            comments=[self.review_comment()],
        )
        self.route_auto(pr)
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])

    def test_skips_when_there_are_no_ci_checks(self):
        pr = self.auto_pr(
            comments=[self.review_comment()],
            statusCheckRollup=[],
        )
        self.route_auto(pr)
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])
        self.assertFalse(any("/oc" in body for body in self.comment_bodies()))

    def test_skips_when_only_another_check_passed(self):
        pr = self.auto_pr(
            comments=[self.review_comment()],
            statusCheckRollup=[
                {
                    "__typename": "CheckRun",
                    "name": "tests",
                    "status": "COMPLETED",
                    "conclusion": "SUCCESS",
                }
            ],
        )
        self.route_auto(pr)
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])

    def test_merges_when_the_pr_tests_status_passed(self):
        pr = self.auto_pr(
            comments=self.trusted_comments(),
            statusCheckRollup=[
                {
                    "__typename": "StatusContext",
                    "context": "PR tests",
                    "state": "SUCCESS",
                }
            ],
        )
        self.route_auto(pr)
        self.route_review_run()
        merged = self.runner.sweep()
        self.assertIn(("Opencode-", 500), merged)

    def test_skips_when_the_review_run_job_failed(self):
        pr = self.auto_pr(comments=self.trusted_comments())
        self.route_auto(pr)
        self.route_review_run(conclusion="failure")
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])

    def test_skips_a_review_older_than_the_newest_commit(self):
        pr = self.auto_pr(
            comments=[
                self.lane_record_comment(),
                self.request_comment(),
                self.review_comment(created="2026-12-07T09:00:00Z"),
            ]
        )
        self.route_auto(pr)
        self.route_review_run()
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])

    def test_skips_when_the_author_and_review_lanes_match(self):
        pr = self.auto_pr(
            comments=self.trusted_comments(
                review_lane="nvidia", verdict_review="groq"
            )
        )
        self.route_auto(pr)
        self.route_review_run()
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])

    def test_the_verdict_comment_cannot_change_the_author_lane(self):
        pr = self.auto_pr(
            comments=self.trusted_comments(
                verdict_author="groq", verdict_review="groq"
            )
        )
        self.route_auto(pr)
        self.route_review_run()
        merged = self.runner.sweep()
        self.assertIn(("Opencode-", 500), merged)
        bodies = self.merge_bodies()
        self.assertEqual(len(bodies), 1)
        self.assertIn("Author lane: nvidia", bodies[0])
        self.assertIn("Review lane: groq", bodies[0])

    def test_the_verdict_comment_cannot_change_the_review_lane(self):
        pr = self.auto_pr(
            comments=self.trusted_comments(
                verdict_author="nvidia", verdict_review="nvidia"
            )
        )
        self.route_auto(pr)
        self.route_review_run()
        merged = self.runner.sweep()
        self.assertIn(("Opencode-", 500), merged)
        bodies = self.merge_bodies()
        self.assertEqual(len(bodies), 1)
        self.assertIn("Author lane: nvidia", bodies[0])
        self.assertIn("Review lane: groq", bodies[0])

    def test_skips_when_the_request_lane_matches_the_author_lane(self):
        pr = self.auto_pr(
            comments=self.trusted_comments(
                review_lane="nvidia", verdict_review="groq"
            )
        )
        self.route_auto(pr)
        self.route_review_run()
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])

    def test_skips_a_pass_by_the_authoring_run(self):
        pr = self.auto_pr(
            comments=[
                self.lane_record_comment(),
                self.request_comment(),
                self.review_comment(by="github-actions[bot]"),
            ]
        )
        self.route_auto(pr)
        self.route_review_run(job_name="opencode", conclusion="success")
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])

    def test_skips_a_pass_by_a_stranger(self):
        pr = self.auto_pr(
            comments=[
                self.lane_record_comment(),
                self.request_comment(),
                self.review_comment(by="some-stranger"),
            ]
        )
        self.route_auto(pr)
        self.route_review_run()
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])
        self.assertIn("some-stranger", stream.getvalue())

    def test_skips_a_pass_with_no_runner_request_before_it(self):
        pr = self.auto_pr(
            comments=[
                self.lane_record_comment(),
                self.review_comment(created=AUTO_REQUEST_TIME),
            ]
        )
        self.route_auto(pr)
        self.route_review_run()
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])

    def test_skips_a_pass_that_does_not_link_the_review_run(self):
        pr = self.auto_pr(
            comments=[
                self.lane_record_comment(),
                self.request_comment(),
                self.review_comment(run=None),
            ]
        )
        self.route_auto(pr)
        self.route_review_run()
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])

    def test_the_runner_records_the_author_lane_in_its_own_comment(self):
        pr = self.auto_pr(comments=[])
        self.route_auto(pr)
        self.runner.sweep()
        bodies = self.comment_bodies()
        records = [
            body
            for body in bodies
            if phone_runner.AUTO_MERGE_LANE_MARKER in body
        ]
        self.assertEqual(len(records), 1)
        self.assertIn("Author lane: nvidia", records[0])

    def test_skips_when_the_file_list_is_empty(self):
        pr = self.auto_pr(comments=[self.review_comment()])
        self.route_auto(pr, files=[])
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])

    def test_skips_when_a_lane_is_unknown(self):
        pr = self.auto_pr(
            body="Fixes #500\n\nAuthor lane: (read the authoring run)",
            comments=[],
        )
        self.route_auto(pr)
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])
        self.assertEqual(self.request_bodies(), [])

    def test_a_fail_verdict_posts_one_fix_round(self):
        pr = self.auto_pr(comments=self.trusted_comments(verdict="FAIL"))
        self.route_auto(pr)
        self.route_review_run()
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])
        bodies = self.comment_bodies()
        fixes = [body for body in bodies if phone_runner.AUTO_MERGE_FIX_MARKER in body]
        self.assertEqual(len(fixes), 1)
        self.assertIn("/oc", fixes[0])
        self.assertIn("fix the thing", fixes[0])

    def test_a_second_fail_hands_the_pull_request_to_micah(self):
        fix = {
            "author": {"login": "github-actions[bot]"},
            "body": phone_runner.AUTO_MERGE_FIX_MARKER + "\n/oc fix it",
            "createdAt": AUTO_REVIEW_TIME,
        }
        pr = self.auto_pr(
            comments=[
                fix,
                self.lane_record_comment(),
                self.request_comment(),
                self.review_comment(verdict="FAIL"),
            ]
        )
        self.route_auto(pr)
        self.route_review_run()
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])
        bodies = self.comment_bodies()
        handoffs = [
            body for body in bodies if phone_runner.AUTO_MERGE_HANDOFF_MARKER in body
        ]
        self.assertEqual(len(handoffs), 1)
        self.assertIn("Micah", handoffs[0])

    def test_the_daily_cap_skips_the_merge(self):
        merges = [
            {
                "at": AUTO_NOW.timestamp(),
                "repo": "Opencode-",
                "number": 400 + index,
                "title": f"Earlier {index}",
                "author_lane": "nvidia",
                "review_lane": "groq",
            }
            for index in range(8)
        ]
        self.write_auto_state(merges)
        pr = self.auto_pr(comments=self.trusted_comments())
        self.route_auto(pr)
        self.route_review_run()
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])

    def test_no_review_starts_while_a_run_is_in_progress(self):
        pr = self.auto_pr(comments=[])
        self.route_stop_checks()
        self.route_pr_list(
            [{"number": 500, "headRefName": AUTO_BRANCH, "files": pr["files"]}]
        )
        self.route_pr_view(500, pr)
        self.route_runs(in_progress=[{"databaseId": 1}])
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])
        self.assertEqual(self.comment_bodies(), [])

    def test_no_review_starts_while_a_run_is_queued(self):
        pr = self.auto_pr(comments=[])
        self.route_stop_checks()
        self.route_pr_list(
            [{"number": 500, "headRefName": AUTO_BRANCH, "files": pr["files"]}]
        )
        self.route_pr_view(500, pr)
        self.route_runs(queued=[{"databaseId": 2}])
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])
        self.assertEqual(self.comment_bodies(), [])

    def test_the_sweep_starts_the_review_when_ci_is_green_and_none_exists(self):
        pr = self.auto_pr(comments=[])
        self.route_auto(pr)
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])
        records = [
            body
            for body in self.comment_bodies()
            if phone_runner.AUTO_MERGE_LANE_MARKER in body
        ]
        self.assertEqual(len(records), 1)
        self.assertIn("Author lane: nvidia", records[0])
        bodies = self.request_bodies()
        self.assertEqual(len(bodies), 1)
        self.assertIn("/oc", bodies[0])
        self.assertIn("Author lane: nvidia", bodies[0])
        self.assertIn("Review lane: zen", bodies[0])
        self.assertIn("Do not push", bodies[0])

    def test_a_review_goes_before_a_new_queue_dispatch(self):
        # 9 Dec 2026: the queue dispatcher used to take every free slot first, so
        # reviews never started while the queue had items. Reviews now go first.
        pr = self.auto_pr(comments=[])
        self.route_auto(pr)
        dispatched = []
        self.runner.list_queued_jobs = lambda: [{"number": 900, "title": "queued job"}]
        self.runner._dispatch_queued_issue = lambda issue: dispatched.append(issue)
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.runner.sweep()
        self.assertEqual(len(self.request_bodies()), 1)
        self.assertEqual(dispatched, [])
        self.assertIn("queue: waiting because a review started in this sweep", stream.getvalue())

    def test_the_queue_still_dispatches_when_no_review_is_needed(self):
        self.route_stop_checks()
        self.route_pr_list([])
        self.route_runs()
        dispatched = []
        self.runner.list_queued_jobs = lambda: [{"number": 901, "title": "queued job"}]
        self.runner._dispatch_queued_issue = lambda issue: dispatched.append(issue)
        self.runner.sweep()
        self.assertEqual([issue["number"] for issue in dispatched], [901])

    def test_an_urgent_queue_item_goes_before_a_review(self):
        # 9 Dec 2026: queue position 0 means urgent (the engine try-out, #261);
        # it starts before reviews, which then wait for the free slot.
        pr = self.auto_pr(comments=[])
        self.route_auto(pr)
        dispatched = []
        self.runner.list_queued_jobs = lambda: [
            {"number": 902, "title": "urgent job", "queue_position": 0, "position": 0}
        ]
        self.runner._dispatch_queued_issue = lambda issue: dispatched.append(issue)
        self.runner.sweep()
        self.assertEqual([issue["number"] for issue in dispatched], [902])
        self.assertEqual(self.request_bodies(), [])

    def test_an_urgent_queue_item_waits_when_both_slots_are_full(self):
        pr = self.auto_pr(comments=[])
        self.route_runs(in_progress=[{"databaseId": 1}, {"databaseId": 2}])
        self.route_auto(pr)
        dispatched = []
        self.runner.list_queued_jobs = lambda: [
            {"number": 903, "title": "urgent job", "queue_position": 0, "position": 0}
        ]
        self.runner._dispatch_queued_issue = lambda issue: dispatched.append(issue)
        self.runner.sweep()
        self.assertEqual(dispatched, [])

    def test_a_review_retry_waits_for_an_ordinary_queue_dispatch(self):
        pr = self.failed_review_pr(author="groq", lanes=("nvidia",))
        self.route_auto(pr)
        self.route_run_state(AUTO_RUN_NUMBER)
        dispatched = []
        self.runner.list_queued_jobs = lambda: [
            {"number": 904, "title": "queued job", "queue_position": 5}
        ]
        self.runner._dispatch_queued_issue = lambda issue: dispatched.append(issue)
        self.runner.sweep()
        self.assertEqual([issue["number"] for issue in dispatched], [904])
        self.assertEqual(self.request_bodies(), [])

    def failed_review_pr(self, author="groq", lanes=("nvidia",)):
        comments = [self.lane_record_comment(author=author)]
        for index, lane in enumerate(lanes):
            request = self.request_comment(
                author=author,
                review=lane,
                created=f"2026-12-07T10:{30 + index:02d}:00Z",
                number=str(int(AUTO_REQUEST_NUMBER) + index),
            )
            request["body"] += (
                f"\n\nReview run: https://github.com/{OWNER}/Opencode-/actions/runs/"
                f"{int(AUTO_RUN_NUMBER) + index}"
            )
            comments.append(request)
        return self.auto_pr(comments=comments)

    def route_run_state(self, run_id, status="completed", conclusion="failure",
                        updated="2026-12-07T10:25:00Z"):
        self.fake.route(
            lambda args, run_id=str(run_id): args[:2] == ["gh", "api"]
            and str(args[-1]).endswith(f"/actions/runs/{run_id}"),
            json_result({"status": status, "conclusion": conclusion, "updated_at": updated}),
        )

    def test_reviews_never_use_groq(self):
        # 9 Dec 2026: Groq's free tier allows 8,000 tokens a minute; one OpenCode
        # request is about 9,300, so Groq reviews always fail.
        self.assertEqual(phone_runner._other_lane("nvidia"), "zen")
        self.assertEqual(phone_runner._other_lane("zen"), "nvidia")
        self.assertEqual(phone_runner._other_lane("groq"), "nvidia")
        self.assertEqual(phone_runner._retry_lane("groq", ["nvidia"]), "zen")
        self.assertEqual(phone_runner._retry_lane("nvidia", ["zen"]), "zen")

    def test_legal_pull_request_uses_nvidia_even_with_a_nvidia_author(self):
        pr = self.auto_pr(files=[{"path": "phone/pipeda.py"}, {"path": "caselaw/index.py"}])
        self.route_auto(pr)
        self.runner.sweep()
        self.assertEqual(len(self.request_bodies()), 1)
        self.assertIn("Review lane: nvidia", self.request_bodies()[0])
        self.assertEqual(self.merge_calls(), [])

    def test_waiting_review_retries_only_nvidia_after_six_hours(self):
        pr = self.failed_review_pr(author="groq", lanes=("zen",))
        pr["labels"] = [{"name": "waiting-lane"}]
        self.route_auto(pr)
        self.route_runs()
        self.route_run_state(AUTO_RUN_NUMBER, conclusion="timed_out",
                             updated="2026-12-07T06:00:01Z")
        self.runner.sweep()
        self.assertEqual(self.request_bodies(), [])
        self.runner.now = lambda: phone_runner._parse_time("2026-12-07T12:00:01Z")
        self.runner.sweep()
        self.assertEqual(len(self.request_bodies()), 1)
        self.assertIn("Review lane: nvidia", self.request_bodies()[0])

    def test_a_failed_review_run_is_asked_again_on_another_lane(self):
        pr = self.failed_review_pr(author="groq", lanes=("nvidia",))
        self.route_auto(pr)
        self.route_runs()
        self.route_run_state(AUTO_RUN_NUMBER)
        self.runner.sweep()
        self.assertEqual(self.merge_calls(), [])
        bodies = self.request_bodies()
        self.assertEqual(len(bodies), 1)
        self.assertIn("Review lane: zen", bodies[0])
        self.assertIn("Author lane: groq", bodies[0])

    def test_timeout_counts_immediately_and_status_deduplicates_runs(self):
        pr = self.failed_review_pr(lanes=("nvidia", "zen", "nvidia"))
        self.route_auto(pr)
        self.route_run_state(
            int(AUTO_RUN_NUMBER) + 2, conclusion="timed_out",
            updated="2026-12-07T11:50:00Z",
        )
        self.runner.sweep()
        self.assertEqual(self.request_bodies(), [])
        self.assertEqual(len(self.comment_bodies()), 1)
        self.assertIn("3 review runs ended without a verdict", self.comment_bodies()[0])
        self.runner.sweep()
        self.assertIn(
            "Review runs failed (24h): 1 (timeout: 1, no verdict: 0; retry limit reached: 1)",
            self.runner._status_lines(),
        )

    def test_recent_step_timeout_bypasses_the_retry_wait(self):
        pr = self.failed_review_pr()
        self.route_auto(pr)
        self.route_run_state(AUTO_RUN_NUMBER, updated="2026-12-07T11:50:00Z")
        self.fake.route(
            lambda args: any(f"/actions/runs/{AUTO_RUN_NUMBER}/jobs" in arg for arg in args),
            json_result({"jobs": [{
                "name": f"auto-merge-review-{AUTO_REQUEST_NUMBER}",
                "steps": [{
                    "name": "Run the review (NVIDIA)", "conclusion": "cancelled",
                    "started_at": "2026-12-07T10:50:00Z",
                    "completed_at": "2026-12-07T11:50:00Z",
                }],
            }]}),
        )
        self.runner.sweep()
        self.assertEqual(len(self.request_bodies()), 1)

    def test_a_review_run_that_failed_recently_waits_before_asking_again(self):
        pr = self.failed_review_pr()
        self.route_auto(pr)
        self.route_runs()
        self.route_run_state(AUTO_RUN_NUMBER, updated="2026-12-07T11:50:00Z")
        self.runner.sweep()
        self.assertEqual(self.request_bodies(), [])

    def test_a_review_run_still_going_is_not_asked_again(self):
        pr = self.failed_review_pr()
        self.route_auto(pr)
        self.route_runs()
        self.route_run_state(AUTO_RUN_NUMBER, status="in_progress", conclusion=None)
        self.runner.sweep()
        self.assertEqual(self.request_bodies(), [])

    def test_no_new_review_while_another_opencode_run_is_going(self):
        pr = self.failed_review_pr()
        self.route_runs(in_progress=[{"databaseId": 1}])
        self.route_auto(pr)
        self.route_run_state(AUTO_RUN_NUMBER)
        self.runner.sweep()
        self.assertEqual(self.request_bodies(), [])

    def test_micah_gets_the_pr_after_the_review_retry_limit(self):
        lanes = ("nvidia", "zen", "nvidia")
        pr = self.failed_review_pr(author="groq", lanes=lanes)
        self.route_auto(pr)
        self.route_runs()
        self.route_run_state(int(AUTO_RUN_NUMBER) + len(lanes) - 1)
        self.runner.sweep()
        self.assertEqual(self.request_bodies(), [])
        handoffs = [b for b in self.comment_bodies()
                    if phone_runner.AUTO_MERGE_HANDOFF_MARKER in b]
        self.assertEqual(len(handoffs), 1)
        self.assertIn("3 review runs ended without a verdict", handoffs[0])

    def test_card_files_on_an_opencode_branch_still_use_the_card_lane(self):
        pr = self.auto_pr(comments=[])
        files = [{"path": "research/library/cards/2611.00001.md"}]
        self.route_stop_checks()
        self.route_pr_list(
            [
                {
                    "number": 500,
                    "headRefName": AUTO_BRANCH,
                    "files": files,
                    "body": pr["body"],
                }
            ]
        )
        self.route_pr_view(500, pr)
        self.fake.route(
            cmd("python3", "research/library/tools/check_cards.py"),
            Result(),
        )
        merged = self.runner.sweep()
        self.assertIn(("Opencode-", 500), merged)
        self.assertTrue(
            any(
                phone_runner.CARD_CHECK_PASS in body
                for body in self.comment_bodies()
            )
        )

    def test_status_lists_auto_merges_in_the_last_24_hours(self):
        self.write_auto_state(
            [
                {
                    "at": AUTO_NOW.timestamp() - 3600,
                    "repo": "Opencode-",
                    "number": 501,
                    "title": "Recent auto",
                    "author_lane": "nvidia",
                    "review_lane": "groq",
                },
                {
                    "at": AUTO_NOW.timestamp() - 25 * 3600,
                    "repo": "Opencode-",
                    "number": 502,
                    "title": "Old auto",
                    "author_lane": "nvidia",
                    "review_lane": "groq",
                },
            ]
        )
        result = self.runner.job_status({})
        self.assertIn("#501", result)
        self.assertIn("Recent auto", result)
        self.assertNotIn("Old auto", result)

    def test_status_with_ten_queued_items_keeps_the_audit_lines(self):
        issues = []
        for number in range(600, 610):
            issues.append(
                {
                    "number": number,
                    "title": f"Queued {number}",
                    "body": "A queued issue.",
                    "labels": [{"name": "oc-queue"}],
                }
            )
        self.fake.route(
            lambda args: args[:3] == ["gh", "issue", "list"]
            and "--label" in args
            and "oc-queue" in args,
            json_result(issues),
        )
        for number in range(600, 610):
            self.fake.route(
                lambda args, number=number: args[:2] == ["gh", "api"]
                and f"/issues/{number}/events" in " ".join(args),
                json_result(
                    [
                        {
                            "event": "labeled",
                            "label": {"name": "oc-queue"},
                            "actor": {"login": OWNER},
                        }
                    ]
                ),
            )
        (self.home / "bridge.log").write_text(
            "".join(f"log line {number:03d}\n" for number in range(1, 51)),
            encoding="utf-8",
        )
        (self.home / phone_runner.SHELL_AUDIT_NAME).write_text(
            "".join(f"audit line {number:03d}\n" for number in range(1, 21)),
            encoding="utf-8",
        )
        result = self.runner.job_status({})
        self.assertLessEqual(len(result.splitlines()), 40)
        self.assertIn("and 5 more", result)
        self.assertIn("audit line 020", result)


class MissionUpdateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.proc = self.home / "proc"
        self.proc.mkdir()
        self.checkout = self.home / "repos" / "apccs"
        self.launcher = self.checkout / "scripts" / "termux_start_mission.sh"
        self.commit = "aaaa111"
        self.pull_commit = self.commit
        self.git_calls = []
        self.spawn = mock.Mock(side_effect=self.start)
        self.runner = phone_runner.PhoneRunner(
            home=self.home, proc_root=self.proc, own_commit="runner",
            run=self.fake_run, spawn=self.spawn, kill=self.kill, sleep=lambda _: None,
        )
        self.probe = mock.Mock(side_effect=lambda port, timeout=2: (
            port is not None and any(
                (self.proc / str(pid) / "cmdline").exists() for pid in (201, 301)
            )
        ))
        self.runner._mission_port_answers = self.probe
        (self.home / ".apccs_mission.json").write_text('{"port": 9123}', encoding="utf-8")

    def install_checkout(self):
        self.launcher.parent.mkdir(parents=True)
        self.launcher.touch()
        source = self.checkout / "code" / "apccs_mission_server.py"
        source.parent.mkdir()
        source.write_text('raise RuntimeError("must not import")\nDEFAULT_PORT = 9456\n')

    def fake_run(self, args, cwd=None, timeout=None):
        self.git_calls.append(args)
        if args[:2] == ["git", "clone"]:
            self.install_checkout()
        elif args[-2:] == ["pull", "--ff-only"]:
            self.commit = self.pull_commit
        elif args[-3:] == ["rev-parse", "--short", "HEAD"]:
            return Result(stdout=self.commit + "\n")
        return Result()

    def process(self, pid, *args):
        entry = self.proc / str(pid)
        entry.mkdir(exist_ok=True)
        (entry / "cmdline").write_bytes(b"\0".join(map(os.fsencode, args)))
        if not (entry / "cwd").is_symlink():
            (entry / "cwd").symlink_to(self.checkout)

    def kill(self, pid, sig):
        cmdline = self.proc / str(pid) / "cmdline"
        if not cmdline.exists():
            raise ProcessLookupError
        if sig:
            cmdline.unlink()

    def start(self, args, log_path):
        self.process(300, "sh", args[-2])
        self.process(301, "python3", "code/apccs_mission_server.py")
        return mock.Mock(pid=300, **{"poll.return_value": None})

    def existing_mission(self):
        self.install_checkout()
        self.process(200, "sh", self.launcher)
        self.process(201, "python3", "code/apccs_mission_server.py")
        self.runner._mission_pid_file.parent.mkdir()
        self.runner._mission_pid_file.write_text("201\naaaa111\n", encoding="utf-8")

    def test_fresh_clone(self):
        with mock.patch.object(self.runner, "_read_shell_access", side_effect=AssertionError):
            result = self.runner.run_job({"body": "JOB: mission-update"})
        self.assertEqual(self.git_calls[0], [
            "git", "clone", f"https://github.com/{OWNER}/apccs.git", str(self.checkout),
        ])
        self.spawn.assert_called_once()
        self.assertEqual(self.spawn.call_args.args[0][-3:], [
            "--mission-launch", str(self.launcher),
            str(self.runner._mission_pid_file.parent / "start.log"),
        ])
        self.assertIn("none -> aaaa111", result)
        self.assertIn("running, pid 301, commit aaaa111, address http://localhost:9123", result)
        self.assertEqual(self.runner._mission_pid_file.read_text(), "301\naaaa111\n")

    def test_port_detects_v2_without_visible_process_metadata(self):
        self.install_checkout()
        self.probe.side_effect = None
        self.probe.return_value = True
        self.assertIn("running, pid unknown", self.runner._mission_status())
        self.runner.job_mission_update({})
        self.runner._mission_keep_alive()
        self.runner._start_mission(self.commit)
        self.spawn.assert_not_called()

    def test_v2_process_matches_checkout_pythonpath(self):
        self.install_checkout()
        self.process(201, "python3", "-c", "start_mission_dashboard()")
        entry = self.proc / "201"
        (entry / "cwd").unlink()
        (entry / "environ").write_bytes(b"PYTHONPATH=" + os.fsencode(self.checkout / "code"))
        self.assertEqual(self.runner._mission_processes(), ([], [201]))

    def test_port_confirms_start_without_a_matching_cmdline(self):
        self.install_checkout()
        self.probe.side_effect = [False, True]
        self.spawn.side_effect = None
        self.spawn.return_value = mock.Mock(pid=301)
        self.runner._start_mission(self.commit)
        self.assertEqual(self.runner._mission_pid_file.read_text(), "301\naaaa111\n")

    def test_failed_start_includes_only_ten_redacted_log_lines(self):
        self.install_checkout()

        def fail(args, _):
            Path(args[-1]).write_text(
                "".join(f"startup step {i}\n" for i in range(12))
                + "startup failed: token=example-value\n"
            )
            return mock.Mock(**{"poll.return_value": 1})

        self.spawn.side_effect = fail
        with mock.patch.object(self.runner, "comment_issue") as comment, \
                mock.patch.object(self.runner, "close_issue"):
            message = self.runner.process_job({"number": 72, "body": "JOB: mission-update"})
        comment.assert_called_once_with(72, message)
        self.assertEqual(len(message.splitlines()), 11)
        self.assertIn("Mission Control server did not start", message)
        self.assertIn("startup failed: token=[redacted]", message)
        self.assertNotIn("example-value", message)

    def test_start_log_keeps_last_200_redacted_lines_with_private_mode(self):
        self.install_checkout()
        self.launcher.write_text(
            'i=0\nwhile [ "$i" -lt 205 ]; do echo "line $i"; i=$((i+1)); done\n'
            'echo "token=example-value" >&2\n'
        )
        log_path = self.home / "start.log"
        self.assertEqual(phone_runner._launch_mission_with_log(self.launcher, log_path), 0)
        lines = log_path.read_text().splitlines()
        self.assertEqual(len(lines), 200)
        self.assertEqual(lines[0], "line 6")
        self.assertEqual(lines[-1], "token=[redacted]")
        self.assertEqual(log_path.stat().st_mode & 0o777, 0o600)

    def test_unchanged_pull_preserves_the_running_server(self):
        self.existing_mission()
        result = self.runner.job_mission_update({})
        self.assertIn(["git", "-C", str(self.checkout), "pull", "--ff-only"], self.git_calls)
        self.assertIn("aaaa111 -> aaaa111", result)
        self.assertIn("running, pid 201", result)
        self.spawn.assert_not_called()

    def test_fresh_settings_use_the_server_default_port(self):
        settings_path = self.home / ".apccs_mission.json"
        settings_path.unlink()
        result = self.runner.job_mission_update({})
        self.assertIn("address http://localhost:9456", result)
        self.assertTrue(all(call[0] == "git" for call in self.git_calls))
        settings = json.loads(settings_path.read_text())
        self.assertEqual(settings["repo_root"], str(self.checkout))
        self.assertEqual(Path(settings["github_cache_path"]).parent,
                         self.runner._mission_pid_file.parent)

    def test_new_commit_restarts_the_launcher_and_server(self):
        self.existing_mission()
        self.pull_commit = "bbbb222"
        result = self.runner.job_mission_update({})
        self.assertIn("aaaa111 -> bbbb222", result)
        self.assertIn("running, pid 301, commit bbbb222", result)
        self.assertEqual(self.runner._mission_processes(), ([300], [301]))

    def test_watchdog_restarts_a_dead_server_without_pulling(self):
        self.existing_mission()
        self.kill(201, signal.SIGTERM)
        self.assertIn("stopped, pid none", self.runner._mission_status())
        self.git_calls.clear()
        with mock.patch.object(self.runner, "_bridge_restart_reason", return_value=None):
            self.runner.watchdog(stopped=False)
        self.assertEqual(self.runner._mission_processes(), ([300], [301]))
        self.assertIn("Mission Control: running, pid 301", self.runner.job_status({}))
        self.assertFalse(any("pull" in args for args in self.git_calls))


class OmniRouteJobTests(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.run = mock.Mock(return_value=Result())
        which = mock.patch.object(
            phone_runner.shutil, "which",
            side_effect={"omniroute": "/termux/bin/omniroute"}.get,
        )
        self.which = which.start()
        self.addCleanup(which.stop)
        self.spawn = mock.Mock(return_value=SimpleNamespace(pid=1234))
        self.runner = phone_runner.PhoneRunner(
            home=home.name, run=self.run, spawn=self.spawn, sleep=mock.Mock(), own_commit="test",
        )
        self.runner._omniroute_process_start = mock.Mock(return_value="5678")
        self.runner._pid_alive = mock.Mock(return_value=True)
        self.runner._omniroute_http = mock.Mock()
        self.runner._omniroute_register_local = mock.Mock()
        self.runner._omniroute_api = mock.Mock()
        self.payload = {
            "providers": [
                {"provider": "groq", "percentRemaining": 0, "resetAt": "2026-12-10T01:00:00Z"},
                {"provider": "codex", "percentRemaining": 15},
                {"provider": "nvidia", "percentRemaining": 80},
                {"provider": "sambanova", "percentRemaining": None},
            ],
        }
        self.runner._omniroute_api.return_value = self.payload

    def test_update_installs_pin_and_starts_detached(self):
        version = phone_runner.OMNIROUTE_VERSION
        self.run.side_effect = [
            Result(1), Result(stdout="v22.22.1"), Result(stdout="10.9.0"), Result(),
            Result(stdout="v22.22.2"), Result(stdout="10.9.0"), Result(),
            Result(stdout=version + "\n"),
        ]
        self.runner._omniroute_http.side_effect = [None, {"status": "ok"}]
        reply = self.runner.run_job({"body": "JOB: omniroute-update"})
        commands = [call.args[0] for call in self.run.call_args_list]
        self.assertIn(["npm", "install", "--global", f"omniroute@{version}"], commands)
        self.assertIn(["pkg", "install", "-y", "nodejs", "python", "build-essential", "git"], commands)
        self.assertIn(f"OmniRoute {version}, pid 1234, health ready", reply)
        self.assertIn("connected providers: 4", reply)
        self.which.assert_any_call("termux-fix-shebang")
        root = self.runner._omniroute_dir
        self.assertEqual((root / "omniroute.log").stat().st_mode & 0o777, 0o600)
        self.assertEqual((root / "omniroute.pid").read_text(), "1234 5678\n")
        self.assertEqual(self.spawn.call_args.args[0][-3:],
                         ["--omniroute-service", str(root / "omniroute.log"), "/termux/bin/omniroute"])

    def test_update_reports_npm_failure_with_redacted_tail(self):
        self.run.side_effect = [
            Result(1), Result(stdout="v24.0.0"), Result(stdout="11.0.0"),
            Result(42, "discard this line\n" + "stdout line\n" * 23,
                   "native build failed\ntoken=fake-demo-value"),
        ]
        reply = self.runner.run_job({"body": "JOB: omniroute-update"})
        self.assertIn("exit code 42", reply)
        self.assertEqual(len(reply.splitlines()[1:]), 25)
        self.assertIn("stdout line", reply)
        self.assertIn("native build failed", reply)
        self.assertIn("token=[redacted]", reply)
        self.assertNotIn("fake-demo-value", reply)
        self.assertNotIn("discard this line", reply)
        self.assertEqual(self.run.call_args.kwargs["timeout"], 1200)

    def test_update_uses_global_prefix_binary_for_verification_and_launch(self):
        version = phone_runner.OMNIROUTE_VERSION
        binary = "/global/bin/omniroute"
        self.which.side_effect = {binary: binary}.get
        self.run.side_effect = [
            Result(1), Result(stdout="v26.1.0"), Result(stdout="11.0.0"),
            Result(), Result(stdout="/global\n"), Result(stdout=version),
        ]
        self.runner._omniroute_http.side_effect = [None, {"status": "ok"}]
        reply = self.runner.run_job({"body": "JOB: omniroute-update"})
        self.run.assert_any_call(["npm", "prefix", "-g"], timeout=10)
        self.run.assert_any_call([binary, "--version"], timeout=10)
        self.assertEqual(self.spawn.call_args.args[0][-1], binary)
        self.assertIn(f"binary: {binary}", reply)

    def test_node_shebang_runs_through_node_for_version_and_launch(self):
        script = self.runner.home / "cli"
        script.write_text("#!/usr/bin/env node\n")
        binary = script.with_name("omniroute")
        binary.symlink_to(script.name)
        node = "/termux/bin/node"
        self.which.side_effect = {"node": node}.get

        def run(command, **_options):
            if command[0] == str(binary):
                raise FileNotFoundError(2, "No such file or directory", str(binary))
            self.assertEqual(command, [node, str(script), "--version"])
            return Result(stdout=phone_runner.OMNIROUTE_VERSION)

        self.run.side_effect = run
        self.assertEqual(
            self.runner._omniroute_command_version(str(binary)), phone_runner.OMNIROUTE_VERSION
        )
        with mock.patch.object(phone_runner.subprocess, "Popen") as popen, mock.patch.object(
            phone_runner.signal, "signal"
        ):
            popen.return_value.wait.return_value = 0
            self.assertEqual(phone_runner._launch_omniroute(script.with_suffix(".log"), str(binary)), 0)
        self.assertEqual(popen.call_args.args[0][:4], [node, str(script), "serve", "--headless"])

    def test_update_repairs_bin_and_symlink_target_before_checking_version(self):
        script = self.runner.home / "cli.js"
        script.touch()
        binary = script.with_name("omniroute")
        binary.symlink_to(script.name)
        node = "/termux/bin/node"
        fix = "/termux/bin/termux-fix-shebang"
        self.which.side_effect = {"omniroute": str(binary), "node": node, "termux-fix-shebang": fix}.get
        self.run.side_effect = [
            Result(1), Result(stdout="v24.0.0"), Result(stdout="11.0.0"), Result(), Result(),
            Result(stdout=phone_runner.OMNIROUTE_VERSION),
        ]
        self.runner.job_omniroute_update()
        self.assertEqual(self.run.call_args_list[-2:], [
            mock.call([fix, str(binary), str(script)], timeout=10),
            mock.call([node, str(script), "--version"], timeout=10),
        ])

    def test_update_reports_errno_path_and_interpreter(self):
        binary = self.runner.home / "omniroute"
        binary.write_text("#!/missing/interpreter\n")
        self.which.side_effect = {"omniroute": str(binary)}.get
        error = FileNotFoundError(2, "No such file or directory", str(binary))
        self.run.side_effect = [
            error, Result(stdout="v24.0.0"), Result(stdout="11.0.0"), Result(), error,
        ]
        reply = self.runner.job_omniroute_update()
        self.assertIn("[Errno 2] No such file or directory", reply)
        self.assertIn(f"path {binary}, interpreter /missing/interpreter", reply)
        self.spawn.assert_not_called()

    def test_update_reports_installed_version_mismatch(self):
        self.run.side_effect = [
            Result(1), Result(stdout="v24.0.0"), Result(stdout="11.0.0"),
            Result(), Result(stdout="3.8.56"),
        ]
        reply = self.runner.run_job({"body": "JOB: omniroute-update"})
        self.assertIn("expected 3.8.55, got 3.8.56 from /termux/bin/omniroute", reply)
        self.spawn.assert_not_called()

    def test_update_reports_versions_when_pkg_does_not_fix_node(self):
        self.run.side_effect = [
            Result(1), Result(stdout="v23.2.0"), Result(stdout="10.9.0"),
            Result(), Result(stdout="v27.0.0"), Result(stdout="11.0.0"),
        ]
        reply = self.runner.run_job({"body": "JOB: omniroute-update"})
        self.assertIn("Node v27.0.0, npm 11.0.0", reply)
        self.assertEqual(self.run.call_count, 6)

    def test_update_suggests_latest_if_pin_is_unavailable(self):
        self.run.side_effect = [
            Result(1), Result(stdout="v24.0.0"), Result(stdout="11.0.0"),
            Result(1, stderr="npm error code ETARGET\nNo matching version found for omniroute@3.8.55"),
            Result(stdout="3.9.0\n"),
        ]
        reply = self.runner.run_job({"body": "JOB: omniroute-update"})
        self.assertIn("Pinned version 3.8.55 is unavailable", reply)
        self.assertIn("Suggested latest version: 3.9.0", reply)
        self.assertEqual(self.run.call_args.args[0], ["npm", "view", "omniroute@latest", "version"])
        self.spawn.assert_not_called()

    def test_watchdog_restarts_a_dead_service_without_installing(self):
        root = self.runner._omniroute_dir
        root.mkdir()
        (root / "enabled").touch()
        self.run.return_value = Result(stdout=phone_runner.OMNIROUTE_VERSION)
        self.runner._omniroute_http.return_value = None
        self.runner._omniroute_keep_alive()
        self.runner._omniroute_keep_alive()
        self.spawn.assert_called_once()
        self.run.assert_called_once_with(["/termux/bin/omniroute", "--version"], timeout=10)

    def test_status_parses_quota_and_preserves_unknown(self):
        self.runner._omniroute_pid = mock.Mock(return_value=1234)
        self.assertEqual(
            self.runner._omniroute_status(),
            "OmniRoute: running, connected providers 4, 1 exhausted, 1 approaching, 1 healthy",
        )
        self.assertEqual(phone_runner._omniroute_public_snapshot(self.payload)[-1],
                         {"provider_id": "sambanova", "state": "unknown"})

    def test_telemetry_edits_one_comment_and_never_exports_untrusted_fields(self):
        self.runner._omniroute_pid = mock.Mock(return_value=1234)
        self.runner._gh_json = mock.Mock(side_effect=[
            [[{"title": "OmniRoute telemetry (auto)", "number": 91}]],
            [[{"id": 71, "body": "<!-- phone-runner:omniroute-telemetry -->",
               "user": {"login": OWNER}}]],
        ])
        self.runner._gh = mock.Mock()
        fake_key = "fixture-value-to-exclude"
        self.payload["providers"][0].update(apiKey=fake_key, name=fake_key)
        self.payload["providers"].extend([
            {"provider": fake_key, "percentRemaining": 100},
            {"provider": "chatgpt-web", "percentRemaining": 100},
            {"provider": "opencode", "resetAt": fake_key, "percentRemaining": fake_key},
        ])
        reply = self.runner.run_job({"body": "JOB: omniroute-telemetry"})
        self.assertEqual(reply, "OmniRoute telemetry published")
        self.runner._gh.assert_called_once()
        args = self.runner._gh.call_args.args[0]
        self.assertEqual(args[1:4], [f"repos/{OWNER}/Opencode-/issues/comments/71", "-X", "PATCH"])
        self.assertNotIn(fake_key, str(args) + reply)
        self.assertNotIn("chatgpt-web", str(args))
        self.assertIn('"reset_at": "2026-12-10T01:00:00+00:00"', args[-1])

    def test_discovery_never_probes_owner_processes(self):
        proc = Path(self.runner.home) / "proc"
        proc.mkdir()
        self.runner.proc_root = proc
        root = self.runner.home / "llm-qwen4"
        commands = [
            ["-m", str(root / "models/normal.gguf"), "--lora-scaled", "adapter.gguf:1.8"],
            ["-m", str(root / "models/owner/revision/fallback.gguf")],
            ["-m", str(root / "models/normal.gguf"), "--api-key-file",
             str(root / ".qwen4-runtime/session.key")],
            ["-m", str(root / "models/normal.gguf")],
        ]
        for pid, argv in enumerate(commands, 1):
            entry = proc / str(pid)
            entry.mkdir()
            (entry / "cmdline").write_bytes(
                ("\0".join(["llama-server", *argv, "--port", str(8000 + pid)]) + "\0").encode()
            )
        self.runner._omniroute_http.return_value = {"data": []}
        self.assertEqual(self.runner._omniroute_local_port(), 8004)
        self.runner._omniroute_http.assert_called_once_with("/v1/models", port=8004)

    def test_local_registration_creates_only_credential_free_phone_provider(self):
        del self.runner._omniroute_register_local
        self.runner._omniroute_dir.mkdir()
        self.runner._omniroute_local_port = mock.Mock(return_value=8099)
        base_url = f"http://{phone_runner.OMNIROUTE_HOST}:8099/v1"
        provider = "openai-compatible-chat-123"
        self.runner._omniroute_api.side_effect = [
            {"nodes": []}, {"node": {"id": provider, "baseUrl": base_url}},
            {"connections": []}, {},
        ]
        self.runner._omniroute_register_local()
        self.runner._omniroute_api.assert_has_calls([
            mock.call("GET", "/api/provider-nodes"),
            mock.call("POST", "/api/provider-nodes", {
                "name": "phone-local", "prefix": "phone-local", "type": "openai-compatible",
                "apiType": "chat", "baseUrl": base_url,
            }),
            mock.call("GET", "/api/providers"),
            mock.call("POST", "/api/providers", {
                "provider": provider, "name": "phone-local", "allowNoCredential": True,
            }),
        ])

    def test_watchdog_publishes_every_fifteen_minutes(self):
        self.runner._omniroute_dir.mkdir()
        (self.runner._omniroute_dir / "enabled").touch()
        self.runner._omniroute_pid = mock.Mock(return_value=1234)
        self.runner._epoch = mock.Mock(side_effect=[0, 899, 900])
        self.runner.job_omniroute_telemetry = mock.Mock()
        for _ in range(3):
            self.runner._omniroute_keep_alive()
        self.assertEqual(self.runner.job_omniroute_telemetry.call_count, 2)

    def test_service_discards_upstream_output(self):
        log = self.runner.home / "omniroute.log"
        self.which.side_effect = None
        self.which.return_value = None
        with mock.patch.object(phone_runner.subprocess, "Popen") as popen, mock.patch.object(
            phone_runner.signal, "signal"
        ):
            popen.return_value.wait.return_value = 0
            self.assertEqual(phone_runner._launch_omniroute(log), 0)
        args, options = popen.call_args
        self.assertEqual(args[0][:3], ["omniroute", "serve", "--headless"])
        for name in ("OMNIROUTE_SERVER_HOST", "API_HOST", "HOST"):
            self.assertEqual(options["env"][name], phone_runner.OMNIROUTE_HOST)
        self.assertEqual(options["stdout"], subprocess.DEVNULL)
        self.assertEqual(options["stderr"], subprocess.DEVNULL)
        self.assertEqual(len(log.read_text().splitlines()), 2)


if __name__ == "__main__":
    unittest.main()
