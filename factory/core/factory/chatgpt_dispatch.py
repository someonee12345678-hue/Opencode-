"""Issue-only ChatGPT workflow dispatch; results are identifiers, never content.

The publisher must independently enforce the same commit-based pacing immediately
before publishing. This factory check is not a distributed reservation.
"""

import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .chatgpt_wake import result_comment_id, select_issue, within_wake_limits


class APIError(Exception):
    pass


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class GitHubAPI:
    def __init__(self, repo, token_env):
        if not isinstance(repo, str) or not re.fullmatch(
                r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
            raise ValueError("invalid repository")
        self.repo = repo
        self.token_env = token_env
        self.opener = build_opener(_NoRedirect())

    def request(self, method, path, body=None, *, missing_ok=False):
        token = os.environ.get(self.token_env, "")
        if not token:
            raise APIError("GitHub token unavailable")
        data = None if body is None else json.dumps(body).encode()
        request = Request("https://api.github.com/repos/" + self.repo + path,
                          data=data, method=method, headers={
                              "Authorization": "Bearer " + token,
                              "Accept": "application/vnd.github+json",
                              "Content-Type": "application/json",
                              "X-GitHub-Api-Version": "2022-11-28",
                          })
        try:
            with self.opener.open(request, timeout=15) as response:
                data = response.read(4 * 1024 * 1024 + 1)
                if len(data) > 4 * 1024 * 1024:
                    raise APIError("GitHub response too large")
                return json.loads(data) if data else None
        except HTTPError as exc:
            if missing_ok and exc.code == 404:
                return None
            raise APIError("GitHub request failed") from None
        except (URLError, OSError, ValueError, TimeoutError):
            raise APIError("GitHub request failed") from None

    def pages(self, path, params=None, *, missing_ok=False):
        items = []
        for page in range(1, 101):
            query = urlencode({**(params or {}), "per_page": 100, "page": page})
            value = self.request("GET", path + "?" + query, missing_ok=missing_ok)
            if value is None and missing_ok and page == 1:
                return None
            if not isinstance(value, list):
                raise APIError("invalid GitHub response")
            items.extend(value)
            if len(value) < 100:
                return items
        raise APIError("GitHub pagination limit")


class ChatGPTDispatch:
    def __init__(self, config, queue, api=None):
        self.config = config
        self.queue = queue
        self.api = api or GitHubAPI(config["repo"], config["token_env"])

    def _intent(self, claim):
        """Atomically fence the dispatch together with the live queue lease."""
        queue = self.queue._queue
        with queue._store.transaction() as state:
            now = time.time()
            queue._expire(state, now)
            row = next((r for r in state["jobs"]
                        if r["job"]["id"] == claim["job"]["id"]), None)
            if (row is None or row["state"] != "leased"
                    or row["lease_token"] != claim["lease_token"]):
                return False
            key = self.api.repo.lower() + ":" + claim["job"]["id"]
            intents = state.setdefault("chatgpt_dispatch_intents", {})
            if key in intents:
                return False
            intents[key] = {"issue_number": claim["job"]["issue_number"], "at": now}
            return True

    def _existing_intent(self, job):
        queue = self.queue._queue
        with queue._store.transaction() as state:
            key = self.api.repo.lower() + ":" + job["id"]
            return state.get("chatgpt_dispatch_intents", {}).get(key)

    def _eligible(self, number):
        repository = self.api.request("GET", "")
        if (not isinstance(repository, dict) or repository.get("private") is not False
                or repository.get("visibility") != "public"
                or not isinstance(repository.get("owner"), dict)
                or str(repository["owner"].get("login", "")).casefold()
                != self.config["owner"].casefold()):
            raise APIError("repository not eligible")
        issue = self.api.request("GET", f"/issues/{number}")
        if (not isinstance(issue, dict) or not isinstance(issue.get("user"), dict)
                or str(issue["user"].get("login", "")).casefold()
                != self.config["owner"].casefold()):
            return False
        events = self.api.pages(f"/issues/{number}/events")
        return select_issue([issue], self.config["owner"], number=number,
                            label_events={number: events}) is not None

    def _paced(self):
        now = datetime.now(timezone.utc)
        commits = self.api.pages("/commits", {
            "sha": self.config["wake_branch"],
            "since": (now - timedelta(days=1)).isoformat(),
        }, missing_ok=True)
        if commits is None:
            if not isinstance(self.api.request("GET", ""), dict):
                raise APIError("repository unavailable")
            branch = quote(self.config["wake_branch"], safe="")
            if self.api.request("GET", "/branches/" + branch, missing_ok=True) is not None:
                raise APIError("commit history unavailable")
            return True
        try:
            times = [item["commit"]["committer"]["date"] for item in commits]
            return within_wake_limits(times, now)
        except (KeyError, TypeError, ValueError):
            raise APIError("invalid commit history") from None

    def process(self, claim):
        job = claim["job"]
        number = job["issue_number"]
        if time.time() >= job["_chatgpt_deadline"]:
            return {"status": "deadline"}
        try:
            intent = self._existing_intent(job)
            if intent is not None:
                if intent["issue_number"] != number:
                    return {"status": "ineligible"}
                comments = self.api.pages(f"/issues/{number}/comments")
                recent = []
                for comment in comments:
                    try:
                        created = datetime.fromisoformat(
                            comment["created_at"].replace("Z", "+00:00"))
                        if created.tzinfo is not None and created.timestamp() >= intent["at"]:
                            recent.append(comment)
                    except (KeyError, TypeError, ValueError, OverflowError):
                        continue
                marker = result_comment_id(recent, number, self.config["owner"])
                if marker is not None:
                    return {"status": "result_recorded", "comment_id": marker}
                return {"status": "waiting"}
            if not self._eligible(number):
                return {"status": "ineligible"}
            if not self._paced():
                return {"status": "paced"}
            if not self._intent(claim):
                return {"status": "waiting"}
            self.api.request("POST", "/actions/workflows/wake-chatgpt.yml/dispatches",
                             {"ref": self.config["ref"],
                              "inputs": {"issue": str(number)}})
            return {"status": "waiting"}
        except APIError:
            return {"status": "api_unavailable"}
