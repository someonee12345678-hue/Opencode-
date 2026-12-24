"""Safe, rate-limited GitHub and optional webhook notifications for stalls."""

import json
import logging
import os
import re
import time
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


_ID = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")
_IPV4 = re.compile(r"(?<![0-9])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?![0-9])")
_TYPES = frozenset({"lane", "node", "phone_reconciliation"})
_REPOSITORY = re.compile(r"^([A-Za-z0-9-]+)/([A-Za-z0-9_.-]+)$")
_ISSUE = re.compile(r"^[1-9][0-9]{0,8}$")
_LOG = logging.getLogger(__name__)


def _safe_identifier(value):
    if (not isinstance(value, str) or not _ID.fullmatch(value)
            or _IPV4.search(value)):
        return None
    return value


def _safe_item(item):
    if not isinstance(item, dict) or item.get("type") not in _TYPES:
        return None
    item_id = _safe_identifier(item.get("id"))
    job_id = _safe_identifier(item.get("job_id")) if "job_id" in item else None
    if item_id is None or ("job_id" in item and job_id is None):
        return None
    result = {"type": item["type"], "id": item_id}
    if "job_id" in item:
        result["job_id"] = job_id
    return result


def _stall_key(item):
    return item["type"], item["id"], item.get("job_id")


def _validate_webhook_url(url):
    if not isinstance(url, str) or not url:
        return None
    try:
        parsed = urlsplit(url)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username
                or parsed.password or parsed.fragment):
            raise ValueError
        parsed.port
    except ValueError:
        raise ValueError("invalid stall webhook URL") from None
    return url


def _post(request):
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    with build_opener(NoRedirect()).open(request, timeout=10):
        pass


class StallNotifier:
    """Post fixed, owner-mentioning notices without sending stall identifiers."""

    def __init__(self, webhook_url=None, *, github_token=None, repository=None,
                 issue_number=None, github_transport=None, webhook_transport=None,
                 interval=60, clock=time.monotonic):
        if type(interval) not in (int, float) or interval < 0:
            raise ValueError("notification interval must be nonnegative")
        self.webhook_url = _validate_webhook_url(webhook_url)
        self.github_token = github_token
        self.repository = repository
        self.issue_number = str(issue_number) if issue_number is not None else None
        self.github_transport = github_transport or _post
        self.webhook_transport = webhook_transport or _post
        self.interval = interval
        self.clock = clock
        self._active = set()
        self._pending_github = []
        self._pending_webhook = []
        self._last_attempt = None
        match = _REPOSITORY.fullmatch(repository or "")
        issue_match = _ISSUE.fullmatch(self.issue_number or "")
        self.owner = match.group(1) if match else None
        self.repository_valid = match is not None
        self.issue_number_valid = int(self.issue_number) if issue_match else None

    @classmethod
    def from_environment(cls):
        token = (os.environ.get("PANEL_GITHUB_TOKEN")
                 or os.environ.get("GH_TOKEN")
                 or os.environ.get("GITHUB_TOKEN"))
        return cls(
            os.environ.get("PANEL_STALL_WEBHOOK_URL"),
            github_token=token,
            repository=os.environ.get(
                "PANEL_GITHUB_REPOSITORY", "someonee12345678-hue/Opencode-"
            ),
            issue_number=os.environ.get("PANEL_ALERTS_ISSUE"),
        )

    @property
    def github_enabled(self):
        return (isinstance(self.github_token, str) and bool(self.github_token)
                and self.repository_valid and self.issue_number_valid is not None
                and self.owner is not None)

    def _queue(self, event):
        if self.github_enabled:
            self._pending_github.append(event)
        if self.webhook_url:
            self._pending_webhook.append(event)

    def __call__(self, items):
        for item in items:
            safe = _safe_item(item)
            if safe is None:
                continue
            key = _stall_key(safe)
            if key in self._active:
                continue
            self._active.add(key)
            self._queue("stalled")
        self.flush()

    def cleared(self, item):
        safe = _safe_item(item)
        if safe is None:
            return
        key = _stall_key(safe)
        if key not in self._active:
            return
        self._active.remove(key)
        self._queue("cleared")
        self.flush()

    def _body(self, events):
        statuses = set(events)
        if statuses == {"stalled", "cleared"}:
            text = "Panel alert: stall status changed. Check the local panel for current status."
        elif "stalled" in statuses:
            text = "Panel alert: one or more stalls are active. Check the local panel for details."
        else:
            text = "Panel alert: reported stalls have cleared. Check the local panel for details."
        return f"@{self.owner} {text}" if self.owner else text

    def _github_request(self, body):
        url = (
            "https://api.github.com/repos/"
            f"{self.repository}/issues/{self.issue_number_valid}/comments"
        )
        payload = json.dumps({"body": body}, separators=(",", ":"), allow_nan=False).encode("utf-8")
        return Request(
            url, data=payload,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": "Bearer " + self.github_token,
                "Content-Type": "application/json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            method="POST",
        )

    @staticmethod
    def _webhook_request(body, url):
        payload = json.dumps({"text": body}, separators=(",", ":"), allow_nan=False).encode("utf-8")
        return Request(
            url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
        )

    def flush(self):
        if not self._pending_github and not self._pending_webhook:
            return
        now = self.clock()
        if self._last_attempt is not None and now - self._last_attempt < self.interval:
            return
        self._last_attempt = now

        if self._pending_github and self.github_enabled:
            try:
                self.github_transport(self._github_request(self._body(self._pending_github)))
            except Exception:
                _LOG.warning("panel GitHub alert delivery failed")
            else:
                self._pending_github.clear()

        if self._pending_webhook and self.webhook_url:
            try:
                self.webhook_transport(
                    self._webhook_request(self._body(self._pending_webhook), self.webhook_url)
                )
            except Exception:
                _LOG.warning("panel webhook alert delivery failed")
            else:
                self._pending_webhook.clear()
