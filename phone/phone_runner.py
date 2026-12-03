#!/usr/bin/env python3
import json
import os
import posixpath
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

OWNER = "someonee12345678-hue"
WORKFLOWS = "workflows"
ALLOWED_REPOS = ("apccs", "uclrcde", "workflows", "Opencode-", "deepseek-phone-bridge")
APPLY_REPOS = ("apccs", "uclrcde", "workflows", "deepseek-phone-bridge")
REPO_LOOKUP = {name.lower(): name for name in ALLOWED_REPOS}
TEST_COMMANDS = {
    "apccs": ["python3", "tools/run_all_tests.py"],
    "uclrcde": ["python3", "tools/run_all_tests.py"],
}
STOP_LABELS = {"hold", "do-not-merge", "do not merge"}
READY_TEXT = "Ready to merge."
CLAUDE_MARKER = "Generated with [Claude Code]"
CODEX_TEXT = "Didn't find any major issues"
MERGE_COMMENT = "Merged by Micah's phone runner. Undo: open this pull request and tap Revert."
UNKNOWN_JOB = "unknown job type"
BRIDGE_REPO = "deepseek-phone-bridge"
BRIDGE_TITLE = "[Build-APK]"
BRIDGE_BODY = "PHONE-BRIDGE-BUILD-APK/1"
MAX_SUMMARY_LINES = 40


class GitHubError(RuntimeError):
    pass


def run_cmd(args, cwd=None, input_text=None):
    return subprocess.run(
        args,
        cwd=str(cwd) if cwd else None,
        input=input_text,
        capture_output=True,
        text=True,
        check=False,
    )


def _redact(text):
    text = re.sub(r"(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]+", "[redacted]", text or "")
    text = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "[redacted]", text)
    return text


def _parse_time(value):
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
    return parsed.astimezone(timezone.utc)


def parse_job(body):
    lines = (body or "").splitlines()
    if not lines:
        return "", {}
    first = lines[0].strip()
    if not first.upper().startswith("JOB:"):
        return "", {}
    job_type = first.split(":", 1)[1].strip().lower()
    fields = {}
    for line in lines[1:]:
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().upper()
        if key:
            fields[key] = value.strip()
    return job_type, fields


def normalize_repo(value):
    if not value:
        return None
    text = str(value).strip()
    if "/" in text:
        parts = text.split("/")
        if len(parts) != 2 or parts[0].lower() != OWNER.lower():
            return None
        text = parts[1]
    return REPO_LOOKUP.get(text.lower())


def normalize_pr(value):
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _strip_diff_path(value):
    text = (value or "").strip()
    if "\t" in text:
        text = text.split("\t", 1)[0].strip()
    if text.startswith(("a/", "b/")):
        text = text[2:]
    return text


def _patch_files(patch_text):
    paths = set()
    symlinks = set()
    current = None
    in_header = False
    for line in (patch_text or "").splitlines():
        if line.startswith("diff --git "):
            match = re.match(r"diff --git a/(.+) b/(.+)$", line)
            current = None
            if match:
                old_path, new_path = match.group(1), match.group(2)
                if old_path != "/dev/null":
                    paths.add(old_path)
                if new_path != "/dev/null":
                    paths.add(new_path)
                current = new_path if new_path != "/dev/null" else old_path
            in_header = True
            continue
        if not in_header:
            continue
        if line.startswith(("@@", "Binary files ", "GIT binary patch")):
            in_header = False
            continue
        if line in {
            "new file mode 120000",
            "new mode 120000",
            "old mode 120000",
            "deleted file mode 120000",
        }:
            if current:
                symlinks.add(current)
            continue
        if line.startswith("--- "):
            path = _strip_diff_path(line[4:])
            if path and path != "/dev/null":
                paths.add(path)
            continue
        if line.startswith("+++ "):
            path = _strip_diff_path(line[4:])
            if path and path != "/dev/null":
                paths.add(path)
    return paths, symlinks


def _patch_path_problem(path):
    if not path:
        return "empty path"
    if path.startswith("/") or "\\" in path:
        return "outside the repository"
    normalized = posixpath.normpath(path)
    if normalized in {".", ".."} or normalized.startswith("../") or normalized.startswith("/"):
        return "outside the repository"
    if normalized == ".github" or normalized.startswith(".github/"):
        return "touches .github/"
    return None


