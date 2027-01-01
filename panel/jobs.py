"""Canonical, durable records and step leases shared by pipeline clients."""

import json
import hmac
import math
import os
import re
import sqlite3
import threading
import time
import uuid
from pathlib import Path

from panel.envelope import KINDS, validate
from panel.task_types import task_type, tier_rank
from panel.critics import critic_author
from panel.register import LaneScoreStore, default_lane_score_path, load_register
from panel.router import Router


_CONTEXT_FIELDS = {
    "brief", "decisions", "files_touched", "last_test_result", "next_step",
}
_STEP_NAMES = {"plan", "code", "test", "review", "report"}
_JOB_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,80}\Z")
_LANE_ALIASES = {"copilot": "copilot-agent", "glm": "glm-5.3"}
HELP_KINDS = {"review", "second_attempt", "missing_capability"}
MAX_HELPERS_PER_JOB = 2
# B28 part `spec` rule 2: hand-offs per job (lane fallback, reassignment,
# help that takes over) are capped; the cap comes from the job spec's
# lane limits (`max_handoffs`) and defaults to 3. Help *requests* keep
# their own separate cap above (MAX_HELPERS_PER_JOB = 2).
DEFAULT_HANDOFF_CAP = 3
HANDOFF_LIMIT_KEY = "max_handoffs"


def _encoded(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, sort_keys=True)


_FAILED_WORDS = {"failed", "fail", "failure", "error"}


def _result_failed(result):
    """A step/final result is a failure from its own recorded fields, never from prose."""
    if not isinstance(result, dict):
        return False
    if result.get("passed") is False:
        return True
    status = result.get("status")
    return isinstance(status, str) and status.strip().lower() in _FAILED_WORDS


def _test_entry_outcome(entry):
    """True/False for one recorded test entry, None when it records no outcome.

    Test entries arrive in the shapes the step path and the factory path
    already write: a bare bool result, {"ok": bool}, or a factory proof step
    {"checks": {"ok": bool}}. A reviewer's approval is never a test entry:
    reviews are recorded as results, not tests, so they cannot pass this.
    """
    if not isinstance(entry, dict):
        return None
    result = entry.get("result")
    if type(result) is bool:
        return result
    if isinstance(result, dict) and type(result.get("ok")) is bool:
        return result["ok"]
    if type(entry.get("ok")) is bool:
        return entry["ok"]
    checks = entry.get("checks")
    if isinstance(checks, dict) and type(checks.get("ok")) is bool:
        return checks["ok"]
    return None


def _verified_tests(tests):
    """One meaning of success: a real test ran and passed, and the newest
    recorded test outcome is not a failure."""
    outcomes = [outcome for outcome in (_test_entry_outcome(entry) for entry in tests)
                if outcome is not None]
    return bool(outcomes) and outcomes[-1] is True and any(outcomes)


def _review_approved(steps, results):
    """Reviewer approval, when the job has a review step: its latest recorded
    result exists and is not a failure. Jobs with no review step need none."""
    review_indexes = [index for index, step in enumerate(steps)
                      if step.get("name") == "review"]
    if not review_indexes:
        return True
    index = review_indexes[-1]
    for entry in reversed(results):
        if entry.get("step") == index:
            return not _result_failed(entry.get("result"))
    return False


def write_workspace_context(worktree, job, context):
    """Atomically write a public-only, compact checkpoint file into a job branch."""
    if not isinstance(job, dict) or job.get("privacy") != "public":
        raise PermissionError("only public jobs can share workspace context")
    job_id = job.get("id")
    if not isinstance(job_id, str) or not _JOB_ID.fullmatch(job_id):
        raise ValueError("invalid job id")
    context = JobStore._context(context)
    root = Path(worktree).resolve()
    directory = root / ".job"
    if directory.is_symlink():
        raise ValueError("invalid job context directory")
    directory.mkdir(mode=0o700, exist_ok=True)
    path = directory / f"{job_id}.json"
    if path.is_symlink():
        raise ValueError("invalid job context path")
    value = {"id": job_id, **context}
    temporary = directory / f".{job_id}.{uuid.uuid4().hex}.tmp"
    try:
        temporary.write_text(_encoded(value) + "\n", encoding="utf-8")
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
        os.chmod(path, 0o644)
    finally:
        temporary.unlink(missing_ok=True)
    return path


