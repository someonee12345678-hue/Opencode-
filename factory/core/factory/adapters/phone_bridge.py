"""Paste-only Qwen issue handoff; no jobs are sent to the folder agent."""

import fcntl
import hashlib
import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from urllib.parse import urlsplit


class _GitHubClient:
    """Minimal client; exceptions must never be exposed to callers."""

    def __init__(self, token):
        self._token = token

    def _request(self, path, data=None):
        request = urllib.request.Request(
            "https://api.github.com" + path,
            data=None if data is None else json.dumps(data).encode(),
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": "Bearer " + self._token,
                "Content-Type": "application/json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            method="GET" if data is None else "POST",
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)

    def is_private(self, repo):
        info = self._request("/repos/" + repo)
        return (info.get("private") is True
                and info.get("visibility") == "private")

    def list_issues(self, repo):
        issues = []
        page = 1
        while True:
            batch = self._request(
                "/repos/%s/issues?state=all&per_page=100&page=%d"
                % (repo, page)
            )
            if not isinstance(batch, list):
                raise ValueError("invalid issue response")
            issues.extend(issue for issue in batch if "pull_request" not in issue)
            if len(batch) < 100:
                return issues
            page += 1

    def create_issue(self, repo, title, body):
        return self._request(
            "/repos/%s/issues" % repo, {"title": title, "body": body}
        )

    def get_issue(self, repo, number):
        return self._request("/repos/%s/issues/%d" % (repo, number))

    def get_comments(self, repo, number):
        comments = []
        for page in range(1, 101):
            batch = self._request(
                "/repos/%s/issues/%d/comments?per_page=100&page=%d"
                % (repo, number, page)
            )
            if not isinstance(batch, list):
                raise ValueError("invalid comments")
            comments.extend(batch)
            if len(batch) < 100:
                return comments
        raise ValueError("incomplete comments")


