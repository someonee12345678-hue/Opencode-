"""Private issue transport for phone-node jobs. No listener is started.

The client interface is is_private(repo), authenticated_user(), list_issues(repo),
get_issue(repo, number), get_comments(repo, number), create_issue(repo, title,
body), create_comment(repo, number, body), and close_issue(repo, number).
Heartbeat transport also uses get_comment(repo, id) and
update_comment(repo, id, body). List methods must be exhaustive.
All writers sharing a repository must share the same local state directory.
"""

import fcntl
import hashlib
import json
import os
import re
import sqlite3
import stat
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID

from panel.envelope import PHONE_HEARTBEAT_FIELDS, validate, validate_phone_heartbeat_fields


JOB = "UNIVERSAL-BUILDER-JOB/1"
HEARTBEAT = "<!-- phone-node-heartbeat/1 -->"
_MARKER = re.compile(r"<!-- deepseek-phone-bridge-result:(\d+):[0-9a-f]{16} -->\s*\Z")
_REPO = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*/[A-Za-z0-9_-][A-Za-z0-9_.-]*\Z")
_OWNER = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})\Z")
_REPO_ROOT = Path(__file__).resolve().parents[2]


class BridgeError(RuntimeError):
    """Transport failure, conflict, or an outcome that needs reconciliation."""


