#!/usr/bin/env python3

import argparse
import fcntl
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

OWNER = "someonee12345678-hue"
WORKFLOWS_REPO = f"{OWNER}/workflows"
REPO_NAMES = ("apccs", "uclrcde", "workflows", "Opencode-", "deepseek-phone-bridge")
ORDERED_REPOS = tuple(f"{OWNER}/{name}" for name in REPO_NAMES)
ALLOWED_REPOS = set(ORDERED_REPOS)
_REPO_BY_LOWER_NAME = {name.lower(): f"{OWNER}/{name}" for name in REPO_NAMES}

TEST_COMMANDS = {
    "apccs": ["python3", "tools/run_all_tests.py"],
    "uclrcde": ["python3", "tools/run_all_tests.py"],
}

HOLD_LABELS = {"hold", "do-not-merge", "do not merge"}
READY_TEXT = "Ready to merge."
CLAUDE_MARKER = "Generated with [Claude Code]"
CODEX_LOGIN = "chatgpt-codex-connector"
CODEX_OK = "Didn't find any major issues"
OPENCODE_LOGIN = "github-actions"
OPENCODE_OK = "APPROVED"
MERGE_COMMENT = (
    "Merged by Micah's phone runner. "
    "Undo: open this pull request and tap Revert."
)

POLL_SECONDS = 120
SWEEP_SECONDS = 30 * 60
TEST_TIMEOUT = 60 * 60

PR_FIELDS = ",".join(
    (
        "number",
        "title",
        "body",
        "author",
        "isDraft",
        "labels",
        "mergeable",
        "mergeStateStatus",
        "headRefOid",
        "headRepository",
        "headRepositoryOwner",
        "isCrossRepository",
        "commits",
        "comments",
        "reviews",
        "statusCheckRollup",
        "state",
    )
)

OK_CONCLUSIONS = {"SUCCESS", "NEUTRAL", "SKIPPED"}
FAILED_CHECK_STATES = {"FAILURE", "ERROR", "CANCELLED", "TIMED_OUT"}
PENDING_CHECK_STATES = {"PENDING", "EXPECTED", "QUEUED", "IN_PROGRESS"}


class CommandError(Exception):
    def __init__(self, args, returncode, stderr=""):
        self.args = list(args)
        self.returncode = returncode
        self.stderr = stderr or ""
        super().__init__(f"command failed ({returncode}): {self.args[0]}")


def redact(text):
    text = text or ""
    return re.sub(
        r"(gh[pousr]_[A-Za-z0-9]+|github_pat_[A-Za-z0-9_]+)",
        "[redacted]",
        text,
    )


