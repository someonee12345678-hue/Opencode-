#!/usr/bin/env python3
"""Wake ChatGPT from the phone, with no timed polling.

Watches ``~/storage/shared/chatgpt_wake/`` with inotify (via the
``inotifywait`` command from Termux's ``inotify-tools`` package), so the
process sleeps in the kernel until a job file lands. For each ``*.json``
job file it:

1. validates the job against the ``.wake/job.json`` schema (required
   fields, size cap, ``reply_format``, no secret-looking keys),
2. refuses jobs marked legal unless their lane allows legal work, and
   refuses anything aimed at a DeepSeek-served lane (legal content never
   goes to DeepSeek, and this tool never sends anything to DeepSeek),
3. checks the shared pacing limits (25 wakes an hour, 600 a day,
   counted from the wake branch's own commits),
4. commits the job as ``.wake/job.json`` on branch ``chatgpt/wake``
   through the GitHub contents API, creating the branch and the
   standing draft pull request ``ChatGPT wake: do not merge`` first if
   they are missing (that new commit is what wakes ChatGPT),
5. moves the job file to ``done/`` on success, or to ``failed/`` with a
   ``.err`` note on failure.

The GitHub token comes from ``gh auth token`` at run time. It is never
stored in a file, never printed and never logged.

Usage:
    python3 chatgpt_wake.py              # watch forever (inotify)
    python3 chatgpt_wake.py --once       # send the newest job, then exit
    python3 chatgpt_wake.py --file JOB.json

See ``chatgpt_wake_install.sh`` for the Termux:Widget button
(``wake_now.sh``) and the Termux:Boot hook (``chatgpt_wake_boot.sh``).
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

OWNER = "someonee12345678-hue"
REPO = "Opencode-"
WAKE_BRANCH = "chatgpt/wake"
BASE_BRANCH = "main"
WAKE_PATH = ".wake/job.json"
PR_TITLE = "ChatGPT wake: do not merge"
PR_BODY = (
    "Standing wake pull request for ChatGPT. Each new commit replaces "
    ".wake/job.json with the next job. Do not merge."
)

DEFAULT_WAKE_DIR = Path.home() / "storage" / "shared" / "chatgpt_wake"

MAX_JOB_BYTES = 64 * 1024
REQUIRED_FIELDS = ("job_id", "brief", "reply_format")
# Keys that must never appear in a public wake payload.
FORBIDDEN_KEYS = ("token", "secret", "password", "api_key", "apikey", "auth")
# Lanes allowed to receive legal work. DeepSeek lanes are never allowed,
# for legal or anything else: this tool never sends work to DeepSeek.
LEGAL_ALLOWED_LANES = frozenset(
    {"chatgpt", "claude", "codex", "owner", "micah", "factory", "copilot"}
)
MAX_WAKES_PER_HOUR = 25
MAX_WAKES_PER_DAY = 600

API_BASE = "https://api.github.com"


class WakeError(Exception):
    """A job or wake step failed in a way the user should see in .err."""


# --------------------------------------------------------------------------
# Job validation
# --------------------------------------------------------------------------

def is_deepseek_lane(lane: str | None) -> bool:
    return bool(lane) and "deepseek" in lane.lower()


def job_is_legal(job: dict) -> bool:
    if job.get("legal") is True:
        return True
    if str(job.get("category", "")).lower() == "legal":
        return True
    if str(job.get("kind", "")).lower() == "legal":
        return True
    return False


def validate_job(raw: bytes) -> dict:
    """Parse and check one job file's bytes. Raises WakeError."""
    if len(raw) > MAX_JOB_BYTES:
        raise WakeError(
            f"job is {len(raw)} bytes, over the {MAX_JOB_BYTES} byte cap"
        )
    try:
        job = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise WakeError(f"job is not valid JSON: {exc}") from exc
    if not isinstance(job, dict):
        raise WakeError("job must be a JSON object")
    for key in job:
        lowered = key.lower()
        if any(word in lowered for word in FORBIDDEN_KEYS):
            raise WakeError(f"job contains a forbidden key: {key!r}")
    missing = [f for f in REQUIRED_FIELDS if not job.get(f)]
    if missing:
        raise WakeError(f"job is missing required fields: {', '.join(missing)}")

    lane = job.get("lane") or job.get("target_lane")
    if is_deepseek_lane(lane):
        raise WakeError(
            f"refused: lane {lane!r} is DeepSeek-served; "
            "this tool never sends anything to DeepSeek"
        )
    if job_is_legal(job):
        if not lane:
            raise WakeError(
                "refused: job is marked legal but names no lane; "
                "legal jobs are only sent when the lane allows legal work"
            )
        if lane.lower() not in LEGAL_ALLOWED_LANES:
            raise WakeError(
                f"refused: job is marked legal and lane {lane!r} "
                "does not allow legal work"
            )
    return job


# --------------------------------------------------------------------------
# Pacing (shared with the server workflow, counted from branch commits)
# --------------------------------------------------------------------------