class JobStore:
    """One SQLite record per job, including steps, handoffs, and results."""

    def __init__(self, path):
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.path.parent.stat().st_mode & 0o077:
            raise ValueError("job store directory must be private")
        repository = Path(__file__).resolve().parent.parent
        if self.path.resolve().is_relative_to(repository):
            raise ValueError("job store must be outside the repository")
        self._lock = threading.RLock()
        self.db = sqlite3.connect(self.path, timeout=30, check_same_thread=False)
        os.chmod(self.path, 0o600)
        self.db.execute("PRAGMA secure_delete=ON")
        self._score_store = LaneScoreStore(default_lane_score_path())
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS job_records (
                id TEXT PRIMARY KEY, job TEXT NOT NULL, envelope TEXT,
                status TEXT NOT NULL, steps TEXT NOT NULL, active_step INTEGER NOT NULL,
                step_lanes TEXT NOT NULL, results TEXT NOT NULL, tests TEXT NOT NULL,
                decisions TEXT NOT NULL, cost TEXT NOT NULL, checkpoints TEXT NOT NULL,
                context TEXT NOT NULL, branch TEXT, lane TEXT, lease_lane TEXT,
                lease_token TEXT, lease_until REAL, legal INTEGER NOT NULL,
                created REAL NOT NULL, updated REAL NOT NULL
            )
        """)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS job_queue_events (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT NOT NULL,
                state TEXT NOT NULL, at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS job_queue_settings (
                id INTEGER PRIMARY KEY CHECK(id=1), lane_caps TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS job_queue_completions (
                job_id TEXT PRIMARY KEY, lease_token TEXT NOT NULL, result TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS scheduler_claims (
                job_id TEXT PRIMARY KEY, owner TEXT NOT NULL, at REAL NOT NULL
            );
        """)
        columns = {row[1] for row in self.db.execute("PRAGMA table_info(job_records)")}
        if "help_events" not in columns:
            self.db.execute(
                "ALTER TABLE job_records ADD COLUMN help_events "
                "TEXT NOT NULL DEFAULT '[]'"
            )
        # B28 part `spec`: explicit owner + ownership history (rule 1) and
        # hand-off count / events / cap (rule 2) on the shared record.
        for name, ddl in (
            ("owner", "TEXT"),
            ("owner_history", "TEXT NOT NULL DEFAULT '[]'"),
            ("handoffs", "TEXT NOT NULL DEFAULT '[]'"),
            ("handoff_count", "INTEGER NOT NULL DEFAULT 0"),
            ("handoff_cap", f"INTEGER NOT NULL DEFAULT {DEFAULT_HANDOFF_CAP}"),
            ("stalled", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if name not in columns:
                self.db.execute(
                    f"ALTER TABLE job_records ADD COLUMN {name} {ddl}"
                )
        # B30 part `notes`: shared notes board on the record. A note is
        # active until a lane marks it superseded or wrong; superseded
        # notes stay in this history but leave the handed-on context.
        if "notes" not in columns:
            self.db.execute(
                "ALTER TABLE job_records ADD COLUMN notes "
                "TEXT NOT NULL DEFAULT '[]'"
            )
        if "task_type" not in columns:
            self.db.execute("ALTER TABLE job_records ADD COLUMN task_type TEXT")
            for job_id, encoded, envelope in self.db.execute(
                    "SELECT id,job,envelope FROM job_records").fetchall():
                original = json.loads(envelope or encoded)
                if original:
                    self.db.execute("UPDATE job_records SET task_type=? WHERE id=?",
                                    (task_type(original), job_id))
        self.db.commit()

    def close(self):
        self.db.close()

    def scheduler_claim(self, job_id, owner):
        """Cross-scheduler claim lock: the one record every scheduler shares.

        Returns True when `owner` holds the claim after the call (new claim
        or its own existing one), False when a different scheduler already
        holds it — so two schedulers can never start the same job.
        """
        if not isinstance(owner, str) or not owner:
            raise ValueError("claim owner is required")
        with self._lock, self.db:
            row = self.db.execute(
                "SELECT owner FROM scheduler_claims WHERE job_id=?", (job_id,)
            ).fetchone()
            if row is not None:
                return row[0] == owner
            self.db.execute(
                "INSERT INTO scheduler_claims VALUES (?,?,?)",
                (job_id, owner, time.time()),
            )
            return True

    def scheduler_release(self, job_id, owner):
        with self._lock, self.db:
            cursor = self.db.execute(
                "DELETE FROM scheduler_claims WHERE job_id=? AND owner=?",
                (job_id, owner),
            )
            return cursor.rowcount == 1

    def scheduler_owner(self, job_id):
        with self._lock:
            row = self.db.execute(
                "SELECT owner FROM scheduler_claims WHERE job_id=?", (job_id,)
            ).fetchone()
            return row[0] if row else None

    @staticmethod
    def _steps(job):
        payload = job.get("payload", {})
        source = job.get("steps")
        if source is None and isinstance(payload, dict):
            source = payload.get("steps")
        if source is None:
            text = job.get("text")
            if not isinstance(text, str):
                text = payload.get("text", "") if isinstance(payload, dict) else ""
            if not isinstance(text, str):
                text = ""
            choices = {
                match.group(1).lower(): match.group(2)
                for match in re.finditer(
                    r"(?im)^\s*STEP\s+(plan|code|test|review|report)\s*:\s*"
                    r"([A-Za-z0-9_.-]+|router picks)\s*$",
                    text,
                )
            }
            names = ["plan", "code", "test", "review", "report"]
            source = [{"name": name, "lane": choices.get(name, "router picks")}
                      for name in names]
        if not isinstance(source, list) or not source or len(source) > 50:
            raise ValueError("steps must be a nonempty list")
        steps = []
        lanes = {}
        for index, value in enumerate(source):
            if isinstance(value, str):
                name, lane = value, "router picks"
            elif isinstance(value, dict) and set(value) <= {"name", "lane"}:
                name, lane = value.get("name"), value.get("lane", "router picks")
            else:
                raise ValueError("invalid step")
            if not isinstance(name, str) or not name.strip() or len(name) > 256:
                raise ValueError("invalid step name")
            if not isinstance(lane, str) or not lane:
                raise ValueError("step lane must be a nonempty string")
            if lane.lower() == "router picks":
                lane = "router picks"
            steps.append({"name": name})
            lanes[str(index)] = lane
        return steps, lanes

    @staticmethod
    def _spec_handoff_cap(job):
        """Hand-off cap from the job spec's lane limits, else the default.

        Reads ``max_handoffs`` from ``job["spec"]["lane_limits"]``: the
        ``"*"`` entry when present, otherwise the smallest lane-specific
        value, otherwise ``DEFAULT_HANDOFF_CAP``.
        """
        spec = job.get("spec") if isinstance(job, dict) else None
        limits = spec.get("lane_limits") if isinstance(spec, dict) else None
        if isinstance(limits, dict):
            values = []
            for lane, entry in limits.items():
                if isinstance(entry, dict):
                    value = entry.get(HANDOFF_LIMIT_KEY)
                    if type(value) is int and value >= 0:
                        if lane == "*":
                            return value
                        values.append(value)
            if values:
                return min(values)
        return DEFAULT_HANDOFF_CAP

    def create(self, job, *, legal=True, branch=None, share_cleared=False):
        if not isinstance(job, dict) or not isinstance(job.get("id"), str) or not job["id"]:
            raise ValueError("job must have a nonempty id")
        typed = task_type(job)
        envelope = None
        if job.get("version") == "adapter/1":
            validate(job)
            envelope = _encoded(job)
        if job.get("legal") is True and job.get("privacy") == "public" and not share_cleared:
            # H10: legal work stays local until sharing is explicitly cleared.
            # A job that declares itself legal is never stored as public.
            job = {**job, "privacy": "micah"}
            if envelope is not None:
                envelope = _encoded(job)
        validate_json = _encoded(job)
        steps, lanes = self._steps(job)
        register = {item["name"]: item for item in load_register()}
        for requested in lanes.values():
            lane = register.get(_LANE_ALIASES.get(requested, requested))
            if lane is not None and not lane["on"]:
                # H5: a paused (switched-off) route is never planned onto a new job.
                raise ValueError("step lane is switched off: " + requested)
        now = time.time()
        record = (
            job["id"], validate_json, envelope, "queued", _encoded(steps), 0,
            _encoded(lanes), "[]", "[]", "[]", "{}", "[]", "{}",
            branch, None, None, None, None, int(bool(legal)), now, now, "[]",
            None, "[]", "[]", 0, self._spec_handoff_cap(job), 0, "[]",
        )
        with self._lock, self.db:
            old = self.db.execute(
                "SELECT job,envelope,task_type FROM job_records WHERE id=?", (job["id"],)
            ).fetchone()
            if old is None:
                self.db.execute(
                    "INSERT INTO job_records (id,job,envelope,status,steps,active_step,"
                    "step_lanes,results,tests,decisions,cost,checkpoints,context,branch,lane,"
                    "lease_lane,lease_token,lease_until,legal,created,updated,help_events,"
                    "owner,owner_history,handoffs,handoff_count,handoff_cap,stalled,notes) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    record,
                )
            else:
                old_job = json.loads(old[0])
                if old[2] is not None and old[2] != typed:
                    raise ValueError("job id already exists with a different task type")
                if envelope is not None:
                    if old[1] is not None and old[1] != envelope:
                        raise ValueError("job id already exists with a different envelope")
                    merged_job = job if old_job.get("version") == "adapter/1" else old_job
                    self.db.execute(
                        "UPDATE job_records SET job=?,envelope=? WHERE id=?",
                        (_encoded(merged_job), envelope, job["id"]),
                    )
                elif old[1] is not None and old_job.get("version") == "adapter/1":
                    self.db.execute(
                        "UPDATE job_records SET job=? WHERE id=?",
                        (validate_json, job["id"]),
                    )
                elif old_job != job:
                    raise ValueError("job id already exists with different content")
            self.db.execute("UPDATE job_records SET task_type=? WHERE id=?",
                            (typed, job["id"]))
        return self.get(job["id"])

    def _row(self, job_id):
        row = self.db.execute(
            "SELECT job,envelope,status,steps,active_step,step_lanes,results,tests,"
            "decisions,cost,checkpoints,context,branch,lane,lease_lane,lease_until,"
            "legal,created,updated,help_events,owner,owner_history,handoffs,"
            "handoff_count,handoff_cap,stalled,notes,task_type FROM job_records WHERE id=?",
            (job_id,),
        ).fetchone()
        if row is None:
            return None
        keys = (
            "job", "envelope", "status", "steps", "active_step", "step_lanes",
            "results", "tests", "decisions", "cost", "checkpoints", "context",
            "branch", "lane", "lease_lane", "lease_until", "legal", "created", "updated",
            "help_events", "owner", "owner_history", "handoffs",
            "handoff_count", "handoff_cap", "stalled", "notes", "task_type",
        )
        value = dict(zip(keys, row))
        for key in ("job", "steps", "step_lanes", "results", "tests", "decisions",
                    "cost", "checkpoints", "context", "help_events",
                    "owner_history", "handoffs", "notes"):
            value[key] = json.loads(value[key])
        if value["envelope"] is not None:
            value["envelope"] = json.loads(value["envelope"])
        value["legal"] = bool(value["legal"])
        value["stalled"] = bool(value["stalled"])
        return value

    def _change_owner(self, job_id, new_owner, event, *, now=None, step=None):
        """Sync the explicit ``owner`` field and its history (rule 1).

        The current owner is whoever holds the lease; every change closes
        the open history entry and, for a new owner, opens the next one.
        Call inside the store lock/transaction after the lease update.
        """
        now = time.time() if now is None else now
        row = self.db.execute(
            "SELECT owner,owner_history FROM job_records WHERE id=?", (job_id,),
        ).fetchone()
        if row is None:
            return
        history = json.loads(row[1])
        open_entry = (
            history[-1] if history and history[-1].get("ended_at") is None
            else None
        )
        if open_entry is not None and open_entry.get("owner") == new_owner:
            if row[0] != new_owner:
                self.db.execute(
                    "UPDATE job_records SET owner=? WHERE id=?",
                    (new_owner, job_id),
                )
            return
        if open_entry is not None:
            open_entry["ended_at"] = now
            open_entry["end_event"] = event
        if new_owner is not None:
            history.append({
                "owner": new_owner, "step": step, "started_at": now,
                "ended_at": None, "event": event,
            })
        self.db.execute(
            "UPDATE job_records SET owner=?,owner_history=? WHERE id=?",
            (new_owner, _encoded(history), job_id),
        )

    def _record_handoff(self, job_id, *, kind, from_lane, to_lane, now=None):
        """Count one hand-off (rule 2) and report whether the cap is hit.

        At the cap the caller must send the job to the normal fallback
        once and mark it stalled; ``_mark_stalled`` does the second half.
        """
        now = time.time() if now is None else now
        record = self._row(job_id)
        if record is None:
            return None
        count = record["handoff_count"] + 1
        handoffs = record["handoffs"]
        handoffs.append({
            "count": count, "kind": kind, "from_lane": from_lane,
            "to_lane": to_lane, "at": now,
        })
        self.db.execute(
            "UPDATE job_records SET handoff_count=?,handoffs=?,updated=? "
            "WHERE id=?",
            (count, _encoded(handoffs), now, job_id),
        )
        return {"count": count, "cap": record["handoff_cap"],
                "at_cap": count >= record["handoff_cap"]}

    def _mark_stalled(self, job_id, *, now=None):
        """Report a job as stalled at the hand-off cap: lease released,
        owner cleared, status ``stalled`` — never passed round again."""
        now = time.time() if now is None else now
        self.db.execute(
            "UPDATE job_records SET status='stalled',stalled=1,"
            "lease_lane=NULL,lease_token=NULL,lease_until=NULL,updated=? "
            "WHERE id=?",
            (now, job_id),
        )
        self._change_owner(job_id, None, "stalled", now=now)

    def owner_history(self, job_id):
        """Who owned the job when: the recorded ownership history."""
        with self._lock:
            record = self._row(job_id)
            return list(record["owner_history"]) if record else []

    def get(self, job_id):
        with self._lock:
            return self._row(job_id)

    def delete(self, job_id):
        with self._lock, self.db:
            self.db.execute("DELETE FROM job_records WHERE id=?", (job_id,))

    def prune(self, job_id):
        with self._lock, self.db:
            self.db.execute(
                "UPDATE job_records SET job='{}',envelope=NULL,steps='[]',active_step=0,"
                "step_lanes='{}',results='[]',tests='[]',decisions='[]',cost='{}',"
                "checkpoints='[]',context='{}',branch=NULL,lane=NULL,lease_lane=NULL,task_type=NULL,"
                "lease_token=NULL,lease_until=NULL,owner=NULL,notes='[]',updated=? WHERE id=?",
                (time.time(), job_id),
            )

    def list(self):
        with self._lock:
            ids = [row[0] for row in self.db.execute(
                "SELECT id FROM job_records ORDER BY created,id"
            )]
            return [self._row(job_id) for job_id in ids]

    def _lane(self, job, step_name, requested, legal, *, source_lane=None, exclude=()):
        lanes = load_register()
        lane_map = {item["name"]: item for item in lanes}
        routed = dict(job)
        if routed.get("version") != "adapter/1":
            kind = routed.get("kind", "code")
            routed["kind"] = kind if isinstance(kind, str) and kind in KINDS else "code"
            target = routed.get("target", "any")
            routed["target"] = (
                target if isinstance(target, str)
                and target in {"panel", "laptop", "phone", "any"} else "any"
            )
            routed["privacy"] = routed.get("privacy", "public")
        # A coding workflow's review is not certified merely by a T9 build.
        if step_name.casefold() == "review":
            routed["task_type"] = "T10" if routed["kind"] == "code" else "T7"
        author = critic_author(routed) if routed.get("version") == "adapter/1" else None
        author_provider = lane_map.get(author, {}).get("provider") if author else None

        def independent(candidate):
            provider = candidate.get("provider")
            return author is None or (
                author_provider not in {None, "", "unknown"}
                and provider not in {None, "", "unknown", author_provider}
                and candidate["name"] != author
            )

        if requested != "router picks":
            requested = _LANE_ALIASES.get(requested, requested)
            lane = lane_map.get(requested)
            if lane is None:
                raise ValueError("unknown step lane")
            if requested in exclude:
                raise PermissionError("step lane is not eligible")
            router = Router(lanes, _NullLedger())
            if (not independent(lane)
                    or not router._eligible(lane, routed, legal, source_lane=source_lane)):
                raise PermissionError("step lane is not eligible")
            return requested
        router = Router(lanes, _NullLedger(), score_store=self._score_store)
        candidates = [
            item for item in lanes
            if router._eligible(item, routed, legal, source_lane=source_lane)
            and independent(item)
            and item["name"] not in exclude
            and item.get("capabilities", {}).get(routed["kind"]) in {"ok", "strong"}
        ]
        if not candidates:
            raise PermissionError("no eligible lane for step")
        def routing_score(item):
            # B28: higher calibrated success rate wins when CALIBRATED;
            # UNDECIDED lanes fall back to the recorded lane score.
            try:
                rate = self._score_store.calibrated_success_rate(
                    item["name"], routed["kind"])
            except Exception:
                rate = None
            return rate if rate is not None else self._score_store.score(
                item["name"], routed["kind"])

        candidates.sort(
            key=lambda item: (
                tier_rank(item), -routing_score(item),
                -router._honesty(item),
                next(index for index, value in enumerate(lanes)
                     if value["name"] == item["name"]),
            )
        )
        return candidates[0]["name"]

    def claim(self, lane, *, lease_seconds=60, step=None):
        if not isinstance(lane, str) or not lane:
            raise ValueError("lane is required")
        if (not isinstance(lease_seconds, (int, float)) or isinstance(lease_seconds, bool)
                or not math.isfinite(lease_seconds) or lease_seconds <= 0):
            raise ValueError("lease duration must be positive")
        now = time.time()
        with self._lock, self.db:
            expired = [row[0] for row in self.db.execute(
                "SELECT id FROM job_records WHERE lease_until IS NOT NULL "
                "AND lease_until<=?", (now,),
            )]
            self.db.execute(
                "UPDATE job_records SET lease_lane=NULL,lease_token=NULL,lease_until=NULL "
                "WHERE lease_until IS NOT NULL AND lease_until<=?", (now,),
            )
            for expired_id in expired:
                self._change_owner(expired_id, None, "lease_expired", now=now)
            rows = self.db.execute(
                "SELECT id FROM job_records WHERE status IN ('queued','running') "
                "AND lease_token IS NULL ORDER BY created,id"
            ).fetchall()
            for (job_id,) in rows:
                record = self._row(job_id)
                if record["job"].get("privacy") != "public":
                    continue
                index = record["active_step"]
                if index >= len(record["steps"]):
                    continue
                current = record["steps"][index]
                if step is not None and current["name"] != step:
                    continue
                requested = record["step_lanes"][str(index)]
                source_lane = (
                    "folder-agent"
                    if any(_LANE_ALIASES.get(value, value) == "folder-agent"
                           for value in record["step_lanes"].values())
                    else None
                )
                try:
                    assigned = self._lane(dict(record["job"], task_type=record["task_type"]),
                                          current["name"], requested,
                                          record["legal"], source_lane=source_lane)
                except PermissionError:
                    if _LANE_ALIASES.get(requested, requested) == lane:
                        raise
                    continue
                except ValueError:
                    continue
                if requested != "router picks" and assigned != lane:
                    continue
                if requested == "router picks" and assigned != lane:
                    continue
                # Rule 2: a different lane picking up the same step after
                # the previous owner's lease expired is a hand-off (a
                # planned checkpoint reassignment is counted there, at
                # the checkpoint, not again here). One that would reach
                # the cap is recorded, the job stalls, and it is not
                # claimed.
                history = record["owner_history"]
                last = history[-1] if history else None
                takeover = (
                    last is not None and last.get("ended_at") is not None
                    and last.get("end_event") == "lease_expired"
                    and last.get("owner") not in (None, lane)
                    and last.get("step") == index
                )
                if takeover and (
                        record["handoff_count"] + 1 >= record["handoff_cap"]):
                    self._record_handoff(
                        job_id, kind="takeover", from_lane=last["owner"],
                        to_lane=lane, now=now,
                    )
                    self._mark_stalled(job_id, now=now)
                    continue
                token = uuid.uuid4().hex
                expires = now + lease_seconds
                self.db.execute(
                    "UPDATE job_records SET status='running',lane=?,lease_lane=?,"
                    "lease_token=?,lease_until=?,updated=? WHERE id=?",
                    (lane, lane, token, expires, now, job_id),
                )
                self._change_owner(job_id, lane, "claimed", now=now, step=index)
                if takeover:
                    self._record_handoff(
                        job_id, kind="takeover", from_lane=last["owner"],
                        to_lane=lane, now=now,
                    )
                return {
                    "job": record["job"], "step": current["name"], "step_index": index,
                    "lane": lane, "owner": lane, "lease_token": token,
                    "lease_until": expires,
                    "context": record["context"],
                    "notes": self._active_notes(record),
                }
        return None

    def lease_available(self, job_id):
        now = time.time()
        with self._lock, self.db:
            self.db.execute(
                "UPDATE job_records SET lease_lane=NULL,lease_token=NULL,lease_until=NULL "
                "WHERE id=? AND lease_until IS NOT NULL AND lease_until<=?",
                (job_id, now),
            )
            row = self.db.execute(
                "SELECT lease_token FROM job_records WHERE id=?", (job_id,)
            ).fetchone()
            return row is not None and row[0] is None

    def reserve_external(self, job_id, lane, token, lease_until):
        now = time.time()
        with self._lock, self.db:
            record = self._row(job_id)
            cursor = self.db.execute(
                "UPDATE job_records SET status='running',lane=?,lease_lane=?,lease_token=?,"
                "lease_until=?,updated=? WHERE id=? AND (lease_token IS NULL OR lease_until<=?)",
                (lane, lane, token, lease_until, now, job_id, now),
            )
            if cursor.rowcount != 1:
                return False
            self._change_owner(
                job_id, lane, "reserved", now=now,
                step=record["active_step"] if record else None,
            )
            previous = record["owner"] if record else None
            if previous is not None and previous != lane:
                info = self._record_handoff(
                    job_id, kind="reassignment", from_lane=previous,
                    to_lane=lane, now=now,
                )
                if info is not None and info["at_cap"]:
                    self._mark_stalled(job_id, now=now)
                    return False
            return True

    def release_external(self, job_id, token, *, status="queued", result=None):
        with self._lock, self.db:
            record = self._row(job_id)
            if record is None:
                return False
            stored = self.db.execute(
                "SELECT lease_token FROM job_records WHERE id=?", (job_id,)
            ).fetchone()
            if stored is None or stored[0] != token:
                return False
            results = record["results"]
            if result is not None:
                results.append({"result": result, "at": time.time()})
            cursor = self.db.execute(
                "UPDATE job_records SET status=?,lease_lane=NULL,lease_token=NULL,"
                "lease_until=NULL,results=?,updated=? "
                "WHERE id=? AND lease_token=?",
                (status, _encoded(results), time.time(), job_id, token),
            )
            if cursor.rowcount == 1:
                self._change_owner(job_id, None, "released")
            return cursor.rowcount == 1

    @staticmethod
    def _context(context):
        if not isinstance(context, dict) or set(context) - _CONTEXT_FIELDS:
            raise ValueError("invalid checkpoint context")
        if "brief" in context and (
            not isinstance(context["brief"], str) or len(context["brief"]) > 8192
        ):
            raise ValueError("invalid checkpoint brief")
        if "decisions" in context and (
            not isinstance(context["decisions"], list)
            or any(not isinstance(item, str) or len(item) > 1024
                   for item in context["decisions"])
        ):
            raise ValueError("invalid checkpoint decisions")
        if "next_step" in context and (
            context["next_step"] is not None
            and (not isinstance(context["next_step"], str)
                 or len(context["next_step"]) > 256)
        ):
            raise ValueError("invalid next step")
        test = context.get("last_test_result")
        if test is not None and type(test) is not bool and (
            not isinstance(test, dict) or set(test) - {"ok", "reason"}
            or type(test.get("ok")) is not bool
            or ("reason" in test and (not isinstance(test["reason"], str)
                                      or len(test["reason"]) > 512))
        ):
            raise ValueError("invalid last test result")
        encoded = _encoded(context)
        if len(encoded.encode("utf-8")) > 32768:
            raise ValueError("checkpoint context is too large")
        if any(isinstance(value, str) and len(value) > 8192 for value in context.values()):
            raise ValueError("checkpoint context field is too large")
        if "files_touched" in context and (
            not isinstance(context["files_touched"], list)
            or any(not isinstance(item, str) or len(item) > 512
                   for item in context["files_touched"])
        ):
            raise ValueError("invalid touched-file list")
        return context

    def checkpoint(self, job_id, lease_token, context, *, release=False, next_lane=None,
                   saved_tokens=0, saved_requests=0):
        context = self._context(context)
        if next_lane is not None and (
            not isinstance(next_lane, str) or not next_lane
        ):
            raise ValueError("next lane must be a nonempty string")
        for value in (saved_tokens, saved_requests):
            if type(value) is not int or value < 0:
                raise ValueError("handoff savings must be nonnegative integers")
        now = time.time()
        with self._lock, self.db:
            record = self._row(job_id)
            if (record is None or record["lease_until"] is None
                    or record["lease_until"] <= now):
                return False
            stored_token = self.db.execute(
                "SELECT lease_token FROM job_records WHERE id=?", (job_id,)
            ).fetchone()[0]
            if not stored_token or not isinstance(lease_token, str) or not hmac.compare_digest(
                    stored_token, lease_token):
                return False
            checkpoints = record["checkpoints"]
            checkpoints.append({
                "step": record["active_step"], "lane": record["lane"],
                "at": now, "context": context,
                "saved_tokens": saved_tokens, "saved_requests": saved_requests,
            })
            decisions = record["decisions"]
            decisions.extend(
                item for item in context.get("decisions", []) if item not in decisions
            )
            step_lanes = record["step_lanes"]
            previous_step_lane = step_lanes.get(str(record["active_step"]))
            if next_lane is not None:
                folder_agent_job = any(
                    _LANE_ALIASES.get(value, value) == "folder-agent"
                    for value in step_lanes.values()
                )
                next_lane_config = next(
                    (item for item in load_register()
                     if item["name"] == _LANE_ALIASES.get(next_lane, next_lane)),
                    None,
                )
                if (folder_agent_job and next_lane_config is not None
                        and "folder-agent" in next_lane_config.get("blocked_sources", ())):
                    raise PermissionError("lane is unavailable for Folder Agent handoffs")
                step_lanes[str(record["active_step"])] = next_lane
            cost = record["cost"]
            cost["tokens_saved"] = cost.get("tokens_saved", 0) + saved_tokens
            cost["requests_saved"] = cost.get("requests_saved", 0) + saved_requests
            self.db.execute(
                "UPDATE job_records SET context=?,checkpoints=?,lease_lane=?,lease_token=?,"
                "lease_until=?,step_lanes=?,cost=?,decisions=?,updated=? WHERE id=?",
                (_encoded(context), _encoded(checkpoints),
                 None if release else record["lease_lane"],
                 None if release else stored_token,
                 None if release else record["lease_until"], _encoded(step_lanes),
                 _encoded(cost), _encoded(decisions), now, job_id),
            )
            if release:
                self._change_owner(job_id, None, "checkpoint_release", now=now)
            # Rule 2: reassigning the unfinished step to a different lane
            # is a hand-off; at the cap the job stalls instead of being
            # passed round again.
            if next_lane is not None and next_lane != previous_step_lane:
                info = self._record_handoff(
                    job_id, kind="reassignment", from_lane=previous_step_lane,
                    to_lane=next_lane, now=now,
                )
                if info is not None and info["at_cap"]:
                    self._mark_stalled(job_id, now=now)
            return True

    def result(self, job_id, lease_token, result, *, test_result=None, cost=None):
        if not isinstance(result, dict) or set(result) - {"status", "reason", "passed"}:
            raise ValueError("result must contain safe status metadata only")
        if ("status" in result and (not isinstance(result["status"], str)
                                    or len(result["status"]) > 40)
                or "reason" in result and (not isinstance(result["reason"], str)
                                           or len(result["reason"]) > 512)
                or "passed" in result and type(result["passed"]) is not bool):
            raise ValueError("invalid result metadata")
        if test_result is not None and type(test_result) is not bool and (
            not isinstance(test_result, dict) or set(test_result) - {"ok", "reason"}
            or type(test_result.get("ok")) is not bool
            or ("reason" in test_result and (
                not isinstance(test_result["reason"], str)
                or len(test_result["reason"]) > 512
            ))
        ):
            raise ValueError("invalid test result")
        encoded = _encoded(result)
        if len(encoded.encode("utf-8")) > 32768:
            raise ValueError("result is too large")
        now = time.time()
        with self._lock, self.db:
            record = self._row(job_id)
            if record is None or record["lease_until"] is None or record["lease_until"] <= now:
                return False
            stored_token = self.db.execute(
                "SELECT lease_token FROM job_records WHERE id=?", (job_id,)
            ).fetchone()[0]
            if not stored_token or not isinstance(lease_token, str) or not hmac.compare_digest(
                    stored_token, lease_token):
                return False
            results, tests = record["results"], record["tests"]
            results.append({"step": record["active_step"], "lane": record["lane"],
                            "result": result, "at": now})
            if test_result is not None:
                tests.append({"step": record["active_step"], "result": test_result, "at": now})
            decisions = record["decisions"]
            if isinstance(result, dict) and result.get("decision") is not None:
                decisions.append(result["decision"])
            total_cost = record["cost"]
            if cost is not None:
                if not isinstance(cost, dict) or any(
                    not isinstance(key, str) or not isinstance(value, (int, float))
                    or isinstance(value, bool) or value < 0
                    for key, value in cost.items()
                ):
                    raise ValueError("cost must contain nonnegative numeric values")
                for key, value in cost.items():
                    total_cost[key] = total_cost.get(key, 0) + value
            index = record["active_step"] + 1
            final = index >= len(record["steps"])
            if not final:
                status, index = "queued", index
            elif _result_failed(result):
                # H3: a failed final step is a failed job, never "done".
                status = "failed"
            elif _verified_tests(tests) and _review_approved(record["steps"], results):
                # H2 + one meaning of success: "done" needs a real test that
                # ran and passed on the final change, plus reviewer approval
                # when the job has a review step. A model's claim is neither.
                status = "done"
            else:
                # Not verified: stay on the final step, lease released, so the
                # step can be completed again with a real test result.
                status, index = "queued", record["active_step"]
            self.db.execute(
                "UPDATE job_records SET results=?,tests=?,decisions=?,cost=?,active_step=?,"
                "status=?,lease_lane=NULL,lease_token=NULL,lease_until=NULL,updated=? WHERE id=?",
                (_encoded(results), _encoded(tests), _encoded(decisions), _encoded(total_cost),
                 index, status, now, job_id),
            )
            self._change_owner(job_id, None, "step_result", now=now)
            return True

    @staticmethod
    def _help_answer(answer):
        if not isinstance(answer, dict) or set(answer) - {"status", "reason", "passed"}:
            raise ValueError("help answer must contain safe status metadata only")
        if ("status" in answer and (not isinstance(answer["status"], str)
                                    or len(answer["status"]) > 40)
                or "reason" in answer and (not isinstance(answer["reason"], str)
                                           or len(answer["reason"]) > 512)
                or "passed" in answer and type(answer["passed"]) is not bool):
            raise ValueError("invalid help answer metadata")
        return answer

    def request_help(self, job_id, lease_token, *, stuck_on, kind, step=None):
        """Record a help request from the lane holding the job's lease.

        The router picks the helper with the same eligibility rules as a step
        assignment, excluding the requesting lane. The first assignment is
        kept: the job's lane, step lanes and lease never change here. After
        MAX_HELPERS_PER_JOB helpers the request is recorded with no helper
        and status "fallback", so the caller follows the normal fallback.
        """
        if kind not in HELP_KINDS:
            raise ValueError("unknown help kind")
        if not isinstance(stuck_on, str) or not stuck_on or len(stuck_on) > 512:
            raise ValueError("stuck_on must be a bounded nonempty string")
        now = time.time()
        with self._lock, self.db:
            record = self._row(job_id)
            if (record is None or record["lease_until"] is None
                    or record["lease_until"] <= now):
                return False
            stored_token = self.db.execute(
                "SELECT lease_token FROM job_records WHERE id=?", (job_id,)
            ).fetchone()[0]
            if not stored_token or not isinstance(lease_token, str) or not hmac.compare_digest(
                    stored_token, lease_token):
                return False
            if record["job"].get("privacy") != "public":
                raise PermissionError("only public jobs can request help")
            index = record["active_step"]
            if index >= len(record["steps"]):
                return False
            step_name = record["steps"][index]["name"]
            if step is not None and step != step_name:
                raise ValueError("help must name the active step")
            requester = record["lease_lane"]
            events = record["help_events"]
            used = sum(1 for event in events if event.get("helper"))
            event = {
                "id": uuid.uuid4().hex, "step": index, "step_name": step_name,
                "lane": requester, "kind": kind, "stuck_on": stuck_on,
                "helper": None, "status": "fallback", "answer": None, "at": now,
            }
            if used < MAX_HELPERS_PER_JOB:
                try:
                    helper = self._lane(
                        record["job"], step_name, "router picks", record["legal"],
                        source_lane=requester, exclude={requester},
                    )
                except (PermissionError, ValueError):
                    helper = None
                if helper is not None:
                    event["helper"] = helper
                    event["status"] = "open"
            events.append(event)
            self.db.execute(
                "UPDATE job_records SET help_events=?,updated=? WHERE id=?",
                (_encoded(events), now, job_id),
            )
            # Rule 2: a `second_attempt` helper takes over the attempt, so
            # it counts as a hand-off (unlike review / capability help,
            # where the holder keeps the job). At the cap the job stalls.
            if kind == "second_attempt" and event["helper"] is not None:
                info = self._record_handoff(
                    job_id, kind="help_takeover", from_lane=requester,
                    to_lane=event["helper"], now=now,
                )
                if info is not None and info["at_cap"]:
                    self._mark_stalled(job_id, now=now)
            return dict(event)

    def answer_help(self, job_id, help_id, lane, answer):
        """Attach the assigned helper's answer to the same record."""
        answer = self._help_answer(answer)
        if not isinstance(lane, str) or not lane:
            raise ValueError("helper lane is required")
        now = time.time()
        with self._lock, self.db:
            record = self._row(job_id)
            if record is None:
                return False
            events = record["help_events"]
            for event in events:
                if event.get("id") != help_id:
                    continue
                if event.get("status") != "open" or event.get("helper") != lane:
                    return False
                event["status"] = "answered"
                event["answer"] = answer
                event["answered_at"] = now
                # B30 part `notes`: answering finishes the helper's part,
                # so it is released from the job at the same moment.
                event["helper_released"] = True
                event["released_at"] = now
                event["released_by"] = lane
                self.db.execute(
                    "UPDATE job_records SET help_events=?,updated=? WHERE id=?",
                    (_encoded(events), now, job_id),
                )
                return True
            return False

    def help_requests(self, *, open_only=True):
        """Flattened help events across public jobs, for the panel Queue."""
        with self._lock:
            result = []
            for record in self.list():
                if record["job"].get("privacy") != "public":
                    continue
                for event in record["help_events"]:
                    if open_only and event.get("status") != "open":
                        continue
                    result.append({"job_id": record["job"]["id"], **event})
            return result

    # --- B30 part `notes`: shared notes board + helper release ---------

    @staticmethod
    def _active_notes(record):
        """The notes the next lane gets: active ones only, in post order.

        Superseded or wrong notes stay on the record's full ``notes``
        history but are left out of every handed-on context.
        """
        return [
            {
                "id": note["id"], "lane": note["lane"], "text": note["text"],
                "at": note["at"],
            }
            for note in record["notes"] if note.get("status") == "active"
        ]

    def add_note(self, job_id, lane, text):
        """Post a note on the job's shared board. Returns the note, or
        False when the job does not exist."""
        if not isinstance(lane, str) or not lane:
            raise ValueError("note lane is required")
        if (not isinstance(text, str) or not text.strip()
                or len(text) > 1024):
            raise ValueError("note text must be a bounded nonempty string")
        now = time.time()
        with self._lock, self.db:
            record = self._row(job_id)
            if record is None:
                return False
            note = {
                "id": uuid.uuid4().hex, "lane": lane, "text": text,
                "at": now, "status": "active",
                "superseded_by": None, "supersede_reason": None,
                "superseded_at": None,
            }
            notes = record["notes"]
            notes.append(note)
            self.db.execute(
                "UPDATE job_records SET notes=?,updated=? WHERE id=?",
                (_encoded(notes), now, job_id),
            )
            return dict(note)

    def supersede_note(self, job_id, note_id, *, lane, reason, wrong=False):
        """Mark an earlier note superseded (or wrong, with ``wrong=True``).

        ``reason`` is one line: a bounded nonempty string with no newline.
        The note stays in the record's history with its status, who marked
        it and why; it is only removed from the context later lanes get.
        Returns True when a note was marked, False otherwise (unknown job
        or note, or the note was already marked).
        """
        if not isinstance(lane, str) or not lane:
            raise ValueError("marking lane is required")
        if (not isinstance(reason, str) or not reason.strip()
                or "\n" in reason or "\r" in reason or len(reason) > 256):
            raise ValueError("supersede reason must be one bounded line")
        if type(wrong) is not bool:
            raise ValueError("wrong must be a bool")
        now = time.time()
        with self._lock, self.db:
            record = self._row(job_id)
            if record is None:
                return False
            notes = record["notes"]
            for note in notes:
                if note.get("id") != note_id:
                    continue
                if note.get("status") != "active":
                    return False
                note["status"] = "wrong" if wrong else "superseded"
                note["superseded_by"] = lane
                note["supersede_reason"] = reason
                note["superseded_at"] = now
                self.db.execute(
                    "UPDATE job_records SET notes=?,updated=? WHERE id=?",
                    (_encoded(notes), now, job_id),
                )
                return True
            return False

    def notes(self, job_id, *, include_superseded=False):
        """The job's notes: active only by default; with
        ``include_superseded=True`` the full history, marked notes
        included with their status and reason."""
        with self._lock:
            record = self._row(job_id)
            if record is None:
                return []
            if include_superseded:
                return [dict(note) for note in record["notes"]]
            return self._active_notes(record)

    def active_helpers(self, job_id):
        """Lanes currently helping on the job (an open help assignment).

        A helper leaves this list when it answers (see ``answer_help``)
        or is released (see ``release_helper``); from then on it holds
        no part of the job and receives none of the job's context.
        """
        with self._lock:
            record = self._row(job_id)
            if record is None:
                return []
            return [
                event["helper"] for event in record["help_events"]
                if event.get("status") == "open" and event.get("helper")
            ]

    def is_helper(self, job_id, lane):
        return lane in self.active_helpers(job_id)

    def release_helper(self, job_id, help_id, lane):
        """Release a helper whose part is finished, without an answer.

        Only the assigned helper can release itself, and only while its
        assignment is still open. The event stays in the history with
        status ``"released"``; the helper no longer counts as active,
        holds no lease (helpers never hold the job's lease) and gets
        none of the job's context. Returns True when released.
        """
        if not isinstance(lane, str) or not lane:
            raise ValueError("helper lane is required")
        now = time.time()
        with self._lock, self.db:
            record = self._row(job_id)
            if record is None:
                return False
            events = record["help_events"]
            for event in events:
                if event.get("id") != help_id:
                    continue
                if event.get("status") != "open" or event.get("helper") != lane:
                    return False
                event["status"] = "released"
                event["helper_released"] = True
                event["released_at"] = now
                event["released_by"] = lane
                self.db.execute(
                    "UPDATE job_records SET help_events=?,updated=? WHERE id=?",
                    (_encoded(events), now, job_id),
                )
                return True
            return False

    def record_live_lanes(self, live):
        if not isinstance(live, dict):
            raise ValueError("live registry must be an object")
        value = _encoded(live)
        with self._lock, self.db:
            self.db.execute(
                "CREATE TABLE IF NOT EXISTS live_lanes (id INTEGER PRIMARY KEY CHECK(id=1), "
                "registry TEXT NOT NULL)"
            )
            self.db.execute("INSERT OR REPLACE INTO live_lanes VALUES (1,?)", (value,))
        return live

    def update(self, job_id, *, status=None, lane=None, result=None, decision=None, cost=None):
        with self._lock, self.db:
            record = self._row(job_id)
            if record is None:
                return False
            results = record["results"]
            decisions = record["decisions"]
            total_cost = record["cost"]
            if result is not None:
                results.append({"result": result, "at": time.time()})
            if decision is not None:
                decisions.append(decision)
            if cost is not None:
                if not isinstance(cost, dict) or any(
                    not isinstance(key, str) or not isinstance(value, (int, float))
                    or isinstance(value, bool) or value < 0 for key, value in cost.items()
                ):
                    raise ValueError("cost must contain nonnegative numeric values")
                for key, value in cost.items():
                    total_cost[key] = total_cost.get(key, 0) + value
            self.db.execute(
                "UPDATE job_records SET status=COALESCE(?,status),lane=COALESCE(?,lane),"
                "results=?,decisions=?,cost=?,updated=? WHERE id=?",
                (status, lane, _encoded(results), _encoded(decisions),
                 _encoded(total_cost), time.time(), job_id),
            )
            return True

    def public_context(self, job_id):
        record = self.get(job_id)
        if record is None:
            raise KeyError(job_id)
        if record["job"].get("privacy") != "public":
            raise PermissionError("only public jobs can share workspace context")
        return {
            "id": job_id,
            "brief": record["context"].get("brief", ""),
            "decisions": record["decisions"],
            "files_touched": record["context"].get("files_touched", []),
            "last_test_result": record["context"].get("last_test_result"),
            "next_step": record["context"].get(
                "next_step",
                record["steps"][record["active_step"]]["name"]
                if record["active_step"] < len(record["steps"]) else None,
            ),
            "notes": self._active_notes(record),
            "updated": record["updated"],
        }

    def live_lanes(self):
        with self._lock:
            try:
                row = self.db.execute("SELECT registry FROM live_lanes WHERE id=1").fetchone()
            except sqlite3.OperationalError:
                return {}
            return json.loads(row[0]) if row else {}

    @staticmethod
    def _queue_lane(job):
        resources = job.get("required_resources")
        if isinstance(resources, list) and len(resources) == 1:
            resource = resources[0]
            if resource in {"local", "github", "phone"}:
                return resource
            if resource == "browser":
                return "local"
        if (job.get("origin") == "github"
                and str(job.get("target", "")).lower() in {"qwen", "qwen4", "qwen-4"}):
            return "phone"
        if job.get("origin") == "github" or job.get("target") == "github":
            return "github"
        target = str(job.get("target", "generic")).lower()
        return "phone" if target != "generic" else "local"

    def configure_lane_caps(self, lane_caps=None):
        caps = {"local": 1, "github": 1, "phone": 1, **(lane_caps or {})}
        if any(not isinstance(name, str) or not name or type(value) is not int or value <= 0
               for name, value in caps.items()):
            raise ValueError("lane caps must map names to positive integers")
        with self._lock, self.db:
            row = self.db.execute(
                "SELECT lane_caps FROM job_queue_settings WHERE id=1"
            ).fetchone()
            if row is None:
                encoded = _encoded(caps)
                self.db.execute(
                    "INSERT INTO job_queue_settings VALUES (1,?)", (encoded,)
                )
            elif lane_caps is None:
                return json.loads(row[0])
            elif row[0] != _encoded(caps):
                raise ValueError("lane caps cannot change on a shared job store")
        return caps

    def _queue_event(self, job_id, state, now=None):
        self.db.execute(
            "INSERT INTO job_queue_events(job_id,state,at) VALUES(?,?,?)",
            (job_id, state, time.time() if now is None else now),
        )

    def enqueue(self, job, lane=None, *, eta_seconds_per_job=45.0):
        canonical = CanonicalQueueView._canonical_job(job)
        queue_lane = self._queue_lane(canonical) if lane is None else lane
        caps = self.configure_lane_caps()
        if queue_lane not in caps:
            raise ValueError("a configured lane is required")
        existing = self.get(canonical["id"])
        self.create(canonical)
        with self._lock, self.db:
            record = self._row(canonical["id"])
            if record["status"] == "queued":
                if record["lane"] is None:
                    self.db.execute(
                        "UPDATE job_records SET lane=? WHERE id=?",
                        (queue_lane, canonical["id"]),
                    )
                if existing is None:
                    self._queue_event(canonical["id"], "queued")
                ticket = self._queue_ticket(canonical["id"], eta_seconds_per_job)
                return ticket
            return self._queue_ticket(canonical["id"], eta_seconds_per_job)

    def _queue_ticket(self, job_id, eta):
        rows = self.db.execute(
            "SELECT id,created FROM job_records WHERE status='queued' ORDER BY created,id"
        ).fetchall()
        for position, (candidate, created) in enumerate(rows, 1):
            if candidate == job_id:
                return {"id": job_id, "position": position,
                        "eta_seconds": round(position * eta, 1), "queued_at": created}
        return {"id": job_id, "position": 0, "eta_seconds": 0}

    def ticket(self, job_id, eta_seconds_per_job=45.0):
        with self._lock:
            return self._queue_ticket(job_id, eta_seconds_per_job)

    def depth(self):
        with self._lock:
            return self.db.execute(
                "SELECT COUNT(*) FROM job_records WHERE status='queued'"
            ).fetchone()[0]

    def contains(self, job_id):
        with self._lock:
            return self.db.execute(
                "SELECT 1 FROM job_records WHERE id=? AND status='queued'", (job_id,)
            ).fetchone() is not None

    def factory_claim(self, lease_seconds=60.0, eligible=None, lane=None, lane_caps=None):
        if (not isinstance(lease_seconds, (int, float)) or isinstance(lease_seconds, bool)
                or not math.isfinite(lease_seconds) or lease_seconds <= 0):
            raise ValueError("lease duration must be positive")
        now = time.time()
        caps = self.configure_lane_caps(lane_caps)
        with self._lock, self.db:
            expired = [row[0] for row in self.db.execute(
                "SELECT id FROM job_records WHERE status='running' "
                "AND lease_until<=?", (now,),
            )]
            self.db.execute(
                "UPDATE job_records SET status='queued',lease_lane=NULL,lease_token=NULL,"
                "lease_until=NULL WHERE status='running' AND lease_until<=?",
                (now,),
            )
            for expired_id in expired:
                self._change_owner(expired_id, None, "lease_expired", now=now)
            active = {}
            for name, count in self.db.execute(
                "SELECT lease_lane,COUNT(*) FROM job_records "
                "WHERE lease_token IS NOT NULL AND lease_until>? GROUP BY lease_lane",
                (now,),
            ):
                active[name] = count
            rows = self.db.execute(
                "SELECT id FROM job_records WHERE status='queued' ORDER BY created,id"
            ).fetchall()
            for (job_id,) in rows:
                record = self._row(job_id)
                if record["job"].get("version") == "adapter/1":
                    continue
                if record["active_step"] > 0:
                    continue
                queue_lane = self._queue_lane(record["job"])
                if (lane is not None and lane != queue_lane) or (
                    active.get(queue_lane, 0) >= caps.get(queue_lane, 0)
                ):
                    continue
                if eligible is not None and not eligible(record["job"]):
                    continue
                token = uuid.uuid4().hex
                expires = now + lease_seconds
                self.db.execute(
                    "UPDATE job_records SET status='running',lane=?,lease_lane=?,"
                    "lease_token=?,lease_until=?,updated=? WHERE id=?",
                    (queue_lane, queue_lane, token, expires, now, job_id),
                )
                self._change_owner(job_id, queue_lane, "claimed", now=now, step=0)
                self._queue_event(job_id, "claimed", now)
                return {"job": record["job"], "lease_token": token,
                        "lease_until": expires, "lane": queue_lane,
                        "owner": queue_lane}
        return None

    def factory_renew(self, job_id, token, lease_seconds=60.0):
        if (not isinstance(lease_seconds, (int, float)) or isinstance(lease_seconds, bool)
                or not math.isfinite(lease_seconds) or lease_seconds <= 0):
            raise ValueError("lease duration must be positive")
        now = time.time()
        with self._lock, self.db:
            cursor = self.db.execute(
                "UPDATE job_records SET lease_until=?,updated=? WHERE id=? "
                "AND status='running' AND lease_token=? AND lease_until>?",
                (now + lease_seconds, now, job_id, token, now),
            )
            if cursor.rowcount:
                self._queue_event(job_id, "renewed", now)
            return cursor.rowcount == 1

    def factory_requeue(self, job_id, token, job=None):
        now = time.time()
        with self._lock, self.db:
            record = self._row(job_id)
            if record is None or record["lease_until"] is None or record["lease_until"] <= now:
                return False
            stored = self.db.execute(
                "SELECT lease_token FROM job_records WHERE id=?", (job_id,)
            ).fetchone()[0]
            if not stored or not isinstance(token, str) or not hmac.compare_digest(stored, token):
                return False
            if job is not None:
                canonical = CanonicalQueueView._canonical_job(job)
                if canonical.get("id") != job_id or self._queue_lane(canonical) != record["lease_lane"]:
                    raise ValueError("updated job must keep its identity and queue lane")
                self.db.execute(
                    "UPDATE job_records SET job=?,task_type=? WHERE id=?",
                    (_encoded(canonical), task_type(canonical), job_id)
                )
            self.db.execute(
                "UPDATE job_records SET status='queued',lease_lane=NULL,lease_token=NULL,"
                "lease_until=NULL,updated=? WHERE id=?", (now, job_id),
            )
            self._change_owner(job_id, None, "requeued", now=now)
            self._queue_event(job_id, "requeued", now)
            return True

    def factory_complete(self, job_id, token, result):
        encoded = _encoded(result)
        now = time.time()
        with self._lock, self.db:
            record = self._row(job_id)
            if record is None:
                return False
            completed = self.db.execute(
                "SELECT lease_token,result FROM job_queue_completions WHERE job_id=?",
                (job_id,),
            ).fetchone()
            if record["status"] in {"done", "failed"} and completed:
                return completed == (token, encoded)
            stored = self.db.execute(
                "SELECT lease_token FROM job_records WHERE id=?", (job_id,)
            ).fetchone()[0]
            if (not stored or not isinstance(token, str) or not hmac.compare_digest(stored, token)
                    or record["lease_until"] is None or record["lease_until"] <= now):
                return False
            results = record["results"]
            results.append({"step": "factory", "lane": record["lane"],
                            "result": json.loads(encoded), "at": now})
            tests = record["tests"]
            decisions = record["decisions"]
            if isinstance(result, dict):
                proof = result.get("proof")
                if isinstance(proof, dict):
                    step_tests = proof.get("steps")
                    if isinstance(step_tests, list):
                        tests.extend(step_tests)
                    if "checks" in proof:
                        tests.append(proof["checks"])
                decisions.append({
                    "status": result.get("status"),
                    "reason": result.get("reason"),
                })
            proof = result.get("proof") if isinstance(result, dict) else None
            if _result_failed(result) or (isinstance(proof, dict) and proof.get("ok") is False):
                state = "failed"
            elif not _verified_tests(tests):
                # H2/H4: no recorded passing test, no completion — whatever
                # the result text says (including "pull request not merged"
                # or "done"). Success is counted from recorded test results,
                # never from text matching. The job stays uncompleted so it
                # can be finished properly or requeued when the lease ends.
                return False
            else:
                state = "done"
            self.db.execute(
                "UPDATE job_records SET status=?,active_step=?,results=?,tests=?,decisions=?,lease_lane=NULL,"
                "lease_token=NULL,lease_until=NULL,updated=? WHERE id=?",
                (state, len(record["steps"]), _encoded(results), _encoded(tests),
                 _encoded(decisions), now, job_id),
            )
            self.db.execute(
                "INSERT OR REPLACE INTO job_queue_completions VALUES(?,?,?)",
                (job_id, token, encoded),
            )
            self._change_owner(job_id, None, "completed", now=now)
            self._queue_event(job_id, "completed", now)
            return True

    def requeue_expired(self):
        now = time.time()
        with self._lock, self.db:
            ids = [row[0] for row in self.db.execute(
                "SELECT id FROM job_records WHERE status='running' AND lease_until<=?", (now,)
            )]
            self.db.execute(
                "UPDATE job_records SET status='queued',lease_lane=NULL,lease_token=NULL,"
                "lease_until=NULL,updated=? WHERE status='running' AND lease_until<=?",
                (now, now),
            )
            for job_id in ids:
                self._change_owner(job_id, None, "lease_expired", now=now)
                self._queue_event(job_id, "expired", now)
            return len(ids)

    def pop(self, eligible=None):
        with self._lock, self.db:
            rows = self.db.execute(
                "SELECT id FROM job_records WHERE status='queued' ORDER BY created,id"
            ).fetchall()
            for (job_id,) in rows:
                record = self._row(job_id)
                if eligible is not None and not eligible(record["job"]):
                    continue
                self.db.execute(
                    "UPDATE job_records SET status='popped',updated=? WHERE id=?",
                    (time.time(), job_id),
                )
                self._queue_event(job_id, "popped")
                return record["job"]
        return None

    def queue_events(self, job_id):
        with self._lock:
            return [{"job": row[0], "state": row[1], "at": row[2]} for row in
                    self.db.execute(
                        "SELECT job_id,state,at FROM job_queue_events WHERE job_id=? "
                        "ORDER BY sequence", (job_id,)
                    )]

    def import_queue_events(self, job_id, events):
        if not isinstance(events, list):
            raise ValueError("queue events must be a list")
        with self._lock, self.db:
            existing = self.db.execute(
                "SELECT 1 FROM job_queue_events WHERE job_id=? LIMIT 1", (job_id,)
            ).fetchone()
            if existing:
                return False
            for event in events:
                if (not isinstance(event, dict) or event.get("job") != job_id
                        or not isinstance(event.get("state"), str)
                        or not isinstance(event.get("at"), (int, float))
                        or isinstance(event.get("at"), bool)
                        or not math.isfinite(event["at"])):
                    raise ValueError("invalid queue event")
                self.db.execute(
                    "INSERT INTO job_queue_events(job_id,state,at) VALUES(?,?,?)",
                    (job_id, event["state"], event["at"]),
                )
            return True


class _NullLedger:
    def append(self, **_):
        return None


class CanonicalQueueView:
    """Expose the canonical record store through the factory queue API."""

    def __init__(self, queue, records, lane_caps=None):
        self._eta = getattr(getattr(queue, "_queue", None), "_eta", 45.0)
        self._records = records
        self._records.configure_lane_caps(lane_caps)

    @staticmethod
    def _canonical_job(job):
        if not isinstance(job, dict) or not isinstance(job.get("id"), str) or not job["id"]:
            raise ValueError("job must have a nonempty string id")
        value = json.loads(_encoded(job))
        if value.get("privacy") is None:
            # H10: a job that declares itself legal never defaults to public.
            value["privacy"] = (
                "micah" if value.get("legal") is True
                else "public" if value.get("origin") == "github" else "unknown"
            )
        return value

    def enqueue(self, job, lane=None):
        return self._records.enqueue(
            self._canonical_job(job), lane, eta_seconds_per_job=self._eta,
        )

    def claim(self, lease_seconds=60.0, eligible=None, lane=None, lane_caps=None):
        return self._records.factory_claim(
            lease_seconds, eligible=eligible, lane=lane, lane_caps=lane_caps,
        )

    def renew(self, job_id, lease_token, lease_seconds=60.0):
        return self._records.factory_renew(job_id, lease_token, lease_seconds)

    def requeue(self, job_id, lease_token, job=None):
        return self._records.factory_requeue(job_id, lease_token, job)

    def complete(self, job_id, lease_token, result):
        return self._records.factory_complete(job_id, lease_token, result)

    def requeue_expired(self):
        return self._records.requeue_expired()

    def ticket(self, job_id):
        return self._records.ticket(job_id, self._eta)

    def depth(self):
        return self._records.depth()

    def contains(self, job_id):
        return self._records.contains(job_id)

    def pop(self, eligible=None):
        return self._records.pop(eligible)

    def get(self, job_id):
        record = self._records.get(job_id)
        if record is None:
            return None
        state = {
            "queued": "queued", "running": "leased", "done": "completed",
            "failed": "completed", "popped": "completed",
        }.get(record["status"], record["status"])
        result = record["results"][-1].get("result") if record["results"] else None
        return {"job": record["job"], "state": state,
                "lease_until": record["lease_until"], "result": result,
                "lane": record["lane"], "owner": record["owner"],
                "owner_history": record["owner_history"],
                "handoff_count": record["handoff_count"],
                "handoff_cap": record["handoff_cap"]}

    def events(self, job_id):
        return self._records.queue_events(job_id)

    def all(self):
        return [{
            "job": record["job"],
            "state": {
                "queued": "queued", "running": "leased", "done": "completed",
                "failed": "completed", "popped": "completed",
            }.get(record["status"], record["status"]),
            "result": record["results"][-1].get("result") if record["results"] else None,
            "lane": record["lane"],
            "owner": record["owner"],
            "handoff_count": record["handoff_count"],
            "handoff_cap": record["handoff_cap"],
        } for record in self._records.list()]