class CommandRunner:
    def run(self, args, cwd=None, input_text=None, timeout=None):
        args = list(args)
        try:
            return subprocess.run(
                args,
                cwd=str(cwd) if cwd is not None else None,
                input=input_text,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except FileNotFoundError as error:
            raise CommandError(args, 127, str(error))
        except subprocess.TimeoutExpired as error:
            raise CommandError(args, 124, str(error))


class FileLock:
    def __init__(self, path):
        self.path = Path(path)
        self.handle = None

    def acquire(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(self.path, "a+")
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            handle.close()
            return False
        self.handle = handle
        return True

    def release(self):
        if self.handle is None:
            return
        try:
            fcntl.flock(self.handle.fileno(), fcntl.LOCK_UN)
        finally:
            self.handle.close()
            self.handle = None


def parse_time(value):
    if not value:
        return None
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def normalize_review_text(text):
    return (text or "").replace("\u2019", "'").replace("\u2018", "'")


class PhoneRunner:
    def __init__(
        self,
        home=None,
        runner=None,
        sleep=None,
        logger=None,
        poll_seconds=POLL_SECONDS,
        sweep_seconds=SWEEP_SECONDS,
    ):
        self.home = Path(home) if home is not None else Path.home()
        self.repos_dir = self.home / "repos"
        self.stop_file = self.home / "STOP-phone-runner"
        self.lock_file = self.home / ".phone-runner.lock"
        self.commands = runner or CommandRunner()
        self.sleep = sleep or time.sleep
        self._logger = logger
        self.poll_seconds = poll_seconds
        self.sweep_seconds = sweep_seconds

    def log(self, message):
        if self._logger is not None:
            self._logger(redact(str(message)))
            return
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{stamp}] {redact(str(message))}", flush=True)

    def _run_with_retries(self, args, retries=3, cwd=None, timeout=None):
        delay = 2
        last_error = None
        for attempt in range(retries):
            try:
                process = self.commands.run(args, cwd=cwd, timeout=timeout)
            except CommandError as error:
                last_error = error
            else:
                if process.returncode == 0:
                    return process
                last_error = CommandError(
                    args, process.returncode, process.stderr
                )
            if attempt < retries - 1:
                self.log(
                    f"Command failed; backing off {delay}s "
                    f"({redact(last_error.stderr).strip()[:200]})"
                )
                self.sleep(delay)
                delay = min(delay * 2, 60)
        if last_error is not None and last_error.returncode == 127:
            return None
        return None

    def _gh(self, args, retries=3):
        return self._run_with_retries(["gh"] + list(args), retries=retries)

    def _git(self, args, retries=3):
        return self._run_with_retries(["git"] + list(args), retries=retries)

    def _gh_json(self, args, retries=3):
        process = self._gh(args, retries=retries)
        if process is None:
            return None
        try:
            return json.loads(process.stdout or "null")
        except (TypeError, ValueError):
            return None

    def normalize_repo(self, value):
        if not value:
            return None
        text = str(value).strip().rstrip("/")
        if "/" in text:
            owner, name = text.split("/", 1)
            if owner.lower() != OWNER.lower() or "/" in name:
                return None
            text = name
        return _REPO_BY_LOWER_NAME.get(text.lower())

    @staticmethod
    def repo_name(repo):
        return repo.split("/", 1)[1]

    def list_jobs(self):
        data = self._gh_json(
            [
                "issue",
                "list",
                "-R",
                WORKFLOWS_REPO,
                "--label",
                "phone-job",
                "--state",
                "open",
                "--limit",
                "100",
                "--json",
                "number,title,body,author,labels",
            ]
        )
        if not data:
            return []
        jobs = []
        for issue in data:
            author = (issue.get("author") or {}).get("login")
            labels = {
                (label.get("name") or "").strip().lower()
                for label in issue.get("labels") or []
            }
            if author != OWNER:
                continue
            if "phone-job" not in labels:
                continue
            jobs.append(issue)
        jobs.sort(key=lambda item: item.get("number") or 0)
        return jobs

    def parse_job(self, body):
        lines = (body or "").lstrip("\ufeff").splitlines()
        if not lines:
            return None, {}
        first = lines[0].strip()
        if not first.upper().startswith("JOB:"):
            return None, {}
        job_type = first.split(":", 1)[1].strip().lower()
        fields = {}
        for line in lines[1:]:
            stripped = line.strip()
            if not stripped or ":" not in stripped:
                continue
            key, value = stripped.split(":", 1)
            key = key.strip().upper()
            if key:
                fields[key] = value.strip()
        return job_type, fields

    def stop_issue_in(self, repo):
        data = self._gh_json(
            [
                "issue",
                "list",
                "-R",
                repo,
                "--state",
                "open",
                "--limit",
                "1000",
                "--json",
                "number,title",
            ]
        )
        if data is None:
            return None
        for issue in data:
            title = (issue.get("title") or "").strip()
            if title.upper().startswith("STOP"):
                return True
        return False

    def global_stop_requested(self):
        if self.stop_file.exists():
            return True
        found = self.stop_issue_in(WORKFLOWS_REPO)
        return found is None or found

    def stop_requested(self, repo=None):
        if self.global_stop_requested():
            return True
        if repo and repo != WORKFLOWS_REPO:
            found = self.stop_issue_in(repo)
            return found is None or found
        return False

    def sync_repo(self, repo):
        name = self.repo_name(repo)
        destination = self.repos_dir / name
        self.repos_dir.mkdir(parents=True, exist_ok=True)
        if (destination / ".git").exists():
            process = self._git(["-C", str(destination), "pull", "--ff-only"])
            if process is None or process.returncode != 0:
                return False, f"Could not update {repo}."
            return True, f"Updated {repo}."
        if destination.exists():
            return False, (
                f"Could not clone {repo}: {destination} exists but is not a git clone."
            )
        process = self._gh(["repo", "clone", repo, str(destination)])
        if process is None or process.returncode != 0:
            return False, f"Could not clone {repo}."
        return True, f"Cloned {repo}."

    def summarize(self, header, text, limit=40):
        lines = [header]
        body = [line.rstrip() for line in (text or "").splitlines() if line.strip()]
        room = max(limit - 1, 0)
        if len(body) > room:
            body = body[-room:]
        lines.extend(body)
        return "\n".join(redact(line) for line in lines[:limit])

    def run_test(self, repo):
        name = self.repo_name(repo)
        command = TEST_COMMANDS.get(name)
        if not command:
            return False, f"No test command is set for {repo}."
        synced, message = self.sync_repo(repo)
        if not synced:
            return False, message
        destination = self.repos_dir / name
        try:
            process = self.commands.run(
                list(command), cwd=destination, timeout=TEST_TIMEOUT
            )
        except CommandError as error:
            return False, f"Test command could not run: {error.args[0]}."
        output = (process.stdout or "") + (process.stderr or "")
        status = "PASS" if process.returncode == 0 else "FAIL"
        header = f"Test {repo}: {status} (exit {process.returncode})"
        return process.returncode == 0, self.summarize(header, output)

    def comment_issue(self, repo, number, body):
        process = self._gh(
            ["issue", "comment", str(number), "-R", repo, "--body", body]
        )
        return process is not None and process.returncode == 0

    def close_issue(self, repo, number):
        process = self._gh(["issue", "close", str(number), "-R", repo])
        return process is not None and process.returncode == 0

    def comment_pr(self, repo, number, body):
        process = self._gh(
            ["pr", "comment", str(number), "-R", repo, "--body", body]
        )
        return process is not None and process.returncode == 0

    def newest_commit_time(self, pull_request):
        newest = None
        for commit in pull_request.get("commits") or []:
            moment = parse_time(
                commit.get("committedDate") or commit.get("authoredDate")
            )
            if moment is not None and (newest is None or moment > newest):
                newest = moment
        return newest

    def check_runs_finished(self, pull_request):
        for context in pull_request.get("statusCheckRollup") or []:
            name = (
                context.get("name")
                or context.get("context")
                or context.get("__typename")
                or "check"
            )
            has_check_fields = (
                context.get("status") is not None
                or context.get("conclusion") is not None
                or (context.get("__typename") or "") == "CheckRun"
            )
            if has_check_fields:
                status = (context.get("status") or "").upper()
                conclusion = (context.get("conclusion") or "").upper()
                if status != "COMPLETED":
                    return False, f"Check has not finished: {name}."
                if conclusion not in OK_CONCLUSIONS:
                    return False, f"Check failed or was cancelled: {name} ({conclusion})."
                continue
            state = (context.get("state") or "").upper()
            if state == "SUCCESS":
                continue
            if state in PENDING_CHECK_STATES:
                return False, f"Status check has not finished: {name}."
            if state in FAILED_CHECK_STATES:
                return False, f"Status check failed or was cancelled: {name} ({state})."
            return False, f"Status check is not successful: {name} ({state})."
        return True, ""

    def independent_review_ok(self, pull_request, newest):
        author = ((pull_request.get("author") or {}).get("login") or "").lower()
        for comment in pull_request.get("comments") or []:
            login = ((comment.get("author") or {}).get("login") or "").lower()
            moment = parse_time(comment.get("createdAt"))
            body = comment.get("body") or ""
            if moment is None or newest is None or moment <= newest:
                continue
            if login == author:
                continue
            if login == CODEX_LOGIN and CODEX_OK in normalize_review_text(body):
                return True, ""
            if login == OPENCODE_LOGIN and OPENCODE_OK in body:
                return True, ""
        for review in pull_request.get("reviews") or []:
            login = ((review.get("author") or {}).get("login") or "").lower()
            moment = parse_time(review.get("submittedAt") or review.get("createdAt"))
            body = review.get("body") or ""
            if moment is None or newest is None or moment <= newest:
                continue
            if login == author:
                continue
            if login == CODEX_LOGIN and CODEX_OK in normalize_review_text(body):
                return True, ""
        return False, "Claude-written pull request has no independent bot review."

    def merge_allowed(self, repo, pull_request):
        if self.stop_file.exists():
            return False, "STOP file is set."
        repos = [repo]
        if WORKFLOWS_REPO not in repos:
            repos.append(WORKFLOWS_REPO)
        for current in repos:
            found = self.stop_issue_in(current)
            if found is None:
                return False, f"Could not check {current} for STOP issues."
            if found:
                return False, f"A STOP issue is open in {current}."

        labels = {
            (label.get("name") or "").strip().lower()
            for label in pull_request.get("labels") or []
        }
        blocked = labels & HOLD_LABELS
        if blocked:
            return False, f"Label blocks merge: {sorted(blocked)[0]}."

        checks_ok, reason = self.check_runs_finished(pull_request)
        if not checks_ok:
            return False, reason

        if pull_request.get("isCrossRepository") is True:
            return False, "Pull request comes from a fork."
        head_owner = (pull_request.get("headRepositoryOwner") or {}).get("login")
        head_repo = (pull_request.get("headRepository") or {}).get("name")
        if head_owner is not None and head_owner.lower() != OWNER.lower():
            return False, "Pull request comes from another owner."
        if head_repo is not None and head_repo != self.repo_name(repo):
            return False, "Pull request comes from another repository."
        if pull_request.get("isCrossRepository") is None and (
            head_owner is None or head_repo is None
        ):
            return False, "Could not confirm the pull request is in this repository."

        mergeable = (pull_request.get("mergeable") or "").upper()
        if mergeable != "MERGEABLE":
            return False, f"Pull request does not merge cleanly ({mergeable or 'unknown'})."

        newest = self.newest_commit_time(pull_request)
        if newest is None:
            return False, "Could not find the newest commit time."

        ready_found = False
        for comment in pull_request.get("comments") or []:
            login = ((comment.get("author") or {}).get("login") or "")
            moment = parse_time(comment.get("createdAt"))
            if login != OWNER or moment is None:
                continue
            if moment <= newest:
                continue
            if READY_TEXT in (comment.get("body") or ""):
                ready_found = True
                break
        if not ready_found:
            return False, (
                f"No \"{READY_TEXT}\" comment from {OWNER} newer than the newest commit."
            )

        if CLAUDE_MARKER in (pull_request.get("body") or ""):
            approved, reason = self.independent_review_ok(pull_request, newest)
            if not approved:
                return False, reason

        return True, "All merge rules pass."

    def try_merge(self, repo, number):
        pull_request = self._gh_json(
            ["pr", "view", str(number), "-R", repo, "--json", PR_FIELDS]
        )
        if pull_request is None:
            return False, f"Could not read pull request #{number} in {repo}."
        allowed, reason = self.merge_allowed(repo, pull_request)
        if not allowed:
            return False, reason
        if pull_request.get("isDraft"):
            process = self._gh(["pr", "ready", str(number), "-R", repo])
            if process is None or process.returncode != 0:
                return False, f"Could not mark pull request #{number} ready."
        process = self._gh(["pr", "merge", str(number), "-R", repo, "--merge"])
        if process is None or process.returncode != 0:
            return False, f"Could not merge pull request #{number} in {repo}."
        self.comment_pr(repo, number, MERGE_COMMENT)
        return True, f"Merged pull request #{number} in {repo}."

    def process_job(self, issue):
        number = issue.get("number")
        if number is None:
            return
        job_type, fields = self.parse_job(issue.get("body"))
        if job_type is None:
            result = "unknown job type"
        elif job_type == "sync":
            repo = self.normalize_repo(fields.get("REPO"))
            if repo is None:
                result = "Refused: REPO must be one of the five allowed repositories."
            else:
                _, result = self.sync_repo(repo)
        elif job_type == "test":
            repo = self.normalize_repo(fields.get("REPO"))
            if repo is None:
                result = "Refused: REPO must be one of the five allowed repositories."
            else:
                _, result = self.run_test(repo)
        elif job_type == "merge":
            repo = self.normalize_repo(fields.get("REPO"))
            raw_pr = str(fields.get("PR") or "").strip()
            if repo is None:
                result = "Refused: REPO must be one of the five allowed repositories."
            elif not raw_pr.isdigit():
                result = "Refused: PR must be a pull request number."
            else:
                merged, reason = self.try_merge(repo, int(raw_pr))
                result = reason if merged else f"Not merged: {reason}"
        else:
            result = "unknown job type"
        self.comment_issue(WORKFLOWS_REPO, number, result)
        self.close_issue(WORKFLOWS_REPO, number)

    def sweep(self):
        merged = []
        for repo in ORDERED_REPOS:
            if self.global_stop_requested():
                return merged
            if repo != WORKFLOWS_REPO:
                found = self.stop_issue_in(repo)
                if found is None or found:
                    continue
            data = self._gh_json(
                [
                    "pr",
                    "list",
                    "-R",
                    repo,
                    "--state",
                    "open",
                    "--limit",
                    "100",
                    "--json",
                    "number",
                ]
            )
            if data is None:
                continue
            for item in data:
                number = item.get("number")
                if number is None:
                    continue
                if self.global_stop_requested():
                    return merged
                if repo != WORKFLOWS_REPO:
                    found = self.stop_issue_in(repo)
                    if found is None or found:
                        break
                ok, reason = self.try_merge(repo, int(number))
                if ok:
                    merged.append(f"{repo}#{number}")
                else:
                    self.log(f"Skipped {repo}#{number}: {reason}")
        return merged

    def run(self, once=False):
        lock = FileLock(self.lock_file)
        if not lock.acquire():
            self.log("Another phone runner is already running; stopping this copy.")
            return 1
        try:
            self.log("Phone runner started.")
            last_sweep = 0.0
            while True:
                if self.stop_requested():
                    self.log("STOP is set; no jobs or merges will run.")
                else:
                    for issue in self.list_jobs():
                        if self.stop_requested():
                            break
                        self.process_job(issue)
                    now = time.monotonic()
                    if last_sweep == 0.0 or now - last_sweep >= self.sweep_seconds:
                        for merged in self.sweep():
                            self.log(f"Merged {merged}.")
                        last_sweep = now
                if once:
                    return 0
                self.sleep(self.poll_seconds)
        finally:
            lock.release()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Micah's phone runner")
    parser.add_argument("--once", action="store_true", help="run one cycle and exit")
    parser.add_argument("--home", default=None, help="home folder to use")
    parser.add_argument(
        "--poll-seconds",
        type=int,
        default=POLL_SECONDS,
        help="seconds between GitHub checks",
    )
    arguments = parser.parse_args(argv)
    runner = PhoneRunner(
        home=arguments.home,
        poll_seconds=arguments.poll_seconds,
    )
    return runner.run(once=arguments.once)


if __name__ == "__main__":
    sys.exit(main())
