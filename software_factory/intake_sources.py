"""Software Factory v2, step 2 remaining intake (built 25 Dec 2026).

Three more sources, all handing the same job shape to the same one queue
as chat and folder intake — there is no side door:

- webhook listener on port 8085 (stdlib http.server);
- GitHub issues labelled ``hermes-job`` (pure parser; the live fetch is an
  injectable function, so tests need zero credentials and zero network);
- scheduled jobs (definitions plus a due-check taking an injected clock;
  no timer-polling loop lives in this module — a caller decides when to
  call ``Scheduler.check``).

Pure Python 3.11 standard library.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

from .core import CLAUDE_LANE, Job, JobQueue, LaneError

WEBHOOK_PORT = 8085
GITHUB_LABEL = "hermes-job"

# The only fields a webhook post may carry. Anything else is rejected and
# the job is NOT queued.
_WEBHOOK_FIELDS = {"goal", "lane", "approved_by", "legal", "sandbox",
                   "steps", "source"}


def _job_from_dict(data: dict, source: str, id_prefix: str,
                   counter: list) -> Job:
    goal = str(data.get("goal") or "").strip()
    if not goal:
        raise ValueError("job needs a non-empty 'goal'")
    counter[0] += 1
    return Job(
        id=f"{id_prefix}-{counter[0]:04d}",
        goal=goal,
        lane=str(data.get("lane", CLAUDE_LANE)),
        approved_by=data.get("approved_by"),
        sandbox=data.get("sandbox"),
        steps=list(data.get("steps") or []),
        legal=bool(data.get("legal", False)),
        source=source,
    )


# --------------------------------------------------------------------------
# Webhook (port 8085)
# --------------------------------------------------------------------------

def parse_webhook_body(body: bytes) -> dict:
    """Validate a posted job body. Raises ValueError on anything malformed."""
    try:
        data = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError(f"malformed JSON body: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("webhook body must be a JSON object")
    unknown = sorted(set(data) - _WEBHOOK_FIELDS)
    if unknown:
        raise ValueError(f"unknown field(s): {', '.join(unknown)}")
    if not str(data.get("goal") or "").strip():
        raise ValueError("job needs a non-empty 'goal'")
    return data


def handle_webhook_body(queue: JobQueue, body: bytes,
                        counter: list | None = None) -> tuple[int, dict]:
    """Pure request logic, separated from serve() so tests bind no port.

    Returns (http_status, response_dict). Rejected jobs are never queued.
    """
    if counter is None:
        counter = [len(queue.jobs)]
    try:
        data = parse_webhook_body(body)
        job = _job_from_dict(data, source="webhook",
                             id_prefix="webhook", counter=counter)
        queue.enqueue(job)
    except (ValueError, LaneError) as exc:
        return 400, {"error": str(exc)}
    return 202, {"id": job.id, "state": job.state, "source": job.source}


def make_handler(queue: JobQueue):
    """Build a request handler class bound to `queue` (not yet serving)."""
    counter = [0]

    class WebhookHandler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802 - http.server naming
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b""
            status, resp = handle_webhook_body(queue, body, counter)
            self._send(status, resp)

        def do_GET(self):  # noqa: N802
            if self.path in ("/", "/health"):
                self._send(200, {"ok": True, "queued": len(queue.jobs)})
            else:
                self._send(404, {"error": "not found"})

        def _send(self, status, resp):
            payload = json.dumps(resp).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):  # keep the listener quiet
            pass

    return WebhookHandler


def serve(queue: JobQueue, port: int = WEBHOOK_PORT) -> None:
    """Run the webhook listener. Only called by a real deployment, not tests."""
    HTTPServer(("0.0.0.0", port), make_handler(queue)).serve_forever()


# --------------------------------------------------------------------------
# GitHub issue intake (label: hermes-job)
# --------------------------------------------------------------------------

def parse_github_issue(issue: dict) -> dict | None:
    """Turn one GitHub-API-shaped issue dict into a job dict, or None.

    Only issues labelled ``hermes-job`` become jobs; anything else is None.
    """
    labels = {lbl.get("name") for lbl in issue.get("labels", [])
              if isinstance(lbl, dict)}
    if GITHUB_LABEL not in labels:
        return None
    title = str(issue.get("title") or "").strip()
    if not title:
        return None
    body = str(issue.get("body") or "").strip()
    goal = title if not body else f"{title}\n\n{body}"
    return {"goal": goal, "lane": CLAUDE_LANE,
            "meta": {"issue_number": issue.get("number"),
                     "issue_url": issue.get("html_url")}}


class GitHubIssueIntake:
    """Polls an injected fetch function; deduped by issue number forever."""

    def __init__(self, queue: JobQueue, fetch=None) -> None:
        self.queue = queue
        self._fetch = fetch
        self._seen_numbers: set = set()
        self._counter = [0]

    def poll(self, issues=None) -> list[Job]:
        """Enqueue new hermes-job issues. `issues` may be passed directly,
        or the injected fetch callable is used. No fetch and no issues is a
        programming error (RuntimeError), never a silent network attempt."""
        if issues is None:
            if self._fetch is None:
                raise RuntimeError(
                    "GitHubIssueIntake needs an injected fetch function")
            issues = self._fetch()
        jobs: list[Job] = []
        for issue in issues:
            number = issue.get("number")
            if number in self._seen_numbers:
                continue
            parsed = parse_github_issue(issue)
            if parsed is None:
                continue
            self._seen_numbers.add(number)
            job = _job_from_dict(parsed, source="github-issue",
                                 id_prefix="github", counter=self._counter)
            job.meta.update(parsed["meta"])
            jobs.append(self.queue.enqueue(job))
        return jobs


# --------------------------------------------------------------------------
# Scheduled jobs
# --------------------------------------------------------------------------

@dataclass
class Schedule:
    """One schedule definition: a time rule plus a job template.

    Exactly one rule: `every_seconds` (interval from the anchor) or
    `daily_at` ("HH:MM", UTC unless the injected clock carries a timezone).
    """

    name: str
    job_template: dict
    every_seconds: int | None = None
    daily_at: str | None = None
    anchor: datetime = field(
        default_factory=lambda: datetime(2026, 1, 1, tzinfo=timezone.utc))

    def __post_init__(self):
        if (self.every_seconds is None) == (self.daily_at is None):
            raise ValueError(
                f"schedule {self.name}: set exactly one of every_seconds / "
                "daily_at")

    def due_slot(self, now: datetime) -> str | None:
        """The slot key `now` falls in, if the schedule is due at `now`.

        Interval schedules are due in every slot (the Scheduler enqueues
        once per slot). Daily schedules are due only in the minute of
        their daily time.
        """
        if self.every_seconds is not None:
            elapsed = (now - self.anchor).total_seconds()
            if elapsed < 0:
                return None
            slot = int(elapsed // self.every_seconds)
            return f"{self.name}:interval:{slot}"
        hour, minute = (int(p) for p in self.daily_at.split(":"))
        if now.time().replace(second=0, microsecond=0) == time(hour, minute):
            return f"{self.name}:daily:{now.date().isoformat()}"
        return None


class Scheduler:
    """Due-check with an injected clock. No loop, no sleeping, no polling:
    the caller (cron, the panel, a test) calls check(now) when it wants."""

    def __init__(self, queue: JobQueue, schedules: list[Schedule]) -> None:
        self.queue = queue
        self.schedules = list(schedules)
        self._fired_slots: set[str] = set()
        self._counter = [0]

    def check(self, now: datetime) -> list[Job]:
        jobs: list[Job] = []
        for schedule in self.schedules:
            slot = schedule.due_slot(now)
            if slot is None or slot in self._fired_slots:
                continue
            self._fired_slots.add(slot)
            job = _job_from_dict(schedule.job_template, source="scheduled",
                                 id_prefix="sched", counter=self._counter)
            job.meta["schedule"] = schedule.name
            job.meta["slot"] = slot
            jobs.append(self.queue.enqueue(job))
        return jobs