def check_pacing(commit_times: list[datetime], now: datetime) -> None:
    """Raise WakeError if one more wake would break a pacing limit."""
    hour_ago = now - timedelta(hours=1)
    day_ago = now - timedelta(days=1)
    in_hour = sum(1 for t in commit_times if t > hour_ago)
    in_day = sum(1 for t in commit_times if t > day_ago)
    if in_hour >= MAX_WAKES_PER_HOUR:
        raise WakeError(
            f"pacing: {in_hour} wakes in the last hour "
            f"(limit {MAX_WAKES_PER_HOUR}); job not sent"
        )
    if in_day >= MAX_WAKES_PER_DAY:
        raise WakeError(
            f"pacing: {in_day} wakes in the last day "
            f"(limit {MAX_WAKES_PER_DAY}); job not sent"
        )


# --------------------------------------------------------------------------
# GitHub API (contents API; token from `gh auth token`, never stored)
# --------------------------------------------------------------------------

def gh_token() -> str:
    try:
        out = subprocess.run(
            ["gh", "auth", "token"],
            capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise WakeError(f"could not run `gh auth token`: {exc}") from exc
    token = out.stdout.strip()
    if out.returncode != 0 or not token:
        raise WakeError("`gh auth token` returned no token; run `gh auth login`")
    return token


class GitHubClient:
    """Minimal GitHub REST client over urllib. Token stays in memory."""

    def __init__(self, token: str, api_base: str = API_BASE):
        self._token = token
        self.api_base = api_base

    def request(self, method: str, path: str, payload: dict | None = None):
        data = None
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "chatgpt-wake-termux",
        }
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(
            self.api_base + path, data=data, headers=headers, method=method
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = resp.read().decode("utf-8")
                return resp.status, (json.loads(body) if body else {})
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            return exc.code, {"message": body}
        except urllib.error.URLError as exc:
            raise WakeError(f"GitHub API request failed: {exc}") from exc

    # -- wake-branch operations -------------------------------------------

    def branch_exists(self, branch: str) -> bool:
        status, _ = self.request(
            "GET", f"/repos/{OWNER}/{REPO}/git/ref/heads/{branch}"
        )
        return status == 200

    def ensure_branch(self, branch: str = WAKE_BRANCH) -> None:
        if self.branch_exists(branch):
            return
        status, base = self.request(
            "GET", f"/repos/{OWNER}/{REPO}/git/ref/heads/{BASE_BRANCH}"
        )
        if status != 200:
            raise WakeError(f"could not read base branch {BASE_BRANCH}: {base}")
        sha = base["object"]["sha"]
        status, created = self.request(
            "POST",
            f"/repos/{OWNER}/{REPO}/git/refs",
            {"ref": f"refs/heads/{branch}", "sha": sha},
        )
        if status not in (200, 201):
            raise WakeError(f"could not create branch {branch}: {created}")

    def wake_commit_times(self, branch: str = WAKE_BRANCH) -> list[datetime]:
        """Commit times of .wake/job.json on the branch, newest first page."""
        status, commits = self.request(
            "GET",
            f"/repos/{OWNER}/{REPO}/commits?sha={branch}"
            f"&path={WAKE_PATH}&per_page=100",
        )
        if status == 404:
            return []
        if status != 200:
            raise WakeError(f"could not list wake commits: {commits}")
        times = []
        for commit in commits:
            stamp = commit["commit"]["committer"]["date"]
            times.append(datetime.fromisoformat(stamp.replace("Z", "+00:00")))
        return times

    def commit_job(self, job_bytes: bytes, job_id: str,
                   branch: str = WAKE_BRANCH) -> str:
        """Create or update .wake/job.json on the branch. Returns commit SHA."""
        status, existing = self.request(
            "GET",
            f"/repos/{OWNER}/{REPO}/contents/{WAKE_PATH}?ref={branch}",
        )
        payload = {
            "message": f"wake: job {job_id}",
            "content": base64.b64encode(job_bytes).decode("ascii"),
            "branch": branch,
        }
        if status == 200:
            payload["sha"] = existing["sha"]
        elif status != 404:
            raise WakeError(f"could not read {WAKE_PATH}: {existing}")
        status, result = self.request(
            "PUT", f"/repos/{OWNER}/{REPO}/contents/{WAKE_PATH}", payload
        )
        if status not in (200, 201):
            raise WakeError(f"could not commit {WAKE_PATH}: {result}")
        return result["commit"]["sha"]

    def ensure_wake_pr(self, branch: str = WAKE_BRANCH) -> int:
        """Return the standing PR's number, opening it (draft) if missing."""
        status, pulls = self.request(
            "GET",
            f"/repos/{OWNER}/{REPO}/pulls?state=open"
            f"&head={OWNER}:{branch}&base={BASE_BRANCH}",
        )
        if status != 200:
            raise WakeError(f"could not list pull requests: {pulls}")
        for pull in pulls:
            if pull.get("title") == PR_TITLE:
                return pull["number"]
        status, created = self.request(
            "POST",
            f"/repos/{OWNER}/{REPO}/pulls",
            {
                "title": PR_TITLE,
                "head": branch,
                "base": BASE_BRANCH,
                "body": PR_BODY,
                "draft": True,
            },
        )
        if status not in (200, 201):
            raise WakeError(f"could not open the wake pull request: {created}")
        return created["number"]


# --------------------------------------------------------------------------
# File handling
# --------------------------------------------------------------------------

def move_to(path: Path, folder: Path, err_text: str | None = None) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / path.name
    if dest.exists():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        dest = folder / f"{path.stem}-{stamp}{path.suffix}"
    shutil.move(str(path), str(dest))
    if err_text is not None:
        dest.with_suffix(dest.suffix + ".err").write_text(
            err_text + "\n", encoding="utf-8"
        )
    return dest


def process_job_file(path: Path, wake_dir: Path, client: GitHubClient,
                     now: datetime | None = None) -> str:
    """Validate, send and file away one job. Returns the commit SHA."""
    now = now or datetime.now(timezone.utc)
    try:
        raw = path.read_bytes()
        job = validate_job(raw)
        client.ensure_branch()
        check_pacing(client.wake_commit_times(), now)
        sha = client.commit_job(raw, str(job["job_id"]))
        client.ensure_wake_pr()
    except WakeError as exc:
        move_to(path, wake_dir / "failed", err_text=str(exc))
        raise
    except OSError as exc:
        move_to(path, wake_dir / "failed", err_text=str(exc))
        raise WakeError(str(exc)) from exc
    move_to(path, wake_dir / "done")
    return sha


def job_files(wake_dir: Path) -> list[Path]:
    if not wake_dir.is_dir():
        return []
    return sorted(
        (p for p in wake_dir.glob("*.json") if p.is_file()),
        key=lambda p: p.stat().st_mtime,
    )


def send_newest(wake_dir: Path, client: GitHubClient) -> str | None:
    """Widget entry point: send the newest waiting job; if none is
    waiting, re-wake the most recent done job. Returns the commit SHA,
    or None when there is nothing to send at all."""
    waiting = job_files(wake_dir)
    if waiting:
        return process_job_file(waiting[-1], wake_dir, client)
    done = job_files(wake_dir / "done")
    if not done:
        return None
    raw = done[-1].read_bytes()
    job = validate_job(raw)
    client.ensure_branch()
    check_pacing(client.wake_commit_times(), datetime.now(timezone.utc))
    sha = client.commit_job(raw, str(job["job_id"]))
    client.ensure_wake_pr()
    return sha


# --------------------------------------------------------------------------
# Watcher (inotify: sleep until a file lands; no timer, no polling)
# --------------------------------------------------------------------------

def process_backlog(wake_dir: Path, client: GitHubClient) -> None:
    for path in job_files(wake_dir):
        try:
            sha = process_job_file(path, wake_dir, client)
            print(f"chatgpt_wake: sent {path.name} as commit {sha}", flush=True)
        except WakeError as exc:
            print(f"chatgpt_wake: {path.name} failed: {exc}", flush=True)


def watch(wake_dir: Path, client: GitHubClient) -> int:
    wake_dir.mkdir(parents=True, exist_ok=True)
    (wake_dir / "done").mkdir(exist_ok=True)
    (wake_dir / "failed").mkdir(exist_ok=True)
    process_backlog(wake_dir, client)
    inotifywait = shutil.which("inotifywait")
    if not inotifywait:
        raise WakeError(
            "inotifywait not found; install it with: pkg install inotify-tools"
        )
    # -m: keep running; the process blocks in inotifywait until the
    # kernel reports a finished write or a move-in. No timer is used.
    proc = subprocess.Popen(
        [inotifywait, "-m", "-q", "-e", "close_write,moved_to",
         "--format", "%f", str(wake_dir)],
        stdout=subprocess.PIPE, text=True,
    )
    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            name = line.strip()
            if not name.endswith(".json"):
                continue
            path = wake_dir / name
            if not path.is_file():
                continue
            # Let a just-moved file settle before reading it.
            time.sleep(0.2)
            try:
                sha = process_job_file(path, wake_dir, client)
                print(f"chatgpt_wake: sent {name} as commit {sha}", flush=True)
            except WakeError as exc:
                print(f"chatgpt_wake: {name} failed: {exc}", flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        proc.terminate()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dir", type=Path,
        default=Path(os.environ.get("CHATGPT_WAKE_DIR", DEFAULT_WAKE_DIR)),
        help="folder to watch (default ~/storage/shared/chatgpt_wake)",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--once", action="store_true",
                       help="send the newest job and exit (the widget path)")
    group.add_argument("--file", type=Path,
                       help="send this one job file and exit")
    args = parser.parse_args(argv)

    client = GitHubClient(gh_token())
    try:
        if args.file:
            sha = process_job_file(args.file, args.dir, client)
            print(f"chatgpt_wake: sent {args.file.name} as commit {sha}")
            return 0
        if args.once:
            sha = send_newest(args.dir, client)
            if sha is None:
                print("chatgpt_wake: no job files to send")
                return 0
            print(f"chatgpt_wake: sent as commit {sha}")
            return 0
        return watch(args.dir, client)
    except WakeError as exc:
        print(f"chatgpt_wake: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
