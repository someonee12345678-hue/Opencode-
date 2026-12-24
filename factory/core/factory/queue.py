"""FIFO queue with optional durable, fenced leases and an atomic result ledger.

``JobQueue()`` retains the original process-local API. Pass ``path=...`` for
durable file storage (the default), or additionally ``backend="sqlite"``.
Workers should use claim/renew/complete, not the destructive legacy pop.
Lease tokens are capabilities: do not disclose them or use them as worker IDs.
"""

import contextlib
import copy
import hashlib
import json
import math
import re
import threading
import time
import uuid
from datetime import datetime, timezone

from factory.adapters.storage import StateStore


class _MemoryStore:
    def __init__(self):
        self.state = {"version": 1, "jobs": [], "events": []}
        self.lock = threading.RLock()

    @contextlib.contextmanager
    def transaction(self):
        with self.lock:
            state = copy.deepcopy(self.state)
            yield state
            json.dumps(state, allow_nan=False)
            self.state = state


class JobQueue:
    """FIFO tickets plus durable, at-least-once leased work.

    ``JobQueue(eta_seconds_per_job=45.0, path=None, backend="file",
    lane_caps=None)`` is
    process-local when path is omitted. With a path, backend is ``"file"``
    (default) or ``"sqlite"``; SQLite requires a path. All processes sharing
    a queue must use the same path and backend.

    Lanes default to local, github and phone, each limited to one live lease.
    ``lane_caps`` maps lane names to positive integer overrides or additions;
    the resulting configuration is persisted. An explicitly supplied
    configuration must match after the first claim.
    ``enqueue`` derives its lane as the server does unless ``lane`` is given.
    Active leases consume slots until expiration, requeue, or completion.

    ``enqueue(job, lane=None)`` accepts a JSON-serializable dict with a nonempty string
    ``id``. It returns a ticket with id, position, eta_seconds, and queued_at.
    Re-enqueueing identical content is idempotent, including after completion;
    different content with the same id raises ValueError. ``ticket(id)``
    returns the same shape for queued jobs, otherwise id, position=0 and
    eta_seconds=0. ``depth()`` and ``contains(id)`` count queued jobs only.

    ``claim(lease_seconds=60.0, eligible=None, lane=None, lane_caps=None)``
    returns None or a dict with
    job, lease_token and lease_until (Unix timestamp). eligible, if supplied,
    is called with the job and must return a truthy value to accept it. When
    lane caps are configured, the result also includes lane, and lane may be
    specified to restrict the claim to that lane. No lane means any lane with
    capacity. Lane capacity is checked atomically across queue processes.
    The first claim may set lane_caps if not supplied at construction;
    later calls must match the persisted configuration.
    ``renew(id, token, lease_seconds=60.0)`` and
    ``requeue(id, token, job=None)`` return
    whether the current live lease was changed. ``requeue_expired()`` returns
    the number requeued. Expiration also happens lazily on queue operations.
    Requeue can atomically replace the job for a retry, but its id, original
    queue timestamp, and routing lane must not change.
    Durations must be positive finite numbers; lease tokens are confidential.

    ``complete(id, token, result)`` atomically records the JSON-serializable
    result and a completion event, returning True for a live lease or an
    identical retry using the same token; otherwise it returns False.
    ``get(id)`` returns None or a dict with job, state, lease_until and result.
    States are queued, leased or completed. ``events(id)`` returns queue
    events as dicts with job, state and at (Unix timestamp).

    Completion's event belongs to this queue, not a separate ``Ledger``.
    External side effects are not exactly-once: workers must make them
    idempotent independently. ``pop(eligible=None)`` is a destructive legacy
    operation and bypasses lane caps, lease recovery and completion idempotency.
    """

    def __init__(self, eta_seconds_per_job: float = 45.0, path=None, backend="file",
                 lane_caps=None):
        self._eta = eta_seconds_per_job
        if backend not in ("file", "sqlite"):
            raise ValueError("backend must be 'file' or 'sqlite'")
        if path is None and backend != "file":
            raise ValueError("SQLite requires a path")
        self._store = _MemoryStore() if path is None else StateStore(path, backend)
        desired = self._normalize_caps(lane_caps)
        with self._store.transaction() as state:
            existing = state.get("lane_caps")
            if existing is None:
                for row in state["jobs"]:
                    row["lane"] = self._job_lane(row["job"])
                    row.setdefault("original_job", copy.deepcopy(row["job"]))
                state["lane_caps"] = desired
                state["lane_caps_bound"] = lane_caps is not None or any(
                    row["state"] != "queued" for row in state["jobs"])
                active = {}
                for row in state["jobs"]:
                    if row["state"] == "leased":
                        active[row["lane"]] = active.get(row["lane"], 0) + 1
                if any(active.get(lane, 0) > cap for lane, cap in desired.items()):
                    raise ValueError("existing leases exceed configured lane caps")
            elif lane_caps is not None and existing != desired:
                if state.get("lane_caps_bound", True):
                    raise ValueError("lane caps cannot change on an existing queue")
                if any(row["lane"] not in desired for row in state["jobs"]):
                    raise ValueError("new lane caps omit an existing job lane")
                state["lane_caps"] = desired
                state["lane_caps_bound"] = True
            elif lane_caps is not None:
                state["lane_caps_bound"] = True

    @staticmethod
    def _normalize_caps(lane_caps):
        if lane_caps is not None and (
                not isinstance(lane_caps, dict) or
                any(not isinstance(lane, str) or not lane or
                    type(cap) is not int or cap <= 0
                    for lane, cap in lane_caps.items())):
            raise ValueError("lane caps must map nonempty strings to positive integers")
        return {"local": 1, "github": 1, "phone": 1, **(lane_caps or {})}

    @staticmethod
    def _job_lane(job):
        if job.get("origin") == "github" or job.get("target") == "github":
            return "github"
        target = str(job.get("target", "generic")).lower()
        return "phone" if target != "generic" else "local"

    @staticmethod
    def _event(state, row, action, now):
        state["events"].append({"job": row["job"]["id"], "state": action, "at": now})

    @classmethod
    def _expire(cls, state, now):
        count = 0
        for row in state["jobs"]:
            if row["state"] == "leased" and row["lease_until"] <= now:
                row["state"] = "queued"
                row["lease_token"] = None
                row["lease_until"] = None
                cls._event(state, row, "expired", now)
                count += 1
        return count

    @staticmethod
    def _ticket(state, job_id, eta):
        for position, row in enumerate(
            (row for row in state["jobs"] if row["state"] == "queued"), start=1
        ):
            if row["job"]["id"] == job_id:
                return {"id": job_id, "position": position,
                        "eta_seconds": round(position * eta, 1),
                        "queued_at": row["queued_at"]}
        return {"id": job_id, "position": 0, "eta_seconds": 0}

    def enqueue(self, job: dict, lane=None) -> dict:
        if not isinstance(job, dict) or not isinstance(job.get("id"), str) or not job["id"]:
            raise ValueError("job must have a nonempty string id")
        # Round-trip now so the in-memory and persistent stores have identical semantics.
        job = json.loads(json.dumps(job, allow_nan=False))
        with self._store.transaction() as state:
            caps = state["lane_caps"]
            lane = self._job_lane(job) if lane is None else lane
            if not isinstance(lane, str) or lane not in caps:
                raise ValueError("a configured lane is required")
            now = time.time()
            self._expire(state, now)
            for row in state["jobs"]:
                if row["job"]["id"] == job["id"]:
                    old_job = dict(row.get("original_job", row["job"]))
                    if "_queued" not in job:
                        old_job.pop("_queued", None)
                    if json.dumps(old_job, sort_keys=True) != json.dumps(job, sort_keys=True):
                        raise ValueError("job id already exists with different content")
                    if row.get("lane") != lane:
                        raise ValueError("job id already exists in a different lane")
                    return self._ticket(state, job["id"], self._eta)
            job.setdefault("_queued", now)
            row = {"job": job, "queued_at": job["_queued"], "state": "queued",
                   "lease_token": None, "lease_until": None,
                   "completion_token": None, "result": None,
                   "original_job": copy.deepcopy(job)}
            row["lane"] = lane
            state["jobs"].append(row)
            self._event(state, row, "queued", now)
            return self._ticket(state, job["id"], self._eta)

    def ticket(self, job_id: str) -> dict:
        with self._store.transaction() as state:
            self._expire(state, time.time())
            return self._ticket(state, job_id, self._eta)

    def pop(self, eligible=None) -> dict:
        with self._store.transaction() as state:
            now = time.time()
            self._expire(state, now)
            for index, row in enumerate(state["jobs"]):
                if row["state"] == "queued" and (eligible is None or eligible(copy.deepcopy(row["job"]))):
                    state["jobs"].pop(index)
                    self._event(state, row, "popped", now)
                    return copy.deepcopy(row["job"])
            return None

    def depth(self) -> int:
        with self._store.transaction() as state:
            self._expire(state, time.time())
            return sum(row["state"] == "queued" for row in state["jobs"])

    def snapshot(self, limit=1000):
        """Return queue metadata only; job payloads and results are never included."""
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("snapshot limit must be between 1 and 1000")
        with self._store.transaction() as state:
            self._expire(state, time.time())
            def order(row):
                queued = row.get("queued_at")
                valid = type(queued) in (int, float) and math.isfinite(queued)
                return (not valid, queued if valid else 0, str(row["job"].get("id", "")))

            rows = sorted(state["jobs"], key=order)
            result = []
            for row in rows[-limit:]:
                job_id, lane = row["job"].get("id"), row.get("lane")
                if (not isinstance(job_id, str) or not job_id
                        or not isinstance(lane, str)
                        or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", lane)):
                    continue
                privacy = row["job"].get("privacy", "unknown")
                if not isinstance(privacy, str) or privacy not in {
                        "kid", "micah", "public", "unknown"}:
                    privacy = "unknown"
                queued_at = None
                queued = row.get("queued_at")
                if type(queued) in (int, float) and math.isfinite(queued):
                    try:
                        queued_at = datetime.fromtimestamp(
                            queued, timezone.utc,
                        ).isoformat()
                    except (OverflowError, OSError, ValueError):
                        pass
                result.append({
                    "job_id": "factory-" + hashlib.sha256(
                        job_id.encode("utf-8", errors="replace")
                    ).hexdigest()[:24],
                    "lane": lane,
                    "status": {
                        "queued": "queued",
                        "leased": "running",
                        "completed": "done",
                    }.get(row["state"], "waiting"),
                    "privacy": privacy,
                    "queued_at": queued_at,
                })
            return result

    def contains(self, job_id):
        with self._store.transaction() as state:
            self._expire(state, time.time())
            return any(row["job"]["id"] == job_id and row["state"] == "queued"
                       for row in state["jobs"])

    @staticmethod
    def _duration(seconds):
        if not isinstance(seconds, (int, float)) or not math.isfinite(seconds) or seconds <= 0:
            raise ValueError("lease duration must be finite and positive")
        return seconds

    def claim(self, lease_seconds=60.0, eligible=None, lane=None, lane_caps=None):
        self._duration(lease_seconds)
        with self._store.transaction() as state:
            caps = state["lane_caps"]
            if lane_caps is not None:
                requested = self._normalize_caps(lane_caps)
                if requested != caps:
                    if state.get("lane_caps_bound", True):
                        raise ValueError("lane caps do not match queue configuration")
                    if any(row["lane"] not in requested for row in state["jobs"]):
                        raise ValueError("new lane caps omit an existing job lane")
                    caps = requested
                    state["lane_caps"] = caps
            state["lane_caps_bound"] = True
            if lane is not None and (not isinstance(lane, str) or lane not in caps):
                raise ValueError("unknown or unconfigured lane")
            now = time.time()
            self._expire(state, now)
            active = {}
            for row in state["jobs"]:
                if row["state"] == "leased":
                    name = row["lane"]
                    active[name] = active.get(name, 0) + 1
            for row in state["jobs"]:
                if row["state"] != "queued":
                    continue
                if ((lane is not None and row["lane"] != lane) or
                        active.get(row["lane"], 0) >= caps[row["lane"]]):
                    continue
                if eligible is None or eligible(copy.deepcopy(row["job"])):
                    row["state"] = "leased"
                    row["lease_token"] = uuid.uuid4().hex
                    row["lease_until"] = time.time() + lease_seconds
                    self._event(state, row, "claimed", now)
                    claim = {"job": copy.deepcopy(row["job"]), "lease_token": row["lease_token"],
                             "lease_until": row["lease_until"]}
                    claim["lane"] = row["lane"]
                    return claim
            return None

    def renew(self, job_id, lease_token, lease_seconds=60.0):
        self._duration(lease_seconds)
        with self._store.transaction() as state:
            now = time.time()
            self._expire(state, now)
            for row in state["jobs"]:
                if (row["job"]["id"] == job_id and row["state"] == "leased"
                        and row["lease_token"] == lease_token):
                    row["lease_until"] = now + lease_seconds
                    self._event(state, row, "renewed", now)
                    return True
            return False

    def requeue_expired(self):
        with self._store.transaction() as state:
            return self._expire(state, time.time())

    def requeue(self, job_id, lease_token, job=None):
        """Release a live lease; stale holders cannot release a newer claim."""
        if job is not None:
            if not isinstance(job, dict) or job.get("id") != job_id:
                raise ValueError("updated job must keep the original id")
            job = json.loads(json.dumps(job, allow_nan=False))
        with self._store.transaction() as state:
            now = time.time()
            self._expire(state, now)
            for row in state["jobs"]:
                if (row["job"]["id"] == job_id and row["state"] == "leased"
                        and row["lease_token"] == lease_token):
                    if job is not None:
                        if self._job_lane(job) != self._job_lane(row["job"]):
                            raise ValueError("updated job must keep its routing lane")
                        if "_queued" in job and job["_queued"] != row["queued_at"]:
                            raise ValueError("updated job must keep its queue timestamp")
                        job["_queued"] = row["queued_at"]
                        row.setdefault("original_job", copy.deepcopy(row["job"]))
                        row["job"] = job
                    row["state"] = "queued"
                    row["lease_token"] = None
                    row["lease_until"] = None
                    self._event(state, row, "requeued", now)
                    return True
            return False

    def complete(self, job_id, lease_token, result):
        result = json.loads(json.dumps(result, allow_nan=False))
        with self._store.transaction() as state:
            now = time.time()
            self._expire(state, now)
            for row in state["jobs"]:
                if (row["job"]["id"] == job_id and row["state"] == "completed"
                        and row["completion_token"] == lease_token
                        and json.dumps(row["result"], sort_keys=True) ==
                        json.dumps(result, sort_keys=True)):
                    return True
                if (row["job"]["id"] == job_id and row["state"] == "leased"
                        and row["lease_token"] == lease_token):
                    row["state"] = "completed"
                    row["completion_token"] = lease_token
                    row["lease_token"] = None
                    row["lease_until"] = None
                    row["result"] = result
                    self._event(state, row, "completed", now)
                    return True
            return False

    def get(self, job_id):
        """Return persisted state and result, without exposing lease tokens."""
        with self._store.transaction() as state:
            self._expire(state, time.time())
            for row in state["jobs"]:
                if row["job"]["id"] == job_id:
                    result = {key: row[key] for key in
                              ("job", "state", "lease_until", "result")}
                    if "lane" in row:
                        result["lane"] = row["lane"]
                    return copy.deepcopy(result)
            return None

    def all(self):
        """Return persisted queue records for one-time canonical-store migration."""
        with self._store.transaction() as state:
            self._expire(state, time.time())
            return copy.deepcopy([
                {key: row[key] for key in ("job", "state", "result", "lane")}
                for row in state["jobs"]
            ])

    def events(self, job_id):
        with self._store.transaction() as state:
            return copy.deepcopy([event for event in state["events"] if event["job"] == job_id])
