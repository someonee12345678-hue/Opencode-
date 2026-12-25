"""Stall alerts (design step 6): a stalled job is a stopped heartbeat.

The check takes an injected clock and an injectable channel, so tests send
nothing real. The alert itself is one line of reason plus the job's page
link, and it reaches Micah at once through whatever channel is wired in.
"""
from __future__ import annotations

import time

from .core import Queue

DEFAULT_LIMIT = 180.0


def job_link(job_id: str, base_url: str = "") -> str:
    base = (base_url or "").rstrip("/")
    return (base + "/" + job_id) if base else "job:" + job_id


def check_stalls(queue: Queue, send, now: float | None = None,
                 limit: float = DEFAULT_LIMIT, base_url: str = "") -> list[dict]:
    """Alert once per stalled running job. `send(alert)` is the channel."""
    now = time.time() if now is None else now
    sent = []
    for path in sorted(queue.jobs.glob("*.json")):
        job = queue.get(path.stem)
        if job.state != "running" or not job.heartbeat_at:
            continue
        if now - job.heartbeat_at <= limit:
            continue
        alert = {"job": job.id,
                 "reason": "stalled: no heartbeat for %ds (last by %s)"
                           % (int(now - job.heartbeat_at), job.heartbeat_by or "unknown"),
                 "link": job_link(job.id, base_url)}
        alert["line"] = "%s — %s" % (alert["reason"], alert["link"])
        send(alert)
        queue.block(job.id, alert["reason"], "check the sandbox or the phone")
        sent.append(alert)
    return sent
