"""Local, durable orchestration around the offline panel router."""

import fcntl
import json
import os
import queue
import re
import signal
import sqlite3
import subprocess
import sys
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid5

from panel.envelope import PHONE_HEARTBEAT_FIELDS, validate, validate_phone_heartbeat_fields
from panel.critics import critic_author
from panel.ledger import Ledger
from panel.notify import StallNotifier
from panel.jobs import JobStore
from panel.register import LaneScoreStore, default_lane_score_path, load_register
from panel.router import GitHubIssueExecutor, Router
from panel.usage import GitHubUsage, owner_configured_lanes, structured_allowance


HEARTBEAT_SECONDS = 30
SILENCE_SECONDS = 90
STALL_SECONDS = 24 * 60 * 60
RETENTION_DAYS = 30
DESTRUCTIVE = frozenset({"delete_profile", "delete_model"})
CONTROL_ACTIONS = DESTRUCTIVE | frozenset({
    "start_model", "stop_model", "restart_model", "pause_queue", "set_quiet_hours",
    "cap_context", "cap_threads", "switch_model_slot",
})
SAFE_LABEL = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")
_FLOW_REQUESTER = re.compile(r"Flow ([A-Za-z0-9][A-Za-z0-9_-]{0,63})\Z")
_UNKNOWN = "unknown — not recorded"


def _approval_requester(value, privacy):
    if privacy == "kid":
        return _UNKNOWN
    if value == "Panel API":
        return value
    if isinstance(value, str) and _FLOW_REQUESTER.fullmatch(value):
        return value
    return _UNKNOWN


def _approval_effect(kind, privacy, action, requester):
    if privacy == "kid":
        return "Run the approved job."
    if action in CONTROL_ACTIONS:
        return f"Run the {action} control action."
    if requester.startswith("Flow "):
        return "Run the approved flow task."
    return f"Run the approved {kind} job."


def _now():
    return datetime.now(timezone.utc)


def _stamp(value):
    if value.tzinfo is None:
        raise ValueError("time must include a timezone")
    return value.astimezone(timezone.utc).isoformat()


def _label(value):
    if not isinstance(value, str) or not SAFE_LABEL.fullmatch(value):
        raise ValueError("invalid telemetry label")
    return value


def send_heartbeats(collect, sign, send, stop):
    """Send immediately and every 30 seconds until the supplied event is set."""
    while not stop.is_set():
        heartbeat = dict(collect())
        if "signature" in heartbeat:
            raise ValueError("collector must not supply a signature")
        heartbeat["signature"] = sign(heartbeat)
        send(heartbeat)
        if stop.wait(HEARTBEAT_SECONDS):
            break


class ControllerService:
    """Own a controller/flow runner on one worker thread with sync dispatch."""

    def __init__(self, state_dir, *, flow_state_dir=None, notifier=None,
                 run_changed=None, stall_alert=None,
                 approval_verifier=None, maintenance_interval=HEARTBEAT_SECONDS,
                 routing=None, http_executor=None, check_executor=None,
                 effect_executor=None, trigger_verifier=None, trigger_executor=None):
        self.state_dir = state_dir
        self.flow_state_dir = flow_state_dir
        self.notifier = notifier
        self.run_changed = run_changed
        self.stall_alert = stall_alert
        self.approval_verifier = approval_verifier
        self.http_executor = http_executor
        self.check_executor = check_executor
        self.effect_executor = effect_executor
        self.trigger_verifier = trigger_verifier
        self.trigger_executor = trigger_executor
        self.maintenance_interval = maintenance_interval
        self.routing = dict(routing or {})
        self.alert_delivery_failures = 0
        self._requests = queue.Queue()
        self._ready = threading.Event()
        self._stopped = threading.Event()
        self._startup_error = None
        self.controller = None
        self.flow_runner = None
        self._thread = threading.Thread(target=self._serve, name="panel-controller-owner", daemon=True)
        self._thread.start()
        if not self._ready.wait(15):
            raise RuntimeError("controller service failed to start")
        if self._startup_error is not None:
            raise RuntimeError("controller service failed to start") from self._startup_error

    def _serve(self):
        controller = runner = None
        try:
            from panel.flow_runner import FlowRunner
            controller_options = dict(self.routing.pop("controller_options", {}))
            controller_options["status_path"] = Path(self.state_dir) / "status.md"
            if self.approval_verifier is not None:
                controller_options["approval_verifier"] = self.approval_verifier
            controller = Controller(
                self.state_dir,
                notifier=self.notifier,
                **controller_options,
            )
            runner = FlowRunner(
                None, controller, run_changed=self.run_changed,
                stall_alert=self.stall_alert,
                http_executor=self.http_executor,
                check_executor=self.check_executor,
                effect_executor=self.effect_executor,
                trigger_verifier=self.trigger_verifier,
                trigger_executor=self.trigger_executor,
            )
            self.controller = controller
            self.flow_runner = runner
            try:
                self._recover_reserved_runs(runner)
                controller.run_once(**self.routing)
                self._recover_reserved_runs(runner)
            except Exception:
                pass
            self._ready.set()
            next_maintenance = time.monotonic() + self.maintenance_interval
            while not self._stopped.is_set():
                try:
                    request = self._requests.get(timeout=0.25)
                except queue.Empty:
                    request = None
                if request is _SERVICE_STOP:
                    break
                if request is not None:
                    callback, completed, response = request
                    try:
                        response.append((True, callback()))
                    except BaseException as exc:
                        response.append((False, exc))
                    finally:
                        completed.set()
                now = time.monotonic()
                if now >= next_maintenance:
                    try:
                        self._recover_reserved_runs(runner)
                    except Exception:
                        pass
                    try:
                        controller.run_once(**self.routing)
                    except Exception:
                        pass
                    try:
                        self._recover_reserved_runs(runner)
                    except Exception:
                        pass
                    next_maintenance = now + self.maintenance_interval
        except BaseException as exc:
            self._startup_error = exc
            self._ready.set()
        finally:
            if runner is not None:
                try:
                    runner.close()
                except Exception:
                    pass
            if controller is not None:
                try:
                    controller.close()
                except Exception:
                    pass
            self._stopped.set()

    def _recover_reserved_runs(self, runner):
        from panel.flow_store import FlowStore

        try:
            store = FlowStore(self.flow_state_dir)
            reservations = store.reserved_runs()
        except Exception:
            self._recovery_alert("recovery")
            return
        for reservation in reservations:
            try:
                flow = reservation["flow"]
                run = runner.get_run(reservation["run_id"])
                if run is None:
                    runner.recover_reserved(
                        reservation["run_id"], flow, reservation["flow_digest"],
                    )
                elif run["status"] not in {"completed", "failed", "stalled", "uncertain"}:
                    runner.resume(reservation["run_id"], flow)
            except Exception:
                run_id = reservation.get("run_id")
                if not isinstance(run_id, str) or not re.fullmatch(
                    r"[0-9a-fA-F-]{36}", run_id,
                ):
                    run_id = "recovery"
                self._recovery_alert(run_id)

    def _recovery_alert(self, run_id):
        event = {
            "type": "flow", "id": run_id, "job_id": None,
            "error": "flow_recovery_unavailable",
        }
        try:
            if self.stall_alert is not None:
                self.stall_alert(event)
            elif self.controller.notifier is not None:
                self.controller._notify_stalls([event])
        except Exception:
            self.alert_delivery_failures += 1

    def dispatch(self, callback, *, timeout=30):
        """Synchronously run a callback on the controller/runner owner thread."""
        if not callable(callback) or self._stopped.is_set():
            raise RuntimeError("controller service is unavailable")
        completed = threading.Event()
        response = []
        self._requests.put((callback, completed, response))
        if not completed.wait(timeout):
            raise TimeoutError("controller dispatch timed out")
        succeeded, result = response[0]
        if not succeeded:
            raise result
        return result

    def approval_inbox(self):
        return self.dispatch(lambda: self.controller.approval_inbox())

    def decide_approval(self, job_id, *, approve, proof):
        def decide():
            result = self.controller.decide(job_id, approve=approve, proof=proof)
            self.controller.run_once(**self.routing)
            self._recover_reserved_runs(self.flow_runner)
            return result

        return self.dispatch(decide)

    def close(self):
        if self._stopped.is_set():
            return
        self._requests.put(_SERVICE_STOP)
        self._thread.join(timeout=15)
        if self._thread.is_alive():
            raise RuntimeError("controller service did not stop")