class BridgeConflict(BridgeError):
    """Verified bridge data conflicts with the expected owner, issue, or result."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False)


def _key(value):
    return str(UUID(value))


def _number(value):
    return type(value) is int and value > 0


def _author(item, owner):
    user = item.get("user") if isinstance(item, dict) else None
    login = user.get("login") if isinstance(user, dict) else None
    return isinstance(login, str) and login.casefold() == owner.casefold()


def _job(job):
    validate(job)
    if job["kind"] not in {"code", "scrape"} or job["target"] not in {"phone", "any"}:
        raise ValueError("unsupported phone job")
    if job["privacy"] != "public" or job["payload_ref"] is not None:
        raise ValueError("unsupported phone job")
    _json(job)
    return job


def encode_job(job):
    _job(job)
    return (JOB + "\nTASK: " + _key(job["idempotency_key"])
            + "\nPROVIDER: phone-node\n\nPROMPT:\n" + _json(job))


def decode_job(body):
    if not isinstance(body, str):
        raise ValueError("invalid job")
    lines = body.split("\n", 5)
    if (len(lines) != 6 or lines[0] != JOB or not lines[1].startswith("TASK: ")
            or lines[2:5] != ["PROVIDER: phone-node", "", "PROMPT:"]):
        raise ValueError("invalid job")
    job = json.loads(lines[5])
    _job(job)
    if lines[1][6:] != _key(job["idempotency_key"]):
        raise ValueError("invalid job key")
    return job


def _heartbeat(snapshot):
    required = {"node_id", "model_id", "tier", "queue_depth", "current_job",
                "power", "disk", "ram", "last_error", "allowance_state",
                "sequence", "progress_version", "signature"}
    if (not isinstance(snapshot, dict) or not required <= set(snapshot)
            or set(snapshot) - required - PHONE_HEARTBEAT_FIELDS):
        raise ValueError("invalid heartbeat")
    validate_phone_heartbeat_fields(snapshot)
    if not isinstance(snapshot["signature"], str) or not 1 <= len(snapshot["signature"]) <= 4096:
        raise ValueError("invalid heartbeat")
    for field in ("queue_depth", "sequence", "progress_version"):
        if type(snapshot[field]) is not int or snapshot[field] < 0:
            raise ValueError("invalid heartbeat")
    for field in ("node_id", "model_id", "tier", "current_job", "power", "disk",
                  "ram", "last_error", "allowance_state"):
        value = snapshot[field]
        if value is None and field != "node_id":
            continue
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", value):
            raise ValueError("invalid heartbeat")
    return snapshot


def _heartbeat_comment(comment, repo, number, owner):
    if not isinstance(comment, dict) or not _author(comment, owner):
        raise BridgeError("heartbeat author not verified")
    if (not _number(comment.get("id")) or not isinstance(comment.get("issue_url"), str)
            or comment["issue_url"].casefold()
            != ("https://api.github.com/repos/%s/issues/%d" % (repo, number)).casefold()):
        raise BridgeError("heartbeat issue not verified")
    body = comment.get("body")
    if not isinstance(body, str) or not body.endswith("\n" + HEARTBEAT):
        raise BridgeError("invalid heartbeat marker")
    snapshot = json.loads(body[:-len("\n" + HEARTBEAT)])
    _heartbeat(snapshot)
    return body


class GitHubClient:
    """Small GitHub REST client; credentials are never included in errors."""

    def __init__(self, token):
        if not isinstance(token, str) or not token:
            raise ValueError("credentials required")
        self._token = token

    def _request(self, path, data=None, *, method=None):
        try:
            request = urllib.request.Request(
                "https://api.github.com" + path,
                data=None if data is None else _json(data).encode("utf-8"),
                headers={"Accept": "application/vnd.github+json",
                         "Authorization": "Bearer " + self._token,
                         "Content-Type": "application/json",
                         "X-GitHub-Api-Version": "2022-11-28"},
                method=method or ("GET" if data is None else "POST"))
            with urllib.request.build_opener(_NoRedirect()).open(request, timeout=30) as response:
                return json.load(response)
        except Exception:
            raise BridgeError("GitHub request failed") from None

    def _pages(self, path):
        items = []
        for page in range(1, 1001):
            batch = self._request(path + ("&" if "?" in path else "?")
                                  + "per_page=100&page=" + str(page))
            if not isinstance(batch, list):
                raise BridgeError("invalid GitHub response")
            items.extend(batch)
            if len(batch) < 100:
                return items
        raise BridgeError("incomplete GitHub response")

    def is_private(self, repo):
        info = self._request("/repos/" + repo)
        return (isinstance(info, dict) and info.get("private") is True
                and info.get("visibility") == "private")

    def authenticated_user(self):
        user = self._request("/user")
        return user.get("login") if isinstance(user, dict) else None

    def list_issues(self, repo):
        return self._pages("/repos/" + repo + "/issues?state=all")

    def get_issue(self, repo, number):
        return self._request("/repos/%s/issues/%d" % (repo, number))

    def get_comments(self, repo, number):
        return self._pages("/repos/%s/issues/%d/comments" % (repo, number))

    def create_issue(self, repo, title, body):
        return self._request("/repos/" + repo + "/issues", {"title": title, "body": body})

    def create_comment(self, repo, number, body):
        return self._request("/repos/%s/issues/%d/comments" % (repo, number), {"body": body})

    def get_comment(self, repo, comment_id):
        return self._request("/repos/%s/issues/comments/%d" % (repo, comment_id))

    def update_comment(self, repo, comment_id, body):
        return self._request("/repos/%s/issues/comments/%d" % (repo, comment_id),
                             {"body": body}, method="PATCH")

    def close_issue(self, repo, number):
        return self._request("/repos/%s/issues/%d" % (repo, number), {"state": "closed"},
                             method="PATCH")


class State:
    """Durable pre-write intent and a cross-process lock on one local filesystem."""

    def __init__(self, directory):
        self.directory = Path(directory).expanduser().absolute()
        self._validate(create=True)

    def _validate(self, *, create=False):
        resolved = self.directory.resolve()
        if resolved != self.directory or resolved.is_relative_to(_REPO_ROOT):
            raise ValueError("state directory must be private and outside the repository")
        if create:
            self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = self.directory.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_mode & 0o077):
            raise ValueError("state directory must be private and owned by the current user")

    def _file(self, name):
        fd = os.open(self.directory / name, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_mode & 0o077 or info.st_nlink != 1):
            os.close(fd)
            raise ValueError("state file must be private and owned by the current user")
        return fd

    @contextmanager
    def locked(self):
        self._validate()
        fd = self._file("bridge.lock")
        with os.fdopen(fd, "r+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            os.close(self._file("bridge.sqlite3"))
            db = sqlite3.connect(self.directory / "bridge.sqlite3")
            try:
                db.execute("PRAGMA synchronous=FULL")
                db.execute("CREATE TABLE IF NOT EXISTS intents "
                           "(key TEXT PRIMARY KEY, digest TEXT NOT NULL, number INTEGER)")
                db.commit()
                yield db
            finally:
                db.close()
                fcntl.flock(lock, fcntl.LOCK_UN)


class Bridge:
    def __init__(self, repo, owner, client, *, state_dir=None, heartbeat_issue=None):
        if (not isinstance(repo, str) or not _REPO.fullmatch(repo)
                or not isinstance(owner, str) or not _OWNER.fullmatch(owner)):
            raise ValueError("invalid bridge configuration")
        if heartbeat_issue is not None and not _number(heartbeat_issue):
            raise ValueError("invalid heartbeat issue")
        self.repo, self.owner, self.client = repo, owner, client
        self.state = State(state_dir) if state_dir is not None else None
        self.heartbeat_issue = heartbeat_issue

    @classmethod
    def from_config(cls, config):
        """Use repo, owner, token_env, state_dir and heartbeat_issue from config."""
        try:
            if not isinstance(config, dict):
                raise ValueError
            token_env = config["token_env"]
            if not isinstance(token_env, str) or not token_env:
                raise ValueError
            token = os.environ.get(token_env)
            if not token or not config["state_dir"]:
                raise ValueError
            return cls(config["repo"], config["owner"], GitHubClient(token),
                       state_dir=config["state_dir"],
                       heartbeat_issue=config.get("heartbeat_issue"))
        except Exception:
            raise BridgeError("invalid bridge configuration or missing credentials") from None

    def _verify(self):
        if self.client.is_private(self.repo) is not True:
            raise BridgeConflict("private repository not verified")
        user = self.client.authenticated_user()
        if not isinstance(user, str) or user.casefold() != self.owner.casefold():
            raise BridgeConflict("owner identity not verified")

    def _issue(self, number):
        if not _number(number):
            raise BridgeConflict("invalid issue")
        issue = self.client.get_issue(self.repo, number)
        if (not isinstance(issue, dict) or issue.get("number") != number
                or "pull_request" in issue or not _author(issue, self.owner)):
            raise BridgeConflict("issue not verified")
        return issue

    def _job_issue(self, number):
        issue = self._issue(number)
        try:
            decode_job(issue.get("body"))
        except (ValueError, TypeError):
            raise BridgeConflict("invalid job issue") from None
        return issue

    def _comments(self, number):
        comments = self.client.get_comments(self.repo, number)
        if not isinstance(comments, list) or any(not isinstance(c, dict) for c in comments):
            raise BridgeConflict("invalid comments")
        return comments

    def pending(self):
        try:
            self._verify()
            issues = self.client.list_issues(self.repo)
            if not isinstance(issues, list) or any(not isinstance(i, dict) for i in issues):
                raise BridgeError("invalid issues")
            pending = []
            seen = set()
            for issue in issues:
                if (issue.get("state") != "open" or "pull_request" in issue
                        or not _author(issue, self.owner)):
                    continue
                try:
                    job = decode_job(issue.get("body"))
                except (ValueError, TypeError):
                    continue
                number = issue.get("number")
                key = _key(job["idempotency_key"])
                if not _number(number) or key in seen:
                    raise BridgeError("job conflict")
                seen.add(key)
                finished = self._result(number)
                if finished is None:
                    pending.append((number, job))
                else:
                    self._close_confirmed(number)
            return pending
        except Exception:
            raise BridgeError("bridge pending unavailable or conflicting") from None

    def _result(self, number):
        matches = []
        for comment in self._comments(number):
            if not _author(comment, self.owner):
                continue
            body = comment.get("body")
            if not isinstance(body, str):
                raise BridgeConflict("invalid owner comment")
            if "deepseek-phone-bridge-result:" not in body:
                continue
            match = _MARKER.search(body)
            if not match or int(match.group(1)) != number:
                raise BridgeConflict("invalid result marker")
            try:
                content = body[:match.start()].strip()
                heading = "Chatbot reply for request #%d:" % number
                if not content.startswith(heading):
                    raise ValueError("missing result heading")
                value = json.loads(content[len(heading):].strip())
            except (ValueError, TypeError):
                raise BridgeConflict("invalid result") from None
            try:
                if (not isinstance(value, dict)
                        or value.get("status") not in {"done", "failed", "uncertain"}
                        or not isinstance(value.get("output", {}), dict)):
                    raise ValueError
                _json(value)
            except (TypeError, ValueError):
                raise BridgeConflict("invalid result") from None
            matches.append(value)
        if len(matches) > 1:
            raise BridgeConflict("conflicting results")
        return matches[0] if matches else None

    def result(self, issue_number):
        try:
            self._verify()
            self._job_issue(issue_number)
            result = self._result(issue_number)
            if result is not None:
                self._close_confirmed(issue_number)
            return result
        except BridgeConflict:
            raise BridgeConflict("result conflicting") from None
        except Exception:
            raise BridgeError("result unavailable or conflicting") from None

    def _close_confirmed(self, issue_number):
        issue = self._job_issue(issue_number)
        if issue.get("state") == "closed":
            return
        if issue.get("state") != "open":
            raise BridgeError("issue state uncertain")
        try:
            self.client.close_issue(self.repo, issue_number)
        except Exception:
            pass
        if self._job_issue(issue_number).get("state") != "closed":
            raise BridgeError("issue closure uncertain")

    def publish_result(self, issue_number, result):
        try:
            encoded = _json(result)
            if (not isinstance(result, dict) or result.get("status") not in {"done", "failed", "uncertain"}
                    or not isinstance(result.get("output", {}), dict) or self.state is None):
                raise BridgeError("invalid result or missing durable state")
            digest = hashlib.sha256(encoded.encode()).hexdigest()
            key = "result:" + self.repo.casefold() + ":" + str(issue_number)
            with self.state.locked() as db:
                self._verify()
                self._job_issue(issue_number)
                previous = self._result(issue_number)
                if previous is not None:
                    if _json(previous) != encoded:
                        raise BridgeError("conflicting result")
                    self._close_confirmed(issue_number)
                    return previous
                record = db.execute("SELECT digest FROM intents WHERE key=?", (key,)).fetchone()
                if record:
                    raise BridgeError("publication uncertain")
                db.execute("INSERT INTO intents(key,digest) VALUES(?,?)", (key, digest))
                db.commit()
                marker = "<!-- deepseek-phone-bridge-result:%d:%s -->" % (issue_number, digest[:16])
                try:
                    self.client.create_comment(
                        self.repo, issue_number,
                        "Chatbot reply for request #%d:\n%s\n%s" % (issue_number, encoded, marker))
                except Exception:
                    pass
                previous = self._result(issue_number)
                if previous is None or _json(previous) != encoded:
                    raise BridgeError("publication uncertain")
                self._close_confirmed(issue_number)
                return previous
        except Exception:
            raise BridgeError("result publication unavailable or uncertain") from None

    def heartbeat(self, snapshot):
        try:
            if self.heartbeat_issue is None or self.state is None:
                raise BridgeError("invalid heartbeat")
            _heartbeat(snapshot)
            body = _json(snapshot) + "\n" + HEARTBEAT
            desired = hashlib.sha256(body.encode()).hexdigest()
            key = "heartbeat:" + self.repo.casefold() + ":" + str(self.heartbeat_issue)
            with self.state.locked() as db:
                self._verify()
                self._issue(self.heartbeat_issue)
                record = db.execute("SELECT digest,number FROM intents WHERE key=?", (key,)).fetchone()

                def find():
                    matches = []
                    for comment in self._comments(self.heartbeat_issue):
                        if not _author(comment, self.owner):
                            continue
                        text = comment.get("body")
                        if isinstance(text, str) and HEARTBEAT in text:
                            _heartbeat_comment(comment, self.repo, self.heartbeat_issue, self.owner)
                            matches.append(comment)
                    if len(matches) > 1:
                        raise BridgeError("conflicting heartbeats")
                    return matches[0] if matches else None

                if record is None:
                    found = find()
                    if found is None:
                        db.execute("INSERT INTO intents(key,digest) VALUES(?,?)",
                                   (key, "pending:" + desired))
                        db.commit()
                        try:
                            self.client.create_comment(self.repo, self.heartbeat_issue, body)
                        except Exception:
                            pass
                        record = ("pending:" + desired, None)
                    else:
                        db.execute("INSERT INTO intents(key,digest,number) VALUES(?,?,?)",
                                   (key, "ready", found["id"]))
                        db.commit()
                        record = ("ready", found["id"])
                if record[1] is None:
                    found = find()
                    if (found is None or not record[0].startswith("pending:")
                            or hashlib.sha256(found["body"].encode()).hexdigest() != record[0][8:]):
                        raise BridgeError("heartbeat creation uncertain")
                    db.execute("UPDATE intents SET digest='ready',number=? WHERE key=?",
                               (found["id"], key))
                    db.commit()
                    record = ("ready", found["id"])
                comment = self.client.get_comment(self.repo, record[1])
                if comment.get("id") != record[1]:
                    raise BridgeError("heartbeat comment not verified")
                previous = _heartbeat_comment(comment, self.repo, self.heartbeat_issue, self.owner)
                if record[0] != "ready":
                    if (not record[0].startswith("pending:")
                            or hashlib.sha256(previous.encode()).hexdigest() != record[0][8:]):
                        raise BridgeError("heartbeat update uncertain")
                    db.execute("UPDATE intents SET digest='ready' WHERE key=?", (key,))
                    db.commit()
                if previous == body:
                    return
                old_snapshot = json.loads(previous[:-len("\n" + HEARTBEAT)])
                if (old_snapshot["node_id"] != snapshot["node_id"]
                        or snapshot["sequence"] <= old_snapshot["sequence"]
                        or snapshot["progress_version"] < old_snapshot["progress_version"]):
                    raise BridgeError("stale heartbeat")
                db.execute("UPDATE intents SET digest=? WHERE key=?", ("pending:" + desired, key))
                db.commit()
                try:
                    self.client.update_comment(self.repo, record[1], body)
                except Exception:
                    pass
                updated = self.client.get_comment(self.repo, record[1])
                if updated.get("id") != record[1]:
                    raise BridgeError("heartbeat comment not verified")
                if _heartbeat_comment(updated, self.repo, self.heartbeat_issue, self.owner) != body:
                    raise BridgeError("heartbeat update uncertain")
                db.execute("UPDATE intents SET digest='ready' WHERE key=?", (key,))
                db.commit()
        except Exception:
            raise BridgeError("heartbeat unavailable or uncertain") from None