class PhoneBridgeLane:
    ROUTES = {"qwen": "qwen4", "qwen4": "qwen4", "qwen-4": "qwen4"}

    def __init__(
        self, inbox, outbox, running, min_delay=4.0, max_delay=11.0,
        deepseek_max_chars=4000, qwen_max_chars=36000, *,
        bridge_repo=None, token_env="FACTORY_GITHUB_TOKEN", client=None,
        owner=None,
    ):
        self._inbox = os.path.abspath(inbox)
        self._outbox = os.path.abspath(outbox)
        self._running = os.path.abspath(running)
        self._repo = bridge_repo
        self._token_env = token_env
        self._client = client
        self._owner = owner
        self._qwen_cap = qwen_max_chars
        self._records = os.path.join(self._running, ".phone-bridge-jobs")
        for directory in (self._inbox, self._outbox, self._running, self._records):
            os.makedirs(directory, exist_ok=True)

    def resolve(self, target):
        route = self.ROUTES.get(target.strip().lower() if isinstance(target, str) else "")
        if route is None:
            raise ValueError("unknown target or disabled route - job refused")
        return route

    @staticmethod
    def _safe_job_id(job_id):
        return isinstance(job_id, str) and bool(re.fullmatch(r"[A-Za-z0-9._-]+", job_id)) and job_id not in (".", "..")

    @staticmethod
    def _line(value):
        return isinstance(value, str) and bool(value.strip()) and not any(
            c in value for c in "\r\n"
        )

    def _envelope(self, job, job_id):
        text = job.get("text", "")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("prompt required")
        if len(text) > self._qwen_cap:
            raise ValueError("over qwen4 char cap")
        kind = job.get("kind", "text")
        if kind not in ("code", "text"):
            raise ValueError("unknown job kind")
        title = "[Builder-Code]" if kind == "code" else "[Builder-Text]"
        lines = ["UNIVERSAL-BUILDER-JOB/1", "TASK: " + job_id, "PROVIDER: qwen4"]
        if kind == "code":
            target, files = job.get("code_target"), job.get("files")
            if not self._line(target) or not isinstance(files, list) or not files:
                raise ValueError("code target and files required")
            if any(not self._line(path) or "," in path for path in files):
                raise ValueError("invalid files")
            lines.extend(["TARGET: " + target, "FILES: " + ", ".join(files)])
        return title, "\n".join(lines) + "\n\nPROMPT:\n" + text

    def _record_path(self, job_id):
        key = hashlib.sha256(job_id.encode()).hexdigest()
        return os.path.join(self._records, key + ".json")

    @staticmethod
    def _read(path):
        try:
            with open(path, encoding="utf-8") as handle:
                return json.load(handle)
        except FileNotFoundError:
            return None

    @staticmethod
    def _write(path, value):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(value, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
        directory = os.open(os.path.dirname(path), os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)

    def _github(self):
        if self._client is not None:
            return self._client
        token = os.environ.get(self._token_env, "")
        if not token:
            raise ValueError("missing credentials")
        return _GitHubClient(token)

    @staticmethod
    def _issue_number(issue):
        number = issue.get("number") if isinstance(issue, dict) else None
        return number if type(number) is int and number > 0 else None

    def submit(self, job):
        job_id = job.get("id", "")
        ticket = {"id": job_id, "queued": False}
        if not self._safe_job_id(job_id):
            return dict(ticket, reason="unsafe job id")
        try:
            self.resolve(job.get("target"))
            title, body = self._envelope(job, job_id)
        except (ValueError, TypeError) as exc:
            return dict(ticket, reason=str(exc))
        if not isinstance(self._repo, str) or not re.fullmatch(
            r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", self._repo
        ):
            return dict(ticket, reason="private bridge repository not configured")

        digest = hashlib.sha256((self._repo + "\0" + title + "\0" + body).encode()).hexdigest()
        path = self._record_path(job_id)
        lock_path = os.path.join(self._running, "qwen4.lock")
        guard_path = os.path.join(self._running, ".qwen4.guard")
        try:
            with open(guard_path, "a", encoding="utf-8") as guard:
                fcntl.flock(guard, fcntl.LOCK_EX)
                record = self._read(path)
                if record is not None and record.get("digest") != digest:
                    return dict(ticket, reason="job id already used for a different job")
                if record and record.get("issue_number"):
                    return dict(ticket, queued=True, bot="qwen4",
                                issue_number=record["issue_number"], paste_only=True)
                lock = self._read(lock_path)
                key = os.path.basename(path)
                if lock is not None and lock.get("record") != key:
                    return dict(ticket, reason="qwen4 is busy - one job per bot")
                client = self._github()
                if client.is_private(self._repo) is not True:
                    return dict(ticket, reason="bridge repository is not verified private")
                matches = [
                    issue for issue in client.list_issues(self._repo)
                    if isinstance(issue, dict)
                    and isinstance(issue.get("body"), str)
                    and issue["body"].split("\n", 2)[:2]
                    == ["UNIVERSAL-BUILDER-JOB/1", "TASK: " + job_id]
                ]
                if matches:
                    if (len(matches) != 1 or matches[0].get("title") != title
                            or matches[0].get("body") != body
                            or not self._issue_number(matches[0])):
                        return dict(ticket, reason="issue reconciliation conflict")
                    issue_number = self._issue_number(matches[0])
                else:
                    if record and record.get("attempted"):
                        return dict(ticket, reason="creation uncertain - reconciliation required")
                    self._write(lock_path, {"record": key})
                    self._write(path, {"digest": digest, "attempted": True})
                    issue_number = self._issue_number(
                        client.create_issue(self._repo, title, body)
                    )
                    if not issue_number:
                        return dict(ticket, reason="creation uncertain - reconciliation required")
                self._write(lock_path, {"record": key})
                self._write(path, {"digest": digest, "attempted": True,
                                   "issue_number": issue_number})
                return dict(ticket, queued=True, bot="qwen4",
                            issue_number=issue_number, paste_only=True)
        except Exception:
            # Network failures can occur after GitHub accepted a create.
            return dict(ticket, reason="bridge unavailable or reconciliation required")

    def poll_result(self, job, issue_number, now=None):
        """Read only owner-authored, closed-issue results; never infer a PR."""
        if (type(issue_number) is not int or issue_number < 1
                or not isinstance(self._owner, str) or not self._owner):
            return {"status": "waiting"}
        try:
            client = self._github()
            issue = client.get_issue(self._repo, issue_number)
            comments = client.get_comments(self._repo, issue_number)
            if (not isinstance(issue, dict) or issue.get("number") != issue_number
                    or not isinstance(comments, list)):
                return {"status": "waiting"}
            kind = job.get("kind", "text")
            prefix = "deepseek-phone-bridge-code-result" if kind == "code" else "deepseek-phone-bridge-result"
            marker = re.compile(
                r"<!-- " + re.escape(prefix) + r":" + str(issue_number)
                + r":[0-9a-fA-F]{16} -->\s*\Z"
            )
            matches = []
            if issue.get("state") == "closed":
                for comment in comments:
                    if not isinstance(comment, dict):
                        continue
                    author = comment.get("user") or {}
                    body = comment.get("body")
                    if (not isinstance(author, dict)
                            or str(author.get("login", "")).lower() != self._owner.lower()
                            or not isinstance(body, str) or not marker.search(body)):
                        continue
                    content = marker.sub("", body).rstrip()
                    if kind == "code":
                        urls = re.findall(r"^PR for review:\s*(\S+)\s*$", content, re.MULTILINE)
                        if len(urls) != 1:
                            continue
                        url = urlsplit(urls[0])
                        target = job.get("code_target", "")
                        match = re.fullmatch(
                            "/" + re.escape(target) + r"/pull/([1-9][0-9]*)", url.path,
                            flags=re.IGNORECASE,
                        )
                        if (url.scheme != "https" or url.netloc.lower() != "github.com"
                                or url.query or url.fragment or not match):
                            continue
                        matches.append({"status": "code", "number": int(match.group(1)),
                                        "url": urls[0], "issue_number": issue_number})
                    else:
                        heading = "Chatbot reply for request #%d:" % issue_number
                        if content.startswith(heading):
                            matches.append({"status": "text",
                                            "reply": content[len(heading):].strip()})
            if len(matches) == 1:
                return matches[0]
            updated = issue.get("updated_at") or issue.get("created_at")
            if isinstance(updated, str):
                at = datetime.fromisoformat(updated.replace("Z", "+00:00"))
                if at.tzinfo and ((now or datetime.now(timezone.utc)) - at).total_seconds() >= 86400:
                    return {"status": "stalled"}
        except Exception:
            return {"status": "waiting"}
        return {"status": "waiting"}

    def complete(self, job_id, *, confirmed=False):
        """Release only after the caller independently confirms completion."""
        if confirmed is not True or not self._safe_job_id(job_id):
            return False
        path = self._record_path(job_id)
        try:
            with open(os.path.join(self._running, ".qwen4.guard"), "a") as guard:
                fcntl.flock(guard, fcntl.LOCK_EX)
                record = self._read(path)
                lock_path = os.path.join(self._running, "qwen4.lock")
                lock = self._read(lock_path)
                if not record or not record.get("issue_number"):
                    return False
                if record.get("completed"):
                    if lock and lock.get("record") == os.path.basename(path):
                        os.remove(lock_path)
                    return True
                if not lock or lock.get("record") != os.path.basename(path):
                    return False
                record["completed"] = True
                self._write(path, record)
                os.remove(lock_path)
                return True
        except (OSError, ValueError, AttributeError):
            return False

    def collect(self, job_id):
        """Read an existing folder-agent reply without releasing Qwen."""
        if not self._safe_job_id(job_id):
            return None
        reply_path = os.path.join(self._outbox, job_id + ".reply")
        try:
            with open(reply_path, "r", errors="replace") as handle:
                reply = handle.read()
            os.remove(reply_path)
        except FileNotFoundError:
            return None
        return reply