_SERVICE_STOP = object()


class Controller:
    """A single-controller local queue. Callbacks are trusted integration boundaries."""

    def __init__(self, state_dir, *, lanes=None, status_path=None,
                 heartbeat_verifier=None, approval_verifier=None, completion_verifier=None,
                 usage_sources=None, notifier=None, clock=_now, meters=None,
                 flow_job_classifier=None):
        self.state_dir = Path(state_dir).expanduser().resolve()
        if self.state_dir.is_relative_to(Path(__file__).resolve().parent.parent):
            raise ValueError("state directory must be outside the repository")
        self.state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.state_dir.stat().st_mode & 0o077:
            raise ValueError("state directory must be private")
        self.status_path = Path(status_path) if status_path else Path(__file__).with_name("status.md")
        self.clock = clock
        self.heartbeat_verifier = heartbeat_verifier
        self.approval_verifier = approval_verifier
        self.completion_verifier = completion_verifier
        self.flow_job_classifier = flow_job_classifier
        self.usage_sources = usage_sources or {}
        github = GitHubUsage(clock=clock)
        self.meters = meters if meters is not None else {
            "copilot-agent": github.copilot, "muse": github.muse,
        }
        self.notifier = notifier if notifier is not None else StallNotifier.from_environment()
        self._notified_stalls = set()
        self._panel_listeners = set()
        self.lanes = list(load_register() if lanes is None else lanes)
        self.lock = (self.state_dir / "controller.lock").open("a")
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.lock.close()
            raise RuntimeError("another controller owns this state directory") from None
        self.db = sqlite3.connect(self.state_dir / "controller.sqlite3")
        os.chmod(self.state_dir / "controller.sqlite3", 0o600)
        self.db.execute("PRAGMA secure_delete=ON")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, idempotency_key TEXT UNIQUE NOT NULL,
                envelope TEXT NOT NULL, state TEXT NOT NULL, lane TEXT,
                created TEXT NOT NULL, progress TEXT NOT NULL,
                approved INTEGER NOT NULL DEFAULT 0, result TEXT,
                requested_by TEXT, approval_effect TEXT,
                takeover_lane TEXT, handoff_note TEXT
            );
            CREATE TABLE IF NOT EXISTS nodes (
                id TEXT PRIMARY KEY, heartbeat TEXT NOT NULL, seen TEXT NOT NULL,
                progress TEXT NOT NULL, progress_version INTEGER NOT NULL,
                sequence INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS expected_nodes (
                id TEXT PRIMARY KEY, registered TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS flow_job_policy (
                job_id TEXT PRIMARY KEY,
                classification TEXT NOT NULL,
                declared_engine INTEGER NOT NULL DEFAULT 0,
                declared_job_legal INTEGER NOT NULL DEFAULT 0,
                requested_lane TEXT,
                retry_safe INTEGER NOT NULL DEFAULT 0
            );
        """)
        job_columns = {row[1] for row in self.db.execute("PRAGMA table_info(jobs)")}
        if "requested_by" not in job_columns:
            self.db.execute("ALTER TABLE jobs ADD COLUMN requested_by TEXT")
        if "approval_effect" not in job_columns:
            self.db.execute("ALTER TABLE jobs ADD COLUMN approval_effect TEXT")
        flow_policy_columns = {
            row[1] for row in self.db.execute("PRAGMA table_info(flow_job_policy)")
        }
        if "declared_engine" not in flow_policy_columns:
            self.db.execute(
                "ALTER TABLE flow_job_policy ADD COLUMN declared_engine "
                "INTEGER NOT NULL DEFAULT 0"
            )
        if "declared_job_legal" not in flow_policy_columns:
            self.db.execute(
                "ALTER TABLE flow_job_policy ADD COLUMN declared_job_legal "
                "INTEGER NOT NULL DEFAULT 0"
            )
        if "requested_lane" not in flow_policy_columns:
            self.db.execute(
                "ALTER TABLE flow_job_policy ADD COLUMN requested_lane TEXT"
            )
        if "retry_safe" not in flow_policy_columns:
            self.db.execute(
                "ALTER TABLE flow_job_policy ADD COLUMN retry_safe "
                "INTEGER NOT NULL DEFAULT 0"
            )
        columns = {row[1] for row in self.db.execute("PRAGMA table_info(jobs)")}
        for name in ("takeover_lane", "handoff_note"):
            if name not in columns:
                self.db.execute(f"ALTER TABLE jobs ADD COLUMN {name} TEXT")
        self.db.commit()
        self.job_store = JobStore(self.state_dir / "jobs.sqlite3")
        shared_path = os.environ.get("OPENCODE_JOBS_DB")
        self.shared_job_store = (
            JobStore(shared_path)
            if shared_path and Path(shared_path).expanduser().resolve()
            != (self.state_dir / "jobs.sqlite3").resolve()
            else None
        )
        self._migrate_job_records()
        self.score_store = LaneScoreStore(default_lane_score_path())
        self.router = Router(
            self.lanes,
            Ledger(self.state_dir / "routing.jsonl"),
            score_store=self.score_store,
        )
        # A crash while executing has an unknown outcome; never replay a write silently.
        with self.db:
            self.db.execute("UPDATE jobs SET state='uncertain' WHERE state='running'")
            self.db.execute("UPDATE jobs SET state='queued' WHERE state='selected'")

    def close(self):
        if self.shared_job_store is not None:
            self.shared_job_store.close()
        self.job_store.close()
        self.db.close()
        self.lock.close()

    def _migrate_job_records(self):
        rows = self.db.execute(
            "SELECT id,envelope,state,lane,result FROM jobs WHERE envelope!='{}'"
        ).fetchall()
        for job_id, encoded, state, lane, result in rows:
            job = json.loads(encoded)
            target = (
                self.shared_job_store
                if self.shared_job_store is not None and job.get("privacy") == "public"
                else self.job_store
            )
            existing = target.get(job_id)
            target.create(job)
            if existing is None:
                target.update(
                    job_id, status=state, lane=lane,
                    result={"reason": result} if result else None,
                )
            if target is self.shared_job_store:
                self.job_store.delete(job_id)

    def _sync_job(self, job_id, **changes):
        record = self.job_store.get(job_id)
        store = self.job_store
        if record is None and self.shared_job_store is not None:
            record = self.shared_job_store.get(job_id)
            store = self.shared_job_store
        if record is not None and store is self.job_store and self.shared_job_store is not None:
            if record["job"].get("privacy") == "public":
                self.shared_job_store.create(record["job"])
                self.shared_job_store.update(job_id, **changes)
                self.job_store.delete(job_id)
                return
        if record is not None:
            store.update(job_id, **changes)

    def submit(self, job, *, requested_by=None):
        return self._submit(job, requested_by=requested_by)

    def submit_flow_job(self, job, *, declared_engine=False, declared_job_legal=False,
                        requested_lane=None, requested_by=None):
        """Submit a flow task with a trusted, durable routing classification.

        The classification callback is an integration boundary, not a flow
        field. Without one, the local browser legal-text matcher classifies a
        clean scan as non-legal and any match/error as legal/unknown. Its
        result is reduced to an enum and stored without the task payload.
        """
        classification = "unknown"
        if self.flow_job_classifier is None:
            try:
                from factory.core.factory.adapters.browser_lane import BrowserFallbackLane
                result = (
                    "legal_content" if BrowserFallbackLane.refuses_legal(job)
                    else "non_legal"
                )
            except Exception:
                result = None
        else:
            try:
                result = self.flow_job_classifier(dict(job))
            except Exception:
                result = None
        if (isinstance(result, str)
                and result in {"non_legal", "legal_content", "legal_engine_build"}):
            classification = result
        if job.get("payload_ref") is not None:
            raise ValueError("flow payload references cannot be resolved")
        if classification == "legal_engine_build" and (
            job.get("kind") != "code" or job.get("privacy") != "public"
        ):
            classification = "unknown"
        if type(declared_engine) is not bool or type(declared_job_legal) is not bool:
            raise ValueError("invalid flow classification declaration")
        if (requested_lane is not None
                and (not isinstance(requested_lane, str) or not SAFE_LABEL.fullmatch(requested_lane))):
            raise ValueError("invalid flow lane selection")
        return self._submit(
            job,
            flow_policy=(
                classification, declared_engine, declared_job_legal, requested_lane,
            ),
            requested_by=requested_by,
        )

    def _submit(self, job, *, flow_policy=None, requested_by=None, preferred_lane=None):
        validate(job)
        author = critic_author(job)
        if author is not None and author not in self.router.by_name:
            raise ValueError("unknown critic author lane")
        # Private content remains on its node; only references and control metadata travel.
        private_fields = {"action", "author_lane", "subject"} if author else {"action"}
        if job["privacy"] != "public" and set(job["payload"]) - private_fields:
            raise ValueError("private jobs must use a payload reference")
        if author and job["privacy"] != "public" and not job["payload_ref"]:
            raise ValueError("private critic jobs require a payload reference")
        action = job["payload"].get("action")
        if action is not None and not isinstance(action, str):
            raise ValueError("invalid action")
        if job["kind"] == "control" and action not in CONTROL_ACTIONS:
            raise ValueError("control jobs require a known action")
        if action in DESTRUCTIVE and job["kind"] != "control":
            raise ValueError("destructive actions must be signed control jobs")
        hold = action in DESTRUCTIVE or job["approval"] != "none"
        requester = _approval_requester(requested_by, job["privacy"]) if hold else None
        effect = _approval_effect(job["kind"], job["privacy"], action, requester) if hold else None
        now = _stamp(self.clock())
        with self.db:
            try:
                self.db.execute(
                    "INSERT INTO jobs(id,idempotency_key,envelope,state,created,progress,"
                    "requested_by,approval_effect,takeover_lane) VALUES(?,?,?,?,?,?,?,?,?)",
                    (job["id"], job["idempotency_key"], json.dumps(job, allow_nan=False),
                     "approval" if hold else "queued", now, now, requester, effect, preferred_lane),
                )
                if flow_policy is not None:
                    self.db.execute(
                        "INSERT INTO flow_job_policy(job_id,classification,declared_engine,"
                        "declared_job_legal,requested_lane,retry_safe) VALUES(?,?,?,?,?,0)",
                        (job["id"], flow_policy[0], int(flow_policy[1]),
                         int(flow_policy[2]), flow_policy[3]),
                    )
            except sqlite3.IntegrityError as exc:
                raise ValueError("duplicate job or idempotency key") from exc
        target_store = (
            self.shared_job_store
            if self.shared_job_store is not None and job["privacy"] == "public"
            else self.job_store
        )
        try:
            target_store.create(job)
            target_store.update(job["id"], status="approval" if hold else "queued")
        except Exception:
            target_store.delete(job["id"])
            with self.db:
                self.db.execute("DELETE FROM jobs WHERE id=?", (job["id"],))
            raise
        self._panel_changed()
        return "approval" if hold else "queued"

    def approvals(self):
        return [row[0] for row in self.db.execute(
            "SELECT id FROM jobs WHERE state='approval' ORDER BY created, id"
        )]

    def approval_items(self):
        """Return approval metadata without exposing job payloads."""
        rows = self.db.execute(
            "SELECT id,envelope,created,requested_by,approval_effect "
            "FROM jobs WHERE state='approval' ORDER BY created,id"
        ).fetchall()
        return self.approval_items_from_rows(rows)

    @staticmethod
    def approval_items_from_rows(rows):
        """Normalize persisted approval rows for read-only API display."""
        items = []
        for job_id, encoded, created, requested_by, approval_effect in rows:
            try:
                envelope = json.loads(encoded)
                privacy = envelope["privacy"]
                payload = envelope.get("payload")
                action = payload.get("action") if isinstance(payload, dict) else None
                if privacy not in {"kid", "micah", "public"}:
                    continue
                requester = _approval_requester(requested_by, privacy)
                effect = _approval_effect(envelope["kind"], privacy, action, requester)
                if approval_effect != effect:
                    effect = _UNKNOWN
            except (TypeError, ValueError, KeyError, AttributeError):
                continue
            items.append({
                "id": job_id,
                "kind": envelope["kind"],
                "privacy": privacy,
                "status": "pending",
                "requested_at": created,
                "requested_by": requester,
                "approval_effect": effect,
                "approval_source": "controller",
            })
        return items

    def approval_inbox(self):
        items = []
        for job_id, encoded, created in self.db.execute(
            "SELECT id,envelope,created FROM jobs WHERE state='approval' ORDER BY created,id"
        ):
            try:
                job = json.loads(encoded)
                kind = job.get("kind")
                privacy = job.get("privacy")
                if kind not in {"chat", "code", "scrape", "health", "control", "report"}:
                    continue
                if privacy not in {"kid", "micah", "public"}:
                    continue
                items.append({
                    "id": job_id,
                    "kind": kind,
                    "privacy": privacy,
                    "status": "pending",
                    "requested_at": created,
                })
            except (TypeError, ValueError):
                continue
        return items

    def flow_job_retry_safe(self, job_id):
        row = self.db.execute(
            "SELECT retry_safe FROM flow_job_policy WHERE job_id=?", (job_id,),
        ).fetchone()
        return bool(row and row[0] == 1)

    def decide(self, job_id, *, approve, proof):
        if not isinstance(approve, bool):
            raise ValueError("approval decision must be boolean")
        if self.approval_verifier is None or self.approval_verifier(job_id, proof) is not True:
            raise PermissionError("owner approval not verified")
        with self.db:
            cursor = self.db.execute(
                "UPDATE jobs SET state=?, approved=?, progress=? WHERE id=? AND state='approval'",
                ("queued" if approve else "denied", int(approve), _stamp(self.clock()), job_id),
            )
        if cursor.rowcount != 1:
            raise ValueError("job is not awaiting approval")
        self._sync_job(job_id, status="queued" if approve else "denied",
                       decision={"approved": approve})
        self._panel_changed()

    def jobs(self):
        result = []
        for job_id, envelope, state, lane, progress in self.db.execute(
            "SELECT id,envelope,state,lane,progress FROM jobs ORDER BY created,id"
        ):
            job = json.loads(envelope)
            result.append({
                "id": job_id, "state": state, "lane": lane, "progress": progress,
                "parent_id": job.get("parent_id"), "kind": job["kind"],
                "privacy": job["privacy"],
            })
        if self.shared_job_store is not None:
            for item in result:
                record = self.shared_job_store.get(item["id"])
                if record is not None:
                    item["state"] = record["status"]
                    item["lane"] = record["lane"]
                    item["owner"] = record["owner"]
                    item["handoff_count"] = record["handoff_count"]
                    item["handoff_cap"] = record["handoff_cap"]
        return result

    def panel_jobs(self):
        """Return queue metadata for the panel without exposing envelopes or payloads."""
        states = {
            "approval": "waiting", "blocked": "stalled", "uncertain": "stalled",
            "denied": "failed", "manual": "waiting", "selected": "queued",
        }
        return [{
            "job_id": item["id"],
            "lane": item["lane"] or "unassigned",
            "owner": item.get("owner"),
            "privacy": item["privacy"],
            "status": states.get(item["state"], item["state"]),
            "queued_at": item["progress"],
            "parent_id": item["parent_id"],
            "kind": item["kind"],
        } for item in self.jobs()]

    def subscribe_panel(self, listener):
        self._panel_listeners.add(listener)
        return listener

    def unsubscribe_panel(self, listener):
        self._panel_listeners.discard(listener)

    def _panel_changed(self):
        for listener in tuple(getattr(self, "_panel_listeners", ())):
            try:
                listener()
            except Exception:
                pass

    def decision_feedback(self, decision_id, verdict, lane=None, reason=None):
        decision = next((row for row in self.router.ledger.decisions()
                         if row["decision_id"] == decision_id), None)
        if decision is None:
            raise LookupError("decision unavailable")
        if verdict not in ("agree", "disagree"):
            raise ValueError("invalid verdict")
        if reason is not None and (not isinstance(reason, str) or len(reason) > 240
                                   or not reason.isprintable()):
            raise ValueError("invalid reason")
        rerun = None
        if verdict == "disagree":
            lane = lane or decision["runner_up"]
            if not isinstance(lane, str) or lane not in self.router.by_name or not self.router.by_name[lane]["on"]:
                raise ValueError("choose an available lane")
            row = self.db.execute(
                "SELECT envelope,state FROM jobs WHERE id=?", (decision.get("reference"),)
            ).fetchone()
            if row is None or row[1] not in {"done", "blocked", "failed"}:
                raise ValueError("job cannot be safely rerun")
            original = json.loads(row[0])
            if original["privacy"] != "public" or original["kind"] == "control" or "sig" in original:
                raise ValueError("job cannot be safely rerun")
            if original["deadline"] is not None and datetime.fromisoformat(
                    original["deadline"].replace("Z", "+00:00")) <= self.clock():
                raise ValueError("job deadline has expired")
            if self.db.execute("SELECT 1 FROM flow_job_policy WHERE job_id=?",
                               (original["id"],)).fetchone() is not None:
                raise ValueError("flow jobs must be rerun from their flow")
            retry_id = str(uuid5(UUID(original["id"]), "decision-feedback"))
            rerun = {**original, "id": retry_id, "idempotency_key": retry_id,
                     "parent_id": original["id"], "created": _stamp(self.clock()),
                     "approval": "micah"}
        self.score_store.record_decision_feedback(
            decision_id, decision["reason_code"], verdict, lane, reason)
        if rerun is not None and not self.db.execute(
                "SELECT 1 FROM jobs WHERE id=?", (rerun["id"],)).fetchone():
            self._submit(rerun, requested_by="micah", preferred_lane=lane)
        return {"decision_id": decision_id, "verdict": verdict,
                "rerun_job_id": rerun["id"] if rerun is not None else None}

    def takeover(self, job_id, lane_name):
        """Atomically queue a stalled public job for a router-validated lane.

        A job that is still running can also be taken over: the request is
        recorded as a fence (takeover_lane/handoff_note) while the state
        stays 'running', and run_queue honours the fence when the current
        lane's run returns — that run's result is discarded and the job is
        re-queued for the new lane instead of being marked done.
        """
        row = self.db.execute(
            "SELECT envelope,state,approved FROM jobs WHERE id=?", (job_id,),
        ).fetchone()
        if row is None:
            return False
        encoded, state, approved = row
        job = json.loads(encoded)
        if (state not in {"blocked", "running"} or job["privacy"] != "public"
                or job["kind"] == "control" or not isinstance(lane_name, str)):
            return False
        lane = next((item for item in self.lanes if item["name"] == lane_name), None)
        if lane is None or lane.get("provider") == "deepseek":
            return False
        candidate_router = Router([lane], self.router.ledger, score_store=self.score_store,
                                  capability_roster=self.lanes)
        decision = candidate_router.route(
            job, legal=True, approved_by=job["approval"] if approved else None,
        )
        if decision.get("status") not in {"selected", "manual"}:
            return False
        if decision.get("lane") != lane_name:
            return False
        note = self._handoff_note(job_id)
        try:
            if len(json.dumps(job["payload"], ensure_ascii=False).encode("utf-8")) + len(
                    note.encode("utf-8")) + 32 > 64 * 1024:
                return False
        except (TypeError, UnicodeError):
            return False
        with self.db:
            if state == "running":
                # Fence only: run_queue discards the in-flight result and
                # re-queues the job for the new lane when the run returns.
                cursor = self.db.execute(
                    "UPDATE jobs SET takeover_lane=?,handoff_note=?,progress=? "
                    "WHERE id=? AND state='running'",
                    (lane_name, note, _stamp(self.clock()), job_id),
                )
            else:
                cursor = self.db.execute(
                    "UPDATE jobs SET state='queued',takeover_lane=?,handoff_note=?,progress=? "
                    "WHERE id=? AND state='blocked'",
                    (lane_name, note, _stamp(self.clock()), job_id),
                )
        if cursor.rowcount != 1:
            return False
        self._panel_changed()
        return True

    def _takeover_fence(self, job_id, takeover_lane_at_fetch):
        """Return the fence lane if a takeover was requested mid-run."""
        row = self.db.execute(
            "SELECT takeover_lane FROM jobs WHERE id=?", (job_id,),
        ).fetchone()
        if row is None:
            return None
        current = row[0]
        if current is not None and current != takeover_lane_at_fetch:
            return current
        return None

    def _apply_takeover_fence(self, job_id, fence_lane, job):
        """Discard the in-flight run and re-queue the job for its new lane."""
        with self.db:
            cursor = self.db.execute(
                "UPDATE jobs SET state='queued',lane=NULL,result=NULL,progress=? "
                "WHERE id=? AND state='running'",
                (_stamp(self.clock()), job_id),
            )
        if cursor.rowcount != 1:
            return False
        self.router.ledger.append(
            event="takeover_fenced", lane=fence_lane, kind=job["kind"],
            privacy=job["privacy"], error=None, next_action="requeue",
            reference=job_id,
        )
        self._panel_changed()
        return True

    def _handoff_note(self, job_id):
        path = self.router.ledger.path
        events = deque(maxlen=8)
        try:
            with path.open(encoding="utf-8") as source:
                for line in source:
                    try:
                        record = json.loads(line)
                    except (ValueError, json.JSONDecodeError):
                        continue
                    if record.get("reference") == job_id:
                        events.append(record)
        except OSError:
            return "Handoff: no prior routing events are available."
        safe = []
        for event in events:
            fields = [
                event.get("event"), event.get("lane"), event.get("kind"),
                event.get("error"), event.get("next"),
            ]
            safe.append(" / ".join(
                value for value in fields
                if isinstance(value, str) and SAFE_LABEL.fullmatch(value)
            ))
        return ("Handoff history (routing metadata only): " + "; ".join(safe))[:1000]

    @staticmethod
    def _stall_key(item):
        return item.get("type"), item.get("id"), item.get("job_id")

    def _notify_stalls(self, items):
        if self.notifier is None:
            return
        new_items = [item for item in items if self._stall_key(item) not in self._notified_stalls]
        if new_items:
            self.notifier(new_items)
            self._notified_stalls.update(self._stall_key(item) for item in new_items)

    def _clear_job_stall_notice(self, job_id):
        self._clear_stall_notices(
            lambda key: key[0] in {"lane", "phone_reconciliation"} and key[2] == job_id
        )

    def _clear_stall_notices(self, matches):
        cleared = [key for key in self._notified_stalls if matches(key)]
        self._notified_stalls.difference_update(cleared)
        notify_cleared = getattr(getattr(self, "notifier", None), "cleared", None)
        if notify_cleared is not None:
            for stall_type, item_id, job_id in cleared:
                item = {"type": stall_type, "id": item_id}
                if job_id is not None:
                    item["job_id"] = job_id
                notify_cleared(item)

    def finish(self, job_id, *, succeeded, proof):
        if not isinstance(succeeded, bool):
            raise ValueError("completion must be boolean")
        if self.completion_verifier is None or self.completion_verifier(job_id, proof) is not True:
            raise PermissionError("completion not verified")
        with self.db:
            cursor = self.db.execute(
                "UPDATE jobs SET state=?,progress=? WHERE id=? AND state IN "
                "('selected','manual','uncertain')",
                ("done" if succeeded else "failed", _stamp(self.clock()), job_id),
            )
        if cursor.rowcount != 1:
            raise ValueError("job is not awaiting completion")
        self._sync_job(job_id, status="done" if succeeded else "failed")
        self._clear_job_stall_notice(job_id)
        self._panel_changed()

    def progress(self, job_id, *, proof):
        if self.completion_verifier is None or self.completion_verifier(job_id, proof) is not True:
            raise PermissionError("progress not verified")
        with self.db:
            cursor = self.db.execute(
                "UPDATE jobs SET progress=? WHERE id=? AND state IN ('selected','manual')",
                (_stamp(self.clock()), job_id),
            )
        if cursor.rowcount != 1:
            raise ValueError("job is not awaiting completion")
        self._sync_job(job_id, status="running")
        self._clear_job_stall_notice(job_id)
        self._panel_changed()

    def run_queue(self, *, execute=None, allowance=None, verify_signature=None, legal=True,
                  reconcile=None, github_connection=None):
        github = GitHubIssueExecutor(github_connection) if github_connection is not None else None
        configured_lanes = owner_configured_lanes(
            self.lanes, self.state_dir / "owner-register.json")
        if allowance is None and execute is not None:
            def allowance(lane):
                return structured_allowance(lane, self.router.ledger, now=self.clock())

        rows = self.db.execute(
            "SELECT id,envelope,approved,lane,result,takeover_lane,handoff_note "
            "FROM jobs WHERE state IN ('queued','blocked') "
            "ORDER BY json_extract(envelope,'$.priority') DESC, created, id"
        ).fetchall()
        readings = {}

        def meter(name):
            if name not in readings and name in self.meters:
                try:
                    readings[name] = self.meters[name]().get("warning", "unknown")
                except Exception:
                    readings[name] = "unknown"
            return readings.get(name, "unknown")

        for job_id, encoded, approved, previous_lane, previous_reason, takeover_lane, handoff_note in rows:
            nodes = self.nodes()
            job = json.loads(encoded)
            if self.shared_job_store is not None and job["privacy"] == "public":
                record = self.shared_job_store.get(job_id)
                if record is not None:
                    with self.db:
                        self.db.execute(
                            "UPDATE jobs SET state=?,lane=?,progress=? WHERE id=?",
                            (record["status"], record["lane"], _stamp(self.clock()), job_id),
                        )
                continue
            policy_row = self.db.execute(
                "SELECT classification,declared_engine,declared_job_legal,requested_lane "
                "FROM flow_job_policy WHERE job_id=?",
                (job_id,),
            ).fetchone()
            job_legal = legal
            lanes = configured_lanes
            classification = policy_row[0] if policy_row else None
            if policy_row:
                # Flow policy is deliberately scoped to flow-created jobs.
                # Regular controller callers retain the trusted `legal`
                # argument passed to run_queue.
                engine_declared, job_legal_declared = bool(policy_row[1]), bool(policy_row[2])
                job_legal = classification != "non_legal" or job_legal_declared
                # Check actual prompt text at execution time, even if a flow's
                # trusted classifier marked it code-only. A positive match or
                # scanner failure can never be overridden.
                contains_legal_text = True
                try:
                    from factory.core.factory.adapters.browser_lane import BrowserFallbackLane
                    contains_legal_text = BrowserFallbackLane.refuses_legal(job)
                except Exception:
                    pass
                if classification == "non_legal":
                    job_legal = contains_legal_text or job_legal_declared
                elif classification == "legal_engine_build":
                    job_legal = contains_legal_text or job_legal_declared
                if classification == "legal_engine_build":
                    if job["kind"] == "code" and job["privacy"] == "public":
                        allowed = (
                            {"codex"} if job_legal or job_legal_declared
                            else {"codex", "qwen-paste"}
                        )
                        lanes = [lane for lane in configured_lanes if lane["name"] in allowed]
                    else:
                        job_legal = True
                        lanes = [lane for lane in configured_lanes if lane["name"] == "codex"]
                elif classification != "non_legal":
                    # Unknown and legal content are never promoted to a
                    # non-legal route by the caller's global setting.
                    job_legal = True
                if engine_declared and classification != "legal_engine_build":
                    lanes = [
                        lane for lane in lanes
                        if lane.get("provider") != "deepseek"
                        and lane["name"] != "qwen-paste"
                    ]
                if policy_row[3] is not None:
                    lanes = [lane for lane in lanes if lane["name"] == policy_row[3]]
            author = critic_author(job)
            available_lanes = [
                lane for lane in lanes
                if lane["target"] not in {"laptop", "phone"}
                or nodes.get(lane.get("node_id", lane["target"]), {}).get("status") in {"green", "amber"}
                or lane["name"] == author
            ]
            router = Router(
                available_lanes,
                self.router.ledger,
                score_store=self.score_store, capability_roster=configured_lanes,
            )
            with self.db:
                cursor = self.db.execute(
                    "UPDATE jobs SET state='running' WHERE id=? AND state IN ('queued','blocked')",
                    (job_id,),
                )
            if cursor.rowcount != 1:
                continue
            pinned = (previous_lane == "phone" or any(
                lane["name"] == previous_lane and lane.get("provider") == "phone-node"
                for lane in self.lanes
            ))
            try:
                safe_failure = False

                def tracked_execute(lane, envelope):
                    nonlocal safe_failure
                    result = execute(lane, envelope)
                    if isinstance(result, dict) and result.get("status") == "failed":
                        safe_failure = result.get("retry_safe") is True
                    return result

                reconciled = None
                if pinned:
                    reconciled = ({"status": "queued", "error": "bridge_reconciliation_unavailable"}
                                  if reconcile is None
                                  else reconcile(previous_lane, job))
                    if not isinstance(reconciled, dict):
                        raise ValueError("invalid reconciliation")
                    status = reconciled.get("status")
                    if status not in {"queued", "done", "failed", "uncertain"}:
                        raise ValueError("invalid reconciliation")
                    if status == "failed" and reconciled.get("retry_safe") is True:
                        available_lanes = [lane for lane in available_lanes
                                           if lane["name"] != previous_lane]
                        router = Router(available_lanes, self.router.ledger, score_store=self.score_store,
                                        capability_roster=configured_lanes)
                    else:
                        if status == "failed":
                            status = "uncertain"
                        result = {"status": status, "lane": previous_lane}
                        if status == "uncertain":
                            result["reason"] = "phone_reconciliation_uncertain"
                        elif (status == "queued"
                              and reconciled.get("error") == "bridge_reconciliation_unavailable"):
                            result["reason"] = "bridge_reconciliation_unavailable"
                if not pinned or (reconciled.get("status") == "failed"
                                  and reconciled.get("retry_safe") is True):
                    route_job = job
                    if handoff_note:
                        route_job = dict(job)
                        route_job["payload"] = dict(job["payload"])
                        route_job["payload"]["handoff_note"] = handoff_note
                    result = router.route(
                        route_job,
                        execute=tracked_execute if execute is not None else None,
                        allowance=allowance, legal=job_legal,
                        approved_by=job["approval"] if approved else None,
                        verify_signature=verify_signature, reconcile_failures=True, meter=meter,
                        preferred_lane=takeover_lane,
                        source_lane=previous_lane, github=github,
                    )
            except Exception:
                # A takeover requested mid-run fences even a failed run:
                # the job goes to its new lane, not to 'uncertain'.
                fence = self._takeover_fence(job_id, takeover_lane)
                if fence is not None and self._apply_takeover_fence(job_id, fence, job):
                    continue
                # The executor may have run before an error: require explicit reconciliation.
                if pinned:
                    result = {"status": "uncertain", "lane": previous_lane,
                              "reason": "phone_reconciliation_uncertain"}
                else:
                    with self.db:
                        self.db.execute("UPDATE jobs SET state='uncertain' WHERE id=?", (job_id,))
                    continue
            # Fenced live takeover: a takeover approved while this job was
            # running discards this run's result; the job resumes on the
            # new lane from its record on the next queue pass.
            fence = self._takeover_fence(job_id, takeover_lane)
            if fence is not None and self._apply_takeover_fence(job_id, fence, job):
                continue
            if (policy_row is not None and safe_failure and result.get("status") == "stalled"
                    and result.get("reason") == "no_capable_lane"):
                result = {"status": "failed", "reason": "retry_safe_failure"}
            status = result["status"]
            state = {"stalled": "blocked", "needs_approval": "approval"}.get(status, status)
            if status == "selected" and execute is None:
                state = "queued"
                selected_lane = result.get("lane")
                if selected_lane == "phone" or any(
                    lane["name"] == selected_lane and lane.get("provider") == "phone-node"
                    for lane in self.lanes
                ):
                    result["lane"] = None
            # Do not persist executor output; it may contain private content.
            with self.db:
                self.db.execute(
                    "UPDATE jobs SET state=?,lane=?,progress=CASE WHEN ? IN ('blocked','queued') "
                    "THEN progress ELSE ? END,result=?,"
                    "takeover_lane=CASE WHEN ?='blocked' THEN takeover_lane ELSE NULL END,"
                    "handoff_note=CASE WHEN ?='blocked' THEN handoff_note ELSE NULL END WHERE id=?",
                    (state, result.get("lane"), state, _stamp(self.clock()),
                     result.get("reason"), state, state, job_id),
                )
                if policy_row is not None:
                    self.db.execute(
                        "UPDATE flow_job_policy SET retry_safe=? WHERE job_id=?",
                        (int(safe_failure and status == "failed"), job_id),
                    )
            self._sync_job(
                job_id, status=state, lane=result.get("lane"),
                result={"reason": result.get("reason")} if result.get("reason") else None,
                decision={"status": status, "lane": result.get("lane")},
            )
            if status == "done" and job["kind"] == "scrape":
                self.router.ledger.append(
                    event="scrape_result", lane=result.get("lane"), kind="scrape",
                    privacy=job["privacy"], error=None, next_action="recorded",
                    reference=job_id,
                )
            reason = result.get("reason")
            if reason in {"phone_reconciliation_uncertain", "bridge_reconciliation_unavailable"}:
                if reason != previous_reason:
                    self._clear_job_stall_notice(job_id)
                    self.router.ledger.append(
                        event="phone_reconciliation", lane=previous_lane, kind=job["kind"],
                        privacy=job["privacy"], error=reason, next_action="reconcile",
                        reference=job_id,
                    )
                    self._notify_stalls([{"type": "phone_reconciliation", "id": previous_lane,
                                          "job_id": job_id, "error": reason}])
            elif status == "stalled":
                self._notify_stalls([{
                    "type": "lane",
                    "id": result.get("lane") or job_id,
                    "job_id": job_id,
                }])
            else:
                self._clear_job_stall_notice(job_id)
        self._panel_changed()

    def heartbeat(self, heartbeat):
        """Accept only a verified, monotonic heartbeat; receipt time determines freshness."""
        if self.heartbeat_verifier is None or self.heartbeat_verifier(heartbeat) is not True:
            raise PermissionError("heartbeat not verified")
        required = {"node_id", "model_id", "tier", "queue_depth", "current_job",
                    "power", "disk", "ram", "last_error", "allowance_state",
                    "sequence", "progress_version", "signature"}
        if (not isinstance(heartbeat, dict) or not required <= set(heartbeat)
                or set(heartbeat) - required - PHONE_HEARTBEAT_FIELDS):
            raise ValueError("invalid heartbeat fields")
        validate_phone_heartbeat_fields(heartbeat)
        if (not isinstance(heartbeat["signature"], str)
                or not 1 <= len(heartbeat["signature"]) <= 4096):
            raise ValueError("invalid heartbeat signature")
        for field in ("node_id", "model_id", "tier", "power", "disk", "ram",
                      "last_error", "allowance_state", "current_job"):
            if heartbeat[field] is not None:
                _label(heartbeat[field])
        _label(heartbeat["node_id"])
        for field in ("sequence", "progress_version", "queue_depth"):
            if type(heartbeat[field]) is not int or heartbeat[field] < 0:
                raise ValueError("invalid heartbeat counter")
        now = _stamp(self.clock())
        with self.db:
            previous = self.db.execute(
                "SELECT sequence,progress_version,progress FROM nodes WHERE id=?",
                (heartbeat["node_id"],),
            ).fetchone()
            if previous and (heartbeat["sequence"] <= previous[0]
                             or heartbeat["progress_version"] < previous[1]):
                raise ValueError("stale heartbeat")
            progress = now if previous is None or heartbeat["progress_version"] > previous[1] else previous[2]
            self.db.execute(
                "INSERT OR REPLACE INTO nodes VALUES(?,?,?,?,?,?)",
                (heartbeat["node_id"], json.dumps({key: value for key, value in heartbeat.items()
                                                   if key != "signature"}), now, progress,
                 heartbeat["progress_version"], heartbeat["sequence"]),
            )
        if previous is None or heartbeat["progress_version"] > previous[1]:
            self._clear_stall_notices(
                lambda key: key == ("node", heartbeat["node_id"], None)
            )
        self._panel_changed()

    def expect_node(self, node_id):
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO expected_nodes VALUES(?,?)",
                            (_label(node_id), _stamp(self.clock())))

    def nodes(self, expected=()):
        now = self.clock()
        nodes = {}
        for node_id, encoded, seen in self.db.execute("SELECT id,heartbeat,seen FROM nodes"):
            age = (now - datetime.fromisoformat(seen)).total_seconds()
            heartbeat = json.loads(encoded)
            status = "grey"
            if 0 <= age < SILENCE_SECONDS:
                status = "amber" if heartbeat["last_error"] is not None else "green"
            nodes[node_id] = {"heartbeat": heartbeat, "last_seen": seen, "status": status}
        for node_id in expected:
            nodes.setdefault(_label(node_id), {"heartbeat": None, "last_seen": None, "status": "grey"})
        for (node_id,) in self.db.execute("SELECT id FROM expected_nodes"):
            nodes.setdefault(node_id, {"heartbeat": None, "last_seen": None, "status": "grey"})
        return nodes

    def stalled(self):
        cutoff = _stamp(self.clock() - timedelta(seconds=STALL_SECONDS))
        jobs = [{"type": "lane", "id": lane or job_id, "job_id": job_id}
                for job_id, lane in self.db.execute(
                    "SELECT id,lane FROM jobs WHERE state IN "
                    "('queued','blocked','selected','manual','running','uncertain') AND progress<=?",
                    (cutoff,))]
        nodes = [{"type": "node", "id": node_id} for (node_id,) in self.db.execute(
            "SELECT id FROM nodes WHERE progress<=?", (cutoff,))]
        nodes.extend({"type": "node", "id": node_id} for (node_id,) in self.db.execute(
            "SELECT expected_nodes.id FROM expected_nodes LEFT JOIN nodes "
            "ON nodes.id=expected_nodes.id WHERE nodes.id IS NULL AND registered<=?", (cutoff,)))
        return jobs + nodes

    def write_usage(self):
        lines = ["# Lane usage", "", "| Lane | Used | Left |", "| --- | ---: | ---: |"]
        for lane in self.lanes:
            name = _label(lane["name"])
            used = left = "unknown"
            source = self.usage_sources.get(name)
            if source is not None:
                try:
                    reading = source()
                    if type(reading.get("used")) is int and reading["used"] >= 0:
                        used = str(reading["used"])
                    if type(reading.get("left")) is int and reading["left"] >= 0:
                        left = str(reading["left"])
                except Exception:
                    pass
            lines.append(f"| {name} | {used} | {left} |")
        self.status_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def prune(self):
        cutoff = _stamp(self.clock() - timedelta(days=RETENTION_DAYS))
        expired = [row[0] for row in self.db.execute(
            "SELECT id FROM jobs WHERE state IN ('done','denied','failed') "
            "AND progress<=? AND envelope!='{}'", (cutoff,),
        )]
        with self.db:
            self.db.execute(
                "UPDATE jobs SET envelope='{}',result=NULL WHERE state IN ('done','denied','failed') "
                "AND progress<=? AND envelope!='{}'", (cutoff,),
            )
        for job_id in expired:
            self.job_store.prune(job_id)
            if self.shared_job_store is not None:
                self.shared_job_store.prune(job_id)

    def run_once(self, **routing):
        self.run_queue(**routing)
        self.prune()
        self.write_usage()
        stalled = self.stalled()
        self._notify_stalls(stalled)
        flush = getattr(self.notifier, "flush", None)
        if flush is not None:
            flush()
        return stalled


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Run the local panel controller")
    parser.add_argument("--state-dir", required=True, help="private persistent directory outside the repository")
    parser.add_argument("--once", action="store_true", help="run one maintenance cycle")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.once and not args.worker:
        stop = threading.Event()
        child = None

        def terminate_worker():
            if child is not None and child.poll() is None:
                try:
                    child.terminate()
                except ProcessLookupError:
                    pass

        def shutdown(_signum, _frame):
            stop.set()
            terminate_worker()

        signal.signal(signal.SIGTERM, shutdown)
        signal.signal(signal.SIGINT, shutdown)
        while not stop.is_set():
            child = subprocess.Popen([sys.executable, "-m", "panel.controller", "--worker",
                                      "--state-dir", args.state_dir])
            if stop.is_set():
                terminate_worker()
            child.wait()
            if stop.wait(HEARTBEAT_SECONDS):
                break
    else:
        controller = Controller(args.state_dir)
        try:
            while True:
                controller.run_once()
                if args.once:
                    break
                time.sleep(HEARTBEAT_SECONDS)
        finally:
            controller.close()


if __name__ == "__main__":
    main()