def _validate_patch_path(patch):
    if not patch:
        return "missing PATCH"
    if patch.startswith("/") or "\\" in patch:
        return "PATCH must be a relative path"
    parts = patch.split("/")
    if ".." in parts:
        return "PATCH must not contain .."
    if len(parts) < 2 or parts[0] != "patches":
        return "PATCH must be under patches/"
    if not patch.endswith(".patch"):
        return "PATCH must end in .patch"
    return None


class PhoneRunner:
    def __init__(
        self,
        run=None,
        home=None,
        sleep=None,
        clock=None,
        gh_retries=3,
        poll_seconds=120,
        sweep_seconds=1800,
        base_backoff=2,
        max_backoff=120,
    ):
        self.run = run or run_cmd
        self.home = Path(home) if home else Path.home()
        self.repos_dir = self.home / "repos"
        self.stop_file = self.home / "STOP-phone-runner"
        self.lock_file = self.home / ".phone-runner.lock"
        self.sleep = sleep or time.sleep
        self.clock = clock or time.monotonic
        self.gh_retries = max(1, int(gh_retries))
        self.poll_seconds = poll_seconds
        self.sweep_seconds = sweep_seconds
        self.base_backoff = base_backoff
        self.max_backoff = max_backoff
        self._lock_owned = False

    def log(self, message):
        print(f"[phone-runner] {_redact(str(message))}", flush=True)

    def _backoff(self, attempt):
        delay = min(self.base_backoff * (2 ** attempt), self.max_backoff)
        if delay > 0:
            self.sleep(delay)

    def _safe_error(self, error):
        text = str(error).strip().splitlines()
        return _redact(text[0] if text else type(error).__name__)

    def _gh(self, args, retries=None):
        attempts = self.gh_retries if retries is None else max(1, int(retries))
        last = None
        for attempt in range(attempts):
            result = self.run(["gh"] + list(args))
            if result.returncode == 0:
                return result
            last = result
            if attempt + 1 < attempts:
                self._backoff(attempt)
        message = (getattr(last, "stderr", "") or getattr(last, "stdout", "") or "").strip()
        raise GitHubError(_redact(message) or "gh command failed")

    def _gh_json(self, args, default=None):
        result = self._gh(args)
        output = (result.stdout or "").strip()
        if not output:
            return [] if default is None else default
        try:
            return json.loads(output)
        except json.JSONDecodeError as error:
            raise GitHubError(f"could not read gh output: {error}") from error

    def _git(self, args, cwd=None):
        result = self.run(["git"] + list(args), cwd=cwd)
        if result.returncode != 0:
            message = (result.stderr or result.stdout or "").strip()
            raise GitHubError(_redact(message) or "git command failed")
        return result

    def acquire_lock(self):
        for _ in range(2):
            try:
                fd = os.open(str(self.lock_file), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                try:
                    pid_text = self.lock_file.read_text(encoding="utf-8").strip()
                    pid = int(pid_text)
                except (OSError, ValueError):
                    pid = None
                if pid and self._pid_alive(pid):
                    return False
                try:
                    self.lock_file.unlink()
                except OSError:
                    return False
                continue
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(str(os.getpid()))
            self._lock_owned = True
            return True
        return False

    @staticmethod
    def _pid_alive(pid):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        except OSError:
            return False
        return True

    def release_lock(self):
        if not self._lock_owned:
            return
        try:
            pid_text = self.lock_file.read_text(encoding="utf-8").strip()
            if pid_text == str(os.getpid()):
                self.lock_file.unlink()
        except OSError:
            pass
        self._lock_owned = False

    def repo_has_stop(self, repo):
        issues = self._gh_json(
            [
                "issue",
                "list",
                "--repo",
                f"{OWNER}/{repo}",
                "--state",
                "open",
                "--search",
                "STOP in:title",
                "--limit",
                "100",
                "--json",
                "title",
            ]
        )
        return any(str(item.get("title", "")).strip().upper().startswith("STOP") for item in issues)

    def is_stopped(self):
        if self.stop_file.exists():
            return True
        return self.repo_has_stop(WORKFLOWS)

    def list_jobs(self):
        issues = self._gh_json(
            [
                "issue",
                "list",
                "--repo",
                f"{OWNER}/{WORKFLOWS}",
                "--state",
                "open",
                "--label",
                "phone-job",
                "--author",
                OWNER,
                "--limit",
                "100",
                "--json",
                "number,title,body,author,labels",
            ]
        )
        jobs = []
        for issue in issues:
            author = ((issue.get("author") or {}).get("login") or "").lower()
            labels = {
                str((label or {}).get("name", "")).lower()
                for label in (issue.get("labels") or [])
            }
            if author == OWNER.lower() and "phone-job" in labels:
                jobs.append(issue)
        return sorted(jobs, key=lambda item: int(item.get("number", 0)))

    def comment_issue(self, number, body):
        self._gh(
            [
                "issue",
                "comment",
                str(number),
                "--repo",
                f"{OWNER}/{WORKFLOWS}",
                "--body",
                body,
            ]
        )

    def close_issue(self, number):
        self._gh(["issue", "close", str(number), "--repo", f"{OWNER}/{WORKFLOWS}"])

    def sync_repo(self, repo):
        destination = self.repos_dir / repo
        if (destination / ".git").is_dir():
            self._git(["fetch", "origin"], cwd=destination)
            self._git(["checkout", "main"], cwd=destination)
            self._git(["merge", "--ff-only", "origin/main"], cwd=destination)
            return f"Synced {OWNER}/{repo} (pulled)."
        self.repos_dir.mkdir(parents=True, exist_ok=True)
        self._git(["clone", f"https://github.com/{OWNER}/{repo}.git", str(destination)])
        return f"Synced {OWNER}/{repo} (cloned)."

    def job_sync(self, fields):
        repo = normalize_repo(fields.get("REPO"))
        if not repo:
            return f"refused: repository not allowed: {fields.get('REPO', '')}".strip()
        return self.sync_repo(repo)

    def job_test(self, fields):
        repo = normalize_repo(fields.get("REPO"))
        if not repo:
            return f"refused: repository not allowed: {fields.get('REPO', '')}".strip()
        command = TEST_COMMANDS.get(repo)
        if not command:
            return f"No test command for {repo}."
        try:
            self.sync_repo(repo)
        except GitHubError as error:
            return f"Sync failed for {repo}: {self._safe_error(error)}"
        destination = self.repos_dir / repo
        result = self.run(command, cwd=destination)
        ok = result.returncode == 0
        header = f"Tests for {repo}: {'PASSED' if ok else 'FAILED'} (exit {result.returncode})"
        output = ((result.stdout or "") + "\n" + (result.stderr or "")).strip().splitlines()
        lines = [header]
        if output:
            room = MAX_SUMMARY_LINES - 2
            lines.append("")
            lines.extend(output[-room:])
        return "\n".join(lines[:MAX_SUMMARY_LINES])

    def _read_origin_patch(self, patch):
        source = self.repos_dir / "Opencode-"
        self.sync_repo("Opencode-")
        sha = (self._git(["rev-parse", "origin/main"], cwd=source).stdout or "").strip()
        patch_text = (self._git(["show", f"origin/main:{patch}"], cwd=source).stdout or "")
        return sha, patch_text

    @staticmethod
    def _path_is_symlink(destination, path):
        current = Path(destination)
        for part in path.split("/"):
            if part in {"", "."}:
                continue
            current = current / part
            if current.is_symlink():
                return True
        return False

    @staticmethod
    def _write_patch(patch_text):
        handle = tempfile.NamedTemporaryFile("w", suffix=".patch", delete=False, encoding="utf-8")
        try:
            handle.write(patch_text)
        finally:
            handle.close()
        return handle.name

    @staticmethod
    def _apply_body(patch, sha, test_ok, test_exit, test_output):
        lines = []
        if test_exit is not None and not test_ok:
            lines.append(f"Tests failed (exit {test_exit}).")
            lines.append("")
        lines.append(
            f"Applied by the phone runner from Opencode-/{patch} at commit {sha}. "
            "The patch was written by OpenCode."
        )
        if test_exit is not None:
            lines.append("")
            lines.append(f"Tests: {'PASSED' if test_ok else 'FAILED'} (exit {test_exit})")
            output_lines = (test_output or "").splitlines()
            if output_lines:
                lines.append("")
                lines.extend(output_lines[-MAX_SUMMARY_LINES:])
        return "\n".join(lines)

    def job_apply(self, fields):
        repo = normalize_repo(fields.get("REPO"))
        if not repo or repo not in APPLY_REPOS:
            return f"refused: repository not allowed for apply: {fields.get('REPO', '')}".strip()

        patch = str(fields.get("PATCH") or "").strip()
        patch_problem = _validate_patch_path(patch)
        if patch_problem:
            return f"refused: {patch_problem}: {patch}".strip()

        branch = str(fields.get("BRANCH") or "").strip()
        if not branch or not re.fullmatch(r"[A-Za-z0-9_/-]+", branch):
            return f"refused: invalid branch: {branch}".strip()
        full_branch = f"phone/{branch}"

        title = str(fields.get("TITLE") or "").strip()
        if not title:
            return "refused: missing TITLE"

        try:
            sha, patch_text = self._read_origin_patch(patch)
        except GitHubError as error:
            return f"refused: could not read {patch} from Opencode- origin/main: {self._safe_error(error)}"
        if not patch_text.strip():
            return f"refused: patch is empty on Opencode- origin/main: {patch}"

        paths, symlinks = _patch_files(patch_text)
        if not paths:
            return f"refused: patch does not name any files: {patch}"
        for path in sorted(paths):
            problem = _patch_path_problem(path)
            if problem:
                return f"refused: patch {problem}: {path}"
        if symlinks:
            return f"refused: patch touches a symlink: {sorted(symlinks)[0]}"

        try:
            self.sync_repo(repo)
        except GitHubError as error:
            return f"Sync failed for {repo}: {self._safe_error(error)}"
        destination = self.repos_dir / repo

        for path in sorted(paths):
            if self._path_is_symlink(destination, path):
                return f"refused: patch touches a symlink: {path}"

        try:
            try:
                existing = self._git(["ls-remote", "--heads", "origin", full_branch], cwd=destination)
            except GitHubError as error:
                return f"Could not check branch {full_branch}: {self._safe_error(error)}"
            if (existing.stdout or "").strip():
                return f"refused: branch already exists on the remote: {full_branch}"

            try:
                self._git(["checkout", "-B", full_branch, "origin/main"], cwd=destination)
                temp_patch = self._write_patch(patch_text)
                try:
                    self._git(["apply", "--check", temp_patch], cwd=destination)
                    self._git(["apply", "--index", temp_patch], cwd=destination)
                finally:
                    try:
                        os.unlink(temp_patch)
                    except OSError:
                        pass
                self._git(["commit", "-m", title], cwd=destination)
            except GitHubError as error:
                return f"Patch did not apply to {repo}: {self._safe_error(error)}"

            test_ok = None
            test_exit = None
            test_output = ""
            if repo in TEST_COMMANDS:
                test_result = self.run(TEST_COMMANDS[repo], cwd=destination)
                test_ok = test_result.returncode == 0
                test_exit = test_result.returncode
                test_output = ((test_result.stdout or "") + "\n" + (test_result.stderr or "")).strip()

            body = self._apply_body(patch, sha, test_ok, test_exit, test_output)
            try:
                self._git(["push", "origin", full_branch], cwd=destination)
                created = self._gh(
                    [
                        "pr",
                        "create",
                        "--repo",
                        f"{OWNER}/{repo}",
                        "--base",
                        "main",
                        "--head",
                        full_branch,
                        "--title",
                        title,
                        "--body",
                        body,
                    ]
                )
            except GitHubError as error:
                return f"Apply failed for {repo}: {self._safe_error(error)}"
            url = (created.stdout or "").strip().splitlines()
            link = url[-1] if url else ""
            return f"Applied {repo} on {full_branch}. Pull request: {link or '(no link returned)'}"
        finally:
            self._git(["checkout", "main"], cwd=destination)

    def pr_data(self, repo, number):
        data = self._gh_json(
            [
                "pr",
                "view",
                str(number),
                "--repo",
                f"{OWNER}/{repo}",
                "--json",
                "number,title,body,isDraft,isCrossRepository,mergeable,mergeStateStatus,"
                "labels,headRepository,headRepositoryOwner,commits,statusCheckRollup,"
                "comments,reviews",
            ],
            default={},
        )
        if not isinstance(data, dict) or not data:
            raise GitHubError(f"could not read pull request {repo}#{number}")
        return data

    @staticmethod
    def _newest_commit_time(pr):
        commits = pr.get("commits") or []
        times = [_parse_time(commit.get("committedDate") or commit.get("authoredDate")) for commit in commits]
        times = [item for item in times if item is not None]
        return max(times) if times else None

    @staticmethod
    def _checks_pass(pr):
        for check in pr.get("statusCheckRollup") or []:
            typename = check.get("__typename")
            state = str(check.get("state") or "").upper()
            status = str(check.get("status") or "").upper()
            conclusion = str(check.get("conclusion") or "").upper()
            if typename == "StatusContext" or (state and not status):
                if state != "SUCCESS":
                    return False, f"status check not successful: {check.get('context', state)}"
                continue
            if status and status != "COMPLETED":
                return False, f"check still running: {check.get('name', status)}"
            if conclusion in {"FAILURE", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE", "STALE"}:
                return False, f"check failed or cancelled: {check.get('name', conclusion)}"
        return True, ""

    @staticmethod
    def _has_ready_comment(pr, newest):
        for comment in pr.get("comments") or []:
            author = ((comment.get("author") or {}).get("login") or "").lower()
            created = _parse_time(comment.get("createdAt"))
            if (
                author == OWNER.lower()
                and READY_TEXT in str(comment.get("body") or "")
                and created is not None
                and newest is not None
                and created > newest
            ):
                return True
        return False

    @staticmethod
    def _has_independent_review(pr, newest):
        codex_logins = {"chatgpt-codex-connector", "chatgpt-codex-connector[bot]"}
        actions_logins = {"github-actions", "github-actions[bot]"}
        for comment in pr.get("comments") or []:
            author = ((comment.get("author") or {}).get("login") or "").lower()
            created = _parse_time(comment.get("createdAt"))
            if created is None or newest is None or created <= newest:
                continue
            body = str(comment.get("body") or "")
            if author in codex_logins and CODEX_TEXT in body:
                return True
            if author in actions_logins and "APPROVED" in body:
                return True
        for review in pr.get("reviews") or []:
            author = ((review.get("author") or {}).get("login") or "").lower()
            submitted = _parse_time(review.get("submittedAt"))
            if submitted is None or newest is None or submitted <= newest:
                continue
            body = str(review.get("body") or "")
            if author in codex_logins and CODEX_TEXT in body:
                return True
        return False

    def check_merge_rules(self, repo, number):
        repo = normalize_repo(repo)
        if not repo:
            return False, "repository not allowed"
        if self.stop_file.exists():
            return False, "STOP file is present"
        if self.repo_has_stop(WORKFLOWS) or (repo != WORKFLOWS and self.repo_has_stop(repo)):
            return False, "STOP issue is open"

        pr = self.pr_data(repo, number)
        for _ in range(3):
            mergeable = str(pr.get("mergeable") or "").upper()
            merge_state = str(pr.get("mergeStateStatus") or "").upper()
            if mergeable != "UNKNOWN" and merge_state != "UNKNOWN":
                break
            self.sleep(5)
            pr = self.pr_data(repo, number)

        labels = {str((label or {}).get("name", "")).strip().lower() for label in (pr.get("labels") or [])}
        blocked = labels & STOP_LABELS
        if blocked:
            return False, f"blocked label: {sorted(blocked)[0]}"

        head_owner = ((pr.get("headRepositoryOwner") or {}).get("login") or "").lower()
        head_repo = ((pr.get("headRepository") or {}).get("name") or "").lower()
        if pr.get("isCrossRepository") or head_owner != OWNER.lower() or head_repo != repo.lower():
            return False, "pull request comes from a fork"

        if str(pr.get("mergeable") or "").upper() != "MERGEABLE":
            return False, "pull request does not merge cleanly"
        if str(pr.get("mergeStateStatus") or "").upper() in {"DIRTY", "UNKNOWN"}:
            return False, "pull request merge state is not ready"

        checks_ok, check_reason = self._checks_pass(pr)
        if not checks_ok:
            return False, check_reason

        newest = self._newest_commit_time(pr)
        if newest is None:
            return False, "pull request has no commits"
        if not self._has_ready_comment(pr, newest):
            return False, "missing Ready to merge. comment from the owner"

        if CLAUDE_MARKER in str(pr.get("body") or ""):
            if not self._has_independent_review(pr, newest):
                return False, "missing independent review"

        return True, "ready"

    def merge_pr(self, repo, number):
        repo = normalize_repo(repo)
        if not repo:
            raise GitHubError("repository not allowed")
        pr = self.pr_data(repo, number)
        if pr.get("isDraft"):
            self._gh(["pr", "ready", str(number), "--repo", f"{OWNER}/{repo}"])
        self._gh(["pr", "merge", str(number), "--repo", f"{OWNER}/{repo}", "--merge"], retries=1)
        self._gh(
            ["pr", "comment", str(number), "--repo", f"{OWNER}/{repo}", "--body", MERGE_COMMENT],
            retries=1,
        )

    def job_merge(self, fields):
        repo = normalize_repo(fields.get("REPO"))
        if not repo:
            return f"refused: repository not allowed: {fields.get('REPO', '')}".strip()
        number = normalize_pr(fields.get("PR"))
        if number is None:
            return f"refused: invalid PR: {fields.get('PR', '')}".strip()
        ok, reason = self.check_merge_rules(repo, number)
        if not ok:
            return f"Not merged {repo}#{number}: {reason}"
        try:
            self.merge_pr(repo, number)
        except GitHubError as error:
            return f"Merge failed for {repo}#{number}: {self._safe_error(error)}"
        return f"Merged {repo}#{number}."

    def job_bridge_build(self, fields):
        issues = self._gh_json(
            [
                "issue",
                "list",
                "--repo",
                f"{OWNER}/{BRIDGE_REPO}",
                "--state",
                "open",
                "--limit",
                "1000",
                "--json",
                "number,title,url",
            ]
        )
        for item in issues:
            if str(item.get("title") or "").strip() == BRIDGE_TITLE:
                number = item.get("number")
                link = item.get("url") or f"https://github.com/{OWNER}/{BRIDGE_REPO}/issues/{number}"
                return f"refused: an open [Build-APK] issue already exists: {link}"
        created = self._gh(
            [
                "issue",
                "create",
                "--repo",
                f"{OWNER}/{BRIDGE_REPO}",
                "--title",
                BRIDGE_TITLE,
                "--body",
                BRIDGE_BODY,
            ]
        )
        lines = (created.stdout or "").strip().splitlines()
        link = lines[-1] if lines else ""
        return f"Opened build request: {link or '(no link returned)'}"

    def run_job(self, issue):
        job_type, fields = parse_job(issue.get("body"))
        if job_type == "sync":
            return self.job_sync(fields)
        if job_type == "test":
            return self.job_test(fields)
        if job_type == "merge":
            return self.job_merge(fields)
        if job_type == "apply":
            return self.job_apply(fields)
        if job_type == "bridge-build":
            return self.job_bridge_build(fields)
        return UNKNOWN_JOB

    def process_job(self, issue):
        number = issue.get("number")
        try:
            result = self.run_job(issue)
        except GitHubError as error:
            result = f"Job failed: {self._safe_error(error)}"
        except Exception as error:
            result = f"Job failed: {self._safe_error(error)}"
        self.comment_issue(number, result)
        self.close_issue(number)
        self.log(f"job {number}: {result.splitlines()[0] if result else ''}")
        return result

    def process_next_job(self):
        if self.is_stopped():
            return None
        jobs = self.list_jobs()
        if not jobs:
            return None
        return self.process_job(jobs[0])

    def sweep(self):
        if self.is_stopped():
            return []
        merged = []
        for repo in ALLOWED_REPOS:
            try:
                pull_requests = self._gh_json(
                    [
                        "pr",
                        "list",
                        "--repo",
                        f"{OWNER}/{repo}",
                        "--state",
                        "open",
                        "--limit",
                        "1000",
                        "--json",
                        "number,title",
                    ]
                )
            except GitHubError as error:
                self.log(f"sweep could not list {repo}: {self._safe_error(error)}")
                self._backoff(0)
                continue
            for pull_request in sorted(pull_requests, key=lambda item: int(item.get("number", 0))):
                number = pull_request.get("number")
                try:
                    ok, reason = self.check_merge_rules(repo, number)
                    if not ok:
                        continue
                    self.merge_pr(repo, number)
                    merged.append((repo, number))
                    self.log(f"sweep merged {repo}#{number}")
                except GitHubError as error:
                    self.log(f"sweep could not check {repo}#{number}: {self._safe_error(error)}")
                    self._backoff(0)
        return merged

    def run_forever(self):
        if not self.acquire_lock():
            self.log("another phone runner is already running; stopping")
            return 1
        last_sweep = None
        try:
            while True:
                try:
                    if self.is_stopped():
                        self.log("STOP is set; waiting")
                        self.sleep(self.poll_seconds)
                        continue
                    now = self.clock()
                    if last_sweep is None or now - last_sweep >= self.sweep_seconds:
                        self.sweep()
                        last_sweep = self.clock()
                    self.process_next_job()
                    self.sleep(self.poll_seconds)
                except GitHubError as error:
                    self.log(f"GitHub error: {self._safe_error(error)}; backing off")
                    self._backoff(0)
                    self.sleep(self.poll_seconds)
                except Exception as error:
                    self.log(f"error: {self._safe_error(error)}; backing off")
                    self._backoff(0)
                    self.sleep(self.poll_seconds)
        finally:
            self.release_lock()


def main():
    runner = PhoneRunner()
    return runner.run_forever()


if __name__ == "__main__":
    sys.exit(main())
