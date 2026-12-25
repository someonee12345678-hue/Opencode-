"""Software Factory v2 core: one job record, one queue, an honest ledger.

Pure Python 3 standard library. No credentials, no network, no threads.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path

STATES = (
    "queued", "confirmed", "planned", "test_first", "running",
    "reviewed", "draft_pr", "done", "blocked", "failed",
)

# Standard error codes, shared by every bot.
ERROR_CODES = (
    "setup_failed", "tests_failed", "rate_limited", "bad_key",
    "timed_out", "no_result",
)


class FactoryError(Exception):
    """Refused before anything is written."""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


class Job:
    """One job. `proofs` hold the exit code and output of checks that really ran."""

    def __init__(self, goal: str, job_id: str | None = None, source: str = "chat"):
        goal = (goal or "").strip()
        if not goal:
            raise FactoryError("a job needs a goal")
        self.id = job_id or "j-" + uuid.uuid4().hex[:12]
        self.goal = goal
        self.source = source
        self.state = "queued"
        self.approved_by = ""
        self.steps: list[dict] = []
        self.proofs: list[dict] = []
        self.blockers: list[dict] = []
        self.tokens = 0
        self.retries: dict[str, int] = {}
        self.heartbeat_at = 0.0
        self.heartbeat_by = ""
        self.handoffs: list[dict] = []
        self.files = ""  # shared folder for logs and files
        self.legal = False  # legal text: never to DeepSeek or a free provider
        self.failing_test = ""  # the failing test this job was defined by (step 5)

    def to_json(self) -> str:
        return json.dumps(self.__dict__, sort_keys=True, indent=2)

    @classmethod
    def from_json(cls, text: str) -> "Job":
        data = json.loads(text)
        job = cls(data["goal"], data["id"], data.get("source", "chat"))
        if data.get("state") not in STATES:
            raise FactoryError("unknown state: %r" % (data.get("state"),))
        job.__dict__.update(data)
        return job


class Queue:
    """The one queue on the phone. One file per job, appended events in the ledger.

    One job record (acceptance fix): when a panel JobStore is wired in
    (``store=``), this queue writes through to it — the SQLite store is the
    only record of job state. Adding mirrors the job into the store,
    claiming takes the store's cross-scheduler claim lock first (so no
    other scheduler can start the same job), and reaching ``draft_pr``
    completes the job in the store with its recorded test proofs, where
    "done" is only recorded when a real test ran and passed. Without a
    store, the local files serve offline tests only.
    """

    STORE_OWNER = "factory-v2"

    def __init__(self, root: Path, store=None):
        self.root = Path(root)
        self.jobs = self.root / "jobs"
        self.ledger_path = self.root / "ledger.jsonl"
        self.busy: dict[str, str] = {}
        self.jobs.mkdir(parents=True, exist_ok=True)
        self._store = store
        self._store_tokens: dict[str, str] = {}
        for path in sorted(self.jobs.glob("*.json")):
            self._ledger("loaded", path.stem)

    def _ledger(self, event: str, job_id: str, **info) -> None:
        line = json.dumps({"at": _now(), "event": event, "job": job_id, **info},
                          sort_keys=True)
        with self.ledger_path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    def _save(self, job: Job, event: str, **info) -> None:
        _atomic_write(self.jobs / (job.id + ".json"), job.to_json())
        self._ledger(event, job.id, **info)

    def add(self, job: Job) -> int:
        if (self.jobs / (job.id + ".json")).exists():
            raise FactoryError("job already queued: " + job.id)
        self._save(job, "queued", state=job.state)
        if self._store is not None:
            try:
                self._store.create(
                    {"id": job.id, "text": job.goal, "legal": job.legal,
                     "privacy": "public",
                     "steps": [{"name": "run", "lane": "router picks"}]},
                    legal=job.legal)
            except ValueError:
                pass  # already mirrored in the one record
        return self.position(job.id)

    def position(self, job_id: str) -> int:
        return sorted(p.stem for p in self.jobs.glob("*.json")).index(job_id)

    def get(self, job_id: str) -> Job:
        return Job.from_json((self.jobs / (job_id + ".json")).read_text(encoding="utf-8"))

    def waiting(self) -> list[str]:
        return [p.stem for p in sorted(self.jobs.glob("*.json"))
                if self.get(p.stem).state == "queued"]

    def approve(self, job_id: str, owner: str) -> Job:
        job = self.get(job_id)
        if job.state != "queued":
            raise FactoryError("only a queued job can be approved: " + job.state)
        if not owner.strip():
            raise FactoryError("a name is needed to approve the job")
        job.approved_by = owner
        job.state = "confirmed"
        self._save(job, "confirmed", by=owner)
        return job

    def move(self, job_id: str, state: str, **info) -> Job:
        job = self.get(job_id)
        if state not in STATES:
            raise FactoryError("unknown state: " + state)
        if job.state == "queued" and state != "queued":
            raise FactoryError("approve the job before it runs")
        if job.state in ("done", "blocked"):
            raise FactoryError("job is %s: fix the blocker first" % job.state)
        job.state = state
        job.steps.append({"state": state, "at": _now(), **info})
        self._save(job, "state", state=state, **info)
        if state == "draft_pr":
            self._store_complete(job)
        return job

    def _store_complete(self, job: Job) -> None:
        """Write the finished outcome into the one record, with test proofs."""
        if self._store is None:
            return
        token = self._store_tokens.pop(job.id, None)
        if token is None:
            return
        tests = [{"step": index + 1, "checks": {"ok": bool(proof["passed"])}}
                 for index, proof in enumerate(job.proofs)
                 if not proof["name"].startswith("review:")]
        self._store.factory_complete(job.id, token, {
            "status": "done",
            "proof": {"ok": bool(tests) and tests[-1]["checks"]["ok"], "steps": tests},
        })
        self._store.scheduler_release(job.id, self.STORE_OWNER)

    def _store_release(self, job_id: str) -> None:
        if self._store is None:
            return
        token = self._store_tokens.pop(job_id, None)
        if token is not None:
            self._store.release_external(job_id, token)
        self._store.scheduler_release(job_id, self.STORE_OWNER)

    def claim(self, job_id: str, bot: str) -> Job:
        if any(holders == bot for holders in self.busy.values()):
            raise FactoryError("bot already has a job: " + bot)
        job = self.get(job_id)
        if job.state != "confirmed":
            raise FactoryError("job is not confirmed: " + job.state)
        if self._store is not None:
            # The shared claim lock: a second scheduler cannot start this job.
            if not self._store.scheduler_claim(job.id, self.STORE_OWNER):
                raise FactoryError(
                    "job already claimed by another scheduler: "
                    + str(self._store.scheduler_owner(job.id)))
            token = uuid.uuid4().hex
            if not self._store.reserve_external(
                    job.id, self.STORE_OWNER, token, time.time() + 3600):
                self._store.scheduler_release(job.id, self.STORE_OWNER)
                raise FactoryError("the shared job record refused the claim: " + job.id)
            self._store_tokens[job.id] = token
        self.busy[job.id] = bot
        return self.move(job_id, "running", bot=bot)

    def release(self, job_id: str) -> None:
        self.busy.pop(job_id, None)
        self._store_release(job_id)

    def add_proof(self, job_id: str, name: str, ran: bool, exit_code: int | None,
                  output: str) -> bool:
        """Record a check. Only a check that ran and exited 0 counts as passed."""
        job = self.get(job_id)
        passed = bool(ran and exit_code == 0)
        job.proofs.append({"name": name, "ran": ran, "exit_code": exit_code,
                           "passed": passed, "output": (output or "")[:4000]})
        self._save(job, "proof", name=name, passed=passed)
        return passed

    def can_publish(self, job_id: str) -> bool:
        job = self.get(job_id)
        return bool(job.approved_by) and any(p["passed"] for p in job.proofs)

    def block(self, job_id: str, reason: str, need: str) -> dict:
        """A problem the factory cannot get past. Meant to reach Micah at once."""
        job = self.get(job_id)
        entry = {"at": _now(), "reason": reason, "need": need}
        job.blockers.append(entry)
        job.state = "blocked"
        self._save(job, "blocked", **entry)
        self._store_release(job_id)
        return entry

    # --- shared job record: heartbeat, error codes, handoff note ---
    def heartbeat(self, job_id: str, bot: str) -> None:
        """One line a minute while the job runs. A missed heartbeat means stalled."""
        job = self.get(job_id)
        job.heartbeat_at = time.time()
        job.heartbeat_by = bot
        self._save(job, "heartbeat", by=bot)

    def stalled(self, job_id: str, limit: float = 180.0, now: float | None = None) -> bool:
        """True when no heartbeat came for `limit` seconds. This alerts Micah at once."""
        now = now or time.time()
        job = self.get(job_id)
        return bool(job.heartbeat_at and now - job.heartbeat_at > limit)

    def fail(self, job_id: str, code: str, text: str) -> dict:
        """Standard error code plus the exact error text, for the failure memory."""
        if code not in ERROR_CODES:
            raise FactoryError("unknown error code: " + code)
        job = self.get(job_id)
        entry = {"at": _now(), "code": code, "text": text[:8000]}
        job.blockers.append(entry)
        self._save(job, "failed", **entry)
        return entry

    def handoff(self, job_id: str, tried: str, next_step: str) -> None:
        """What was tried and what to try next, so nobody starts from zero."""
        job = self.get(job_id)
        job.handoffs.append({"at": _now(), "tried": tried[:8000], "next": next_step[:8000]})
        self._save(job, "handoff", bot=job.heartbeat_by)


class Review:
    """A second model read the diff. Recorded before any pull request is opened."""

    def __init__(self, queue: Queue, reviewer: str):
        self.queue = queue
        self.reviewer = reviewer

    def record(self, job_id: str, verdict: str, note: str = "") -> bool:
        job = self.queue.get(job_id)
        ok = verdict in ("approve", "changes-requested")
        job.proofs.append({"name": "review:" + self.reviewer, "ran": True,
                           "exit_code": 0 if ok else None, "passed": verdict == "approve",
                           "output": note[:4000]})
        self.queue._save(job, "review", reviewer=self.reviewer, verdict=verdict)
        return ok


class Gate:
    """The publish gate: a pull request opens only after the tests pass and the reviewer checks."""

    def __init__(self, queue: Queue):
        self.queue = queue

    def blocked_reason(self, job_id: str) -> str:
        job = self.queue.get(job_id)
        if not job.approved_by:
            return "not approved"
        if job.state == "blocked":
            return job.blockers[-1]["reason"] if job.blockers else "blocked"
        # Only real test runs count here. A reviewer's approval is never a test,
        # and the newest test run on the change must be the one that passed.
        tests = [p for p in job.proofs if not p["name"].startswith("review:")]
        if not tests:
            return "no test has run"
        if not tests[-1]["passed"]:
            return "the latest test run failed"
        if any(p["name"].startswith("review:") and not p["passed"] for p in job.proofs):
            return "a reviewer asked for changes"
        if not any(p["name"].startswith("review:") and p["passed"] for p in job.proofs):
            return "no reviewer has approved the change"
        return ""


def publish(queue: Queue, job_id: str) -> bool:
    """Open the draft pull request, or close the gate with one line of reason."""
    reason = Gate(queue).blocked_reason(job_id)
    if reason:
        queue.block(job_id, reason, "open the sandbox or call a reviewer")
        return False
    queue.move(job_id, "draft_pr")
    return True
