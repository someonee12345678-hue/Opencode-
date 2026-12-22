"""Durable, fail-closed execution for validated Flow/1 graphs.

The runner stores only run metadata and controller job references. Flow
definitions and task payloads remain with the caller and are never copied into
the runner database.
"""

import fcntl
import hashlib
import json
import os
import re
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4, uuid5

_RUN_NAMESPACE = UUID("885bd27d-7699-4314-a1dd-48b5ff8c73dd")
_RUN_ID = re.compile(r"^[0-9a-fA-F-]{36}$")
_TERMINAL = frozenset({"completed", "failed", "stalled", "uncertain"})
_TRIGGER_NAMES = {
    "manual": "trigger_manual",
    "schedule": "trigger_schedule",
    "webhook": "trigger_webhook",
    "github_label": "trigger_github_label",
    "folder_drop": "trigger_folder_drop",
    "phone_state": "trigger_phone_state",
}
_NODE_KINDS = frozenset({
    *_TRIGGER_NAMES.values(), "lane_select", "task", "http_request", "check", "if",
    "fallback", "parallel", "join", "approval", "merge", "publish", "retry", "output",
})


def _stamp():
    return datetime.now(timezone.utc).isoformat()


def _digest(flow):
    encoded = json.dumps(
        flow, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _job_id(run_id, node_id):
    return str(uuid5(_RUN_NAMESPACE, f"{run_id}:{node_id}"))


class FlowRunner:
    """Run a Flow/1 graph using a persistent ``panel.controller.Controller``.

    ``state_dir`` must be a private directory outside the repository. If it is
    omitted, the controller's already-validated private state directory is
    used. ``start`` submits task nodes to the controller; it never runs an
    arbitrary executor. Approval is completed only through ``Controller.decide``.
    Non-manual starts require a trusted ``trigger_verifier(trigger, flow)``
    callback; trigger settings alone do not authenticate an event.
    """

    def __init__(self, state_dir, controller, *, approval_verifier=None,
                 trigger_verifier=None, stall_alert=None):
        self.controller = controller
        try:
            controller.db.execute("SELECT 1").fetchone()
        except Exception:
            raise ValueError("flow runner must share the controller's owner thread") from None
        if (approval_verifier is not None
                and approval_verifier is not getattr(controller, "approval_verifier", None)):
            raise ValueError("approval verification must be configured on the controller")
        self.trigger_verifier = trigger_verifier
        self.stall_alert = stall_alert
        self._mutex = threading.RLock()
        self._owner_thread = threading.get_ident()

        chosen_dir = state_dir if state_dir is not None else getattr(controller, "state_dir", None)
        if chosen_dir is None:
            raise ValueError("a private flow state directory is required")
        self.state_dir = Path(chosen_dir).expanduser().resolve()
        repository_root = Path(__file__).resolve().parent.parent
        if self.state_dir == repository_root or self.state_dir.is_relative_to(repository_root):
            raise ValueError("flow state must be outside the repository")
        self.state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.state_dir.stat().st_mode & 0o077:
            raise ValueError("flow state directory must be private")

        lock_path = self.state_dir / "flow_runner.lock"
        database_path = self.state_dir / "flow_runs.sqlite3"
        if lock_path.is_symlink() or database_path.is_symlink():
            raise ValueError("flow state files must not be symlinks")
        self._lock_file = lock_path.open("a", encoding="utf-8")
        os.chmod(lock_path, 0o600)
        self.db = sqlite3.connect(
            database_path, timeout=30, check_same_thread=False,
        )
        os.chmod(database_path, 0o600)
        self.db.execute("PRAGMA secure_delete=ON")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS flow_runs (
                run_id TEXT PRIMARY KEY,
                flow_id TEXT NOT NULL,
                flow_digest TEXT NOT NULL,
                status TEXT NOT NULL,
                current_node TEXT,
                previous_node TEXT,
                reason TEXT,
                created TEXT NOT NULL,
                updated TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS flow_nodes (
                run_id TEXT NOT NULL,
                node_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                state TEXT NOT NULL,
                output TEXT,
                reason TEXT,
                job_id TEXT,
                attempts INTEGER NOT NULL DEFAULT 0,
                updated TEXT NOT NULL,
                PRIMARY KEY (run_id, node_id)
            );
        """)
        node_columns = {row[1] for row in self.db.execute("PRAGMA table_info(flow_nodes)")}
        if "reason" not in node_columns:
            self.db.execute("ALTER TABLE flow_nodes ADD COLUMN reason TEXT")
        run_columns = {row[1] for row in self.db.execute("PRAGMA table_info(flow_runs)")}
        if "previous_node" not in run_columns:
            self.db.execute("ALTER TABLE flow_runs ADD COLUMN previous_node TEXT")
        self.db.commit()

    def close(self):
        with self._mutex:
            fcntl.flock(self._lock_file.fileno(), fcntl.LOCK_EX)
            self.db.close()
            fcntl.flock(self._lock_file.fileno(), fcntl.LOCK_UN)
            self._lock_file.close()

    def start(self, flow, *, run_id=None, trigger="manual"):
        """Start a flow or resume the same run idempotently.

        Non-manual trigger values are trusted only when passed by an
        authenticated API/trigger adapter; user-authored flow JSON cannot
        authenticate a trigger.
        """
        if not isinstance(trigger, str) or trigger not in _TRIGGER_NAMES:
            raise ValueError("unsupported flow trigger")
        digest = self._validate(flow)
        if run_id is None:
            run_id = str(uuid4())
        run_id = self._normalize_run_id(run_id)
        trigger_node = next(node for node in flow["nodes"] if node["kind"] in _TRIGGER_NAMES.values())
        if trigger_node["kind"] != _TRIGGER_NAMES[trigger]:
            raise ValueError("trigger does not match flow")
        if trigger != "manual":
            try:
                verified = (
                    self.trigger_verifier is not None
                    and self.trigger_verifier(trigger, flow) is True
                )
            except Exception:
                verified = False
            if not verified:
                raise PermissionError("trigger is not verified")
        self._assert_owner_thread()

        with self._locked():
            existing = self.db.execute(
                "SELECT flow_id,flow_digest FROM flow_runs WHERE run_id=?", (run_id,),
            ).fetchone()
            if existing is not None:
                if existing != (flow["id"], digest):
                    raise ValueError("run id already belongs to another flow")
            else:
                now = _stamp()
                with self.db:
                    self.db.execute(
                        "INSERT INTO flow_runs "
                        "(run_id,flow_id,flow_digest,status,current_node,created,updated) "
                        "VALUES(?,?,?,?,?,?,?)",
                        (run_id, flow["id"], digest, "running", trigger_node["id"], now, now),
                    )
            return self._drive(run_id, flow)

    def resume(self, run_id, flow=None):
        """Continue a run with its unchanged flow definition.

        Flow JSON is intentionally not stored by the runner. An active run
        resumed without its definition is marked uncertain rather than guessed.
        """
        run_id = self._normalize_run_id(run_id)
        self._assert_owner_thread()
        with self._locked():
            row = self.db.execute(
                "SELECT flow_id,flow_digest,status FROM flow_runs WHERE run_id=?", (run_id,),
            ).fetchone()
            if row is None:
                raise ValueError("unknown flow run")
            digest = self._validate(flow) if flow is not None else None
            if flow is not None and (flow["id"], digest) != row[:2]:
                if row[2] not in _TERMINAL:
                    self._set_run(run_id, "uncertain", reason="flow_changed")
                    self._alert(run_id, None, "flow_changed")
                    return self._get_run(run_id)
                raise ValueError("run id already belongs to another flow")
            if row[2] in _TERMINAL:
                return self._get_run(run_id)
            if flow is None:
                self._set_run(run_id, "uncertain", reason="flow_required_for_resume")
                self._alert(run_id, None, "flow_required_for_resume")
                return self._get_run(run_id)
            return self._drive(run_id, flow)

    def get_run(self, run_id):
        run_id = self._normalize_run_id(run_id)
        with self._locked():
            return self._get_run(run_id)

    def _get_run(self, run_id):
        row = self.db.execute(
            "SELECT run_id,flow_id,status,current_node,reason,created,updated "
            "FROM flow_runs WHERE run_id=?", (run_id,),
        ).fetchone()
        if row is None:
            return None
        nodes = [
            {
                "node_id": node_id,
                "kind": kind,
                "state": state,
                "output": output,
                "reason": reason,
                "job_id": job_id,
                "attempts": attempts,
            }
            for node_id, kind, state, output, reason, job_id, attempts in self.db.execute(
                "SELECT node_id,kind,state,output,reason,job_id,attempts FROM flow_nodes "
                "WHERE run_id=? ORDER BY rowid", (run_id,),
            )
        ]
        return {
            "run_id": row[0],
            "flow_id": row[1],
            "status": row[2],
            "node_id": row[3],
            "reason": row[4],
            "created": row[5],
            "updated": row[6],
            "nodes": nodes,
        }

    def list_runs(self, flow_id=None):
        with self._locked():
            if flow_id is None:
                rows = self.db.execute(
                    "SELECT run_id FROM flow_runs ORDER BY created DESC,run_id",
                ).fetchall()
            else:
                rows = self.db.execute(
                    "SELECT run_id FROM flow_runs WHERE flow_id=? ORDER BY created DESC,run_id",
                    (flow_id,),
                ).fetchall()
            return [self._get_run(row[0]) for row in rows]

    def _validate(self, flow):
        try:
            from panel.flows import validate_flow

            validate_flow(flow, lanes=getattr(self.controller, "lanes", None))
            if any(node.get("kind") not in _NODE_KINDS for node in flow["nodes"]):
                raise ValueError
            return _digest(flow)
        except Exception:
            raise ValueError("invalid flow") from None

    @staticmethod
    def _normalize_run_id(run_id):
        if not isinstance(run_id, str) or not _RUN_ID.fullmatch(run_id):
            raise ValueError("run id must be a UUID")
        try:
            return str(UUID(run_id))
        except ValueError:
            raise ValueError("run id must be a UUID") from None

    def _assert_owner_thread(self):
        if threading.get_ident() != self._owner_thread:
            raise RuntimeError("flow execution must run on the controller owner thread")

    class _Lock:
        def __init__(self, runner):
            self.runner = runner

        def __enter__(self):
            self.runner._mutex.acquire()
            try:
                fcntl.flock(self.runner._lock_file.fileno(), fcntl.LOCK_EX)
            except Exception:
                self.runner._mutex.release()
                raise
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            fcntl.flock(self.runner._lock_file.fileno(), fcntl.LOCK_UN)
            self.runner._mutex.release()

    def _locked(self):
        return self._Lock(self)

    def _drive(self, run_id, flow):
        nodes = {node["id"]: node for node in flow["nodes"]}
        outgoing = {}
        for connection in flow["connections"]:
            outgoing[(connection["source"], connection["output"])] = connection["target"]

        for _ in range(1024):
            run = self.db.execute(
                "SELECT status,current_node,previous_node FROM flow_runs WHERE run_id=?", (run_id,),
            ).fetchone()
            if run[0] in _TERMINAL:
                return self._get_run(run_id)
            node_id = run[1]
            if node_id is None:
                self._set_run(run_id, "completed")
                return self._get_run(run_id)

            node = nodes.get(node_id)
            if node is None:
                self._set_run(run_id, "uncertain", reason="flow_node_missing")
                self._alert(run_id, node_id, "flow_node_missing")
                return self._get_run(run_id)

            if node["kind"] == "output":
                self._mark_started(run_id, node)
                output = self._output_result(run_id, node, flow, run[2])
                status = self._sink_status(output)
                reason = self._previous_reason(run_id, run[2])
                self._transition(
                    run_id, node, output, None, final_status=status,
                    reason=reason if status in {"stalled", "uncertain"} else None,
                )
                if status == "stalled":
                    self._alert(run_id, node_id, reason or "flow_stalled")
                return self._get_run(run_id)
            output, pause_status, reason = self._evaluate(run_id, node, flow)
            if pause_status is not None:
                self._set_run(run_id, pause_status, node_id=node_id, reason=reason)
                if pause_status in {"stalled", "uncertain"}:
                    self._alert(run_id, node_id, reason or pause_status)
                return self._get_run(run_id)
            if output == "stalled":
                self._mark_output(run_id, node, output, reason=reason or "flow_stalled")
                self._set_run(run_id, "stalled", node_id=node_id, reason=reason or "flow_stalled")
                self._alert(run_id, node_id, reason or output)
                return self._get_run(run_id)

            target = outgoing.get((node_id, output))
            self._transition(run_id, node, output, target, reason=reason)
            if target is None:
                return self._get_run(run_id)

        self._set_run(run_id, "stalled", reason="step_limit")
        self._alert(run_id, None, "step_limit")
        return self._get_run(run_id)

    def _evaluate(self, run_id, node, flow):
        node_id = node["id"]
        kind = node["kind"]
        existing = self.db.execute(
            "SELECT state,output,job_id,attempts FROM flow_nodes "
            "WHERE run_id=? AND node_id=?", (run_id, node_id),
        ).fetchone()

        if existing and existing[1] is not None:
            if kind == "task":
                return self._poll_task(run_id, node, existing[2])
            if kind == "approval":
                return self._poll_approval(run_id, node, flow)
            if kind == "retry":
                return "exhausted", "uncertain", "retry_safety_unavailable"
            return existing[1], None, None

        if kind in _TRIGGER_NAMES.values():
            self._mark_started(run_id, node)
            return "triggered", None, None
        if kind == "task":
            return self._task(run_id, node, existing)
        if kind == "lane_select":
            self._mark_started(run_id, node)
            return self._lane_select(node)
        if kind == "http_request":
            self._mark_started(run_id, node)
            return "stalled", None, "http_executor_unavailable"
        if kind == "check":
            return self._check(run_id, node, flow)
        if kind == "if":
            if node["config"]["field"] == "passed":
                self._mark_started(run_id, node)
                return "false", "stalled", "trusted_check_result_unavailable"
            return self._if(run_id, node, flow)
        if kind == "fallback":
            return self._fallback(run_id, node, flow)
        if kind in {"parallel", "join"}:
            self._mark_started(run_id, node)
            return "stalled", "stalled", "parallel_execution_unimplemented"
        if kind == "approval":
            return self._poll_approval(run_id, node, flow)
        if kind == "retry":
            self._mark_started(run_id, node)
            return "exhausted", "uncertain", "retry_safety_unavailable"
        if kind in {"merge", "publish"}:
            self._mark_started(run_id, node)
            return "stalled", None, "effect_approval_binding_unavailable"
        self._mark_started(run_id, node)
        return "stalled", None, "node_kind_unimplemented"

    def _task(self, run_id, node, existing):
        config = node["config"]
        privacy = config.get("privacy", "public")
        payload = config["payload"]
        if privacy != "public":
            self._mark_output(run_id, node, "stalled", reason="private_payload_reference_required")
            return "stalled", None, "private_payload_reference_required"

        stable_job_id = _job_id(run_id, node["id"])
        if existing is not None and existing[0] in {"started", "waiting"}:
            jobs = self._controller_jobs()
            if jobs is None:
                return "stalled", "uncertain", "controller_state_unavailable"
            prior = next((job for job in jobs if job["id"] == stable_job_id), None)
            if prior is None:
                self._mark_output(run_id, node, "uncertain", reason="controller_job_missing")
                return "stalled", "uncertain", "controller_job_missing"
        self._mark_started(run_id, node, job_id=stable_job_id)
        jobs = self._controller_jobs()
        if jobs is None:
            return "stalled", "uncertain", "controller_state_unavailable"
        prior = next((job for job in jobs if job["id"] == stable_job_id), None)
        if prior is None:
            envelope = self._make_envelope(run_id, node)
            flow_id = self.db.execute(
                "SELECT flow_id FROM flow_runs WHERE run_id=?", (run_id,),
            ).fetchone()[0]
            try:
                self.controller.submit(envelope, requested_by=f"Flow {flow_id}")
            except Exception:
                jobs = self._controller_jobs()
                if jobs is None:
                    return "stalled", "uncertain", "controller_state_unavailable"
                prior = next((job for job in jobs if job["id"] == stable_job_id), None)
                if prior is None:
                    # A submit only registers a durable controller job; the stable
                    # idempotency key makes this safe to retry if no row exists.
                    try:
                        self.controller.submit(envelope, requested_by=f"Flow {flow_id}")
                    except Exception:
                        jobs = self._controller_jobs()
                        if jobs is None:
                            return "stalled", "uncertain", "controller_state_unavailable"
                        prior = next((job for job in jobs if job["id"] == stable_job_id), None)
                        if prior is None:
                            return "stalled", "uncertain", "controller_submit_uncertain"
            return self._poll_task(run_id, node, stable_job_id)
        return self._poll_task(run_id, node, stable_job_id)

    def _poll_task(self, run_id, node, job_id):
        if not job_id:
            self._mark_output(run_id, node, "stalled", reason="controller_job_missing")
            return "stalled", None, "controller_job_missing"
        jobs = self._controller_jobs()
        if jobs is None:
            self._mark_output(run_id, node, "uncertain", reason="controller_state_unavailable")
            return "stalled", "uncertain", "controller_state_unavailable"
        job = next((item for item in jobs if item["id"] == job_id), None)
        if job is None:
            self._mark_output(run_id, node, "uncertain", reason="controller_job_missing")
            return "stalled", "uncertain", "controller_job_missing"
        state = job["state"]
        if state in {"done"}:
            self._mark_output(run_id, node, "success")
            return "success", None, None
        if state == "denied":
            self._mark_output(run_id, node, "failed")
            return "failed", "failed", "approval_denied"
        if state == "failed":
            self._mark_output(run_id, node, "failed", reason="retry_safety_unavailable")
            return "failed", "uncertain", "retry_safety_unavailable"
        if state == "uncertain":
            self._mark_output(run_id, node, "uncertain", reason="controller_job_uncertain")
            return "stalled", "uncertain", "controller_job_uncertain"
        if state == "blocked":
            self._mark_output(run_id, node, "stalled", reason="controller_job_blocked")
            return "stalled", None, "controller_job_blocked"
        self._mark_waiting(run_id, node, job_id)
        if state == "approval":
            return None, "needs_approval", None
        if state in {"queued", "selected", "running", "manual"}:
            return None, "waiting", None
        self._mark_output(run_id, node, "stalled", reason="controller_job_state_unsupported")
        return "stalled", None, "controller_job_state_unsupported"

    def _lane_select(self, node):
        del node
        # Controller.run_queue has no per-job Flow policy argument and does not
        # pin a named lane. A local selection would falsely imply enforcement.
        return "stalled", None, "lane_selection_not_enforced"

    def _previous_output(self, run_id, node_id, flow):
        previous_node = self._previous_node_id(run_id, node_id, flow)
        if previous_node is None:
            return None
        row = self.db.execute(
            "SELECT output FROM flow_nodes WHERE run_id=? AND node_id=? AND output IS NOT NULL",
            (run_id, previous_node),
        ).fetchone()
        return row[0] if row else None

    def _previous_reason(self, run_id, previous_node):
        if previous_node is None:
            return None
        row = self.db.execute(
            "SELECT reason FROM flow_nodes WHERE run_id=? AND node_id=? AND reason IS NOT NULL",
            (run_id, previous_node),
        ).fetchone()
        return row[0] if row else None

    def _previous_node_id(self, run_id, node_id, flow):
        incoming = {
            edge["source"] for edge in flow["connections"] if edge["target"] == node_id
        }
        row = self.db.execute(
            "SELECT previous_node FROM flow_runs WHERE run_id=?", (run_id,),
        ).fetchone()
        previous = row[0] if row else None
        if previous in incoming:
            return previous
        return next(iter(incoming)) if len(incoming) == 1 else None

    def _check(self, run_id, node, flow):
        self._mark_started(run_id, node)
        # This node represents an independent checker/test/factory/critic gate.
        # Controller completion is not evidence that such a check ran.
        return "failed", "stalled", "trusted_checker_unavailable"

    def _if(self, run_id, node, flow):
        output = self._previous_output(run_id, node["id"], flow)
        if output is None:
            actual = None
        elif node["config"]["field"] == "status":
            actual = output
        else:
            actual = output in {"success", "selected", "approved", "triggered"}
        self._mark_started(run_id, node)
        return ("true" if actual == node["config"]["equals"] else "false"), None, None

    def _fallback(self, run_id, node, flow):
        output = self._previous_output(run_id, node["id"], flow)
        self._mark_started(run_id, node)
        if output in {"success", "selected", "approved", "triggered"}:
            return "primary", None, None
        return "stalled", "uncertain", "retry_safety_unavailable"

    def _output_result(self, run_id, node, flow, previous_node):
        del flow
        output = None
        if previous_node is not None:
            row = self.db.execute(
                "SELECT output FROM flow_nodes WHERE run_id=? AND node_id=?",
                (run_id, previous_node),
            ).fetchone()
            output = row[0] if row else None
        if output in {"stalled", "uncertain", "manual", "exhausted", "rejected"}:
            return "stalled" if output != "rejected" else "failed"
        if output in {"success", "approved", "triggered", "passed", "true", "primary"}:
            return "success"
        return "failed"

    def _poll_approval(self, run_id, node, flow):
        required = node["config"]["approval"]
        task_nodes = {item["id"]: item for item in flow["nodes"] if item["kind"] == "task"}
        task_id = self._previous_node_id(run_id, node["id"], flow)
        task_node = task_nodes.get(task_id)
        task_row = None
        if task_node and task_node["config"].get("approval", "none") == required:
            task_row = self.db.execute(
                "SELECT job_id FROM flow_nodes WHERE run_id=? AND node_id=?",
                (run_id, task_id),
            ).fetchone()
        task_job = task_row[0] if task_row else None
        if task_job is None:
            self._mark_output(run_id, node, "stalled", reason="verified_approval_job_required")
            return "stalled", None, "verified_approval_job_required"

        jobs = self._controller_jobs()
        if jobs is None:
            self._mark_output(run_id, node, "stalled", reason="controller_state_unavailable")
            return "stalled", "uncertain", "controller_state_unavailable"
        job = next((item for item in jobs if item["id"] == task_job), None)
        if job is None:
            self._mark_output(run_id, node, "stalled", reason="controller_job_missing")
            return "stalled", "uncertain", "controller_job_missing"
        approval_row = None
        try:
            approval_row = self.controller.db.execute(
                "SELECT approved,state FROM jobs WHERE id=?", (task_job,),
            ).fetchone()
        except Exception:
            pass
        if approval_row is None:
            self._mark_output(run_id, node, "stalled", reason="approval_state_unavailable")
            return "stalled", None, "approval_state_unavailable"
        approved, job_state = bool(approval_row[0]), approval_row[1]
        if job_state == "approval" and not approved:
            self._mark_waiting(run_id, node, task_job)
            return None, "needs_approval", None
        if approved and job_state in {"queued", "selected", "running", "manual", "done"}:
            # Controller.decide changes an approval-held job to queued only
            # after its configured verifier has accepted the proof.
            self._mark_output(run_id, node, "approved")
            return "approved", None, None
        if job_state in {"denied", "failed"}:
            self._mark_output(run_id, node, "rejected")
            return "rejected", None, None
        if job_state == "uncertain":
            self._mark_output(run_id, node, "stalled", reason="approval_state_uncertain")
            return "stalled", "uncertain", "approval_state_uncertain"
        self._mark_output(run_id, node, "stalled", reason="approval_not_verified")
        return "stalled", None, "approval_not_verified"

    def _make_envelope(self, run_id, node):
        config = node["config"]
        job_id = _job_id(run_id, node["id"])
        return {
            "version": "adapter/1",
            "id": job_id,
            "kind": config["kind"],
            "target": config.get("target", "any"),
            "privacy": config.get("privacy", "public"),
            "payload": config["payload"],
            "payload_ref": None,
            "priority": 0,
            "idempotency_key": job_id,
            "deadline": None,
            "approval": config.get("approval", "none"),
            "reply_to": "queue",
            "created": _stamp(),
        }

    def _controller_jobs(self):
        try:
            jobs = self.controller.jobs()
            return jobs if isinstance(jobs, list) else None
        except Exception:
            return None

    def _mark_started(self, run_id, node, job_id=None):
        with self.db:
            self.db.execute(
                "INSERT INTO flow_nodes (run_id,node_id,kind,state,job_id,updated) "
                "VALUES(?,?,?,'started',?,?) ON CONFLICT(run_id,node_id) DO UPDATE SET "
                "state='started',reason=NULL,"
                "job_id=COALESCE(excluded.job_id,flow_nodes.job_id),updated=excluded.updated",
                (run_id, node["id"], node["kind"], job_id, _stamp()),
            )

    def _mark_waiting(self, run_id, node, job_id):
        with self.db:
            self.db.execute(
                "INSERT INTO flow_nodes (run_id,node_id,kind,state,job_id,updated) "
                "VALUES(?,?,?,'waiting',?,?) ON CONFLICT(run_id,node_id) DO UPDATE SET "
                "state='waiting',reason=NULL,job_id=excluded.job_id,updated=excluded.updated",
                (run_id, node["id"], node["kind"], job_id, _stamp()),
            )

    def _mark_output(self, run_id, node, output, reason=None):
        with self.db:
            self.db.execute(
                "INSERT INTO flow_nodes (run_id,node_id,kind,state,output,reason,job_id,updated) "
                "VALUES(?,?,?,'done',?,?,?,?) ON CONFLICT(run_id,node_id) DO UPDATE SET "
                "state='done',output=excluded.output,reason=excluded.reason,"
                "job_id=COALESCE(excluded.job_id,flow_nodes.job_id),"
                "updated=excluded.updated",
                (run_id, node["id"], node["kind"], output, reason, None, _stamp()),
            )

    def _transition(self, run_id, node, output, target, *, final_status=None, reason=None):
        now = _stamp()
        if final_status is None:
            final_status = self._sink_status(output) if target is None else "running"
        with self.db:
            self.db.execute(
                "INSERT INTO flow_nodes (run_id,node_id,kind,state,output,reason,updated) "
                "VALUES(?,?,?,'done',?,?,?) ON CONFLICT(run_id,node_id) DO UPDATE SET "
                "state='done',output=excluded.output,reason=excluded.reason,updated=excluded.updated",
                (run_id, node["id"], node["kind"], output, reason, now),
            )
            self.db.execute(
                "UPDATE flow_runs SET status=?,current_node=?,previous_node=?,reason=?,updated=? "
                "WHERE run_id=?",
                (final_status, target if target is not None else node["id"], node["id"],
                 reason, now, run_id),
            )

    def _set_run(self, run_id, status, *, node_id=None, reason=None):
        with self.db:
            if node_id is None:
                self.db.execute(
                    "UPDATE flow_runs SET status=?,reason=?,updated=? WHERE run_id=?",
                    (status, reason, _stamp(), run_id),
                )
            else:
                self.db.execute(
                    "UPDATE flow_runs SET status=?,current_node=?,reason=?,updated=? WHERE run_id=?",
                    (status, node_id, reason, _stamp(), run_id),
                )

    @staticmethod
    def _sink_status(output):
        if output == "success":
            return "completed"
        if output in {"stalled"}:
            return "stalled"
        if output == "uncertain":
            return "uncertain"
        return "failed"

    def _alert(self, run_id, node_id, reason):
        event = {
            "type": "flow",
            "id": run_id,
            "job_id": None,
            "error": reason if reason in {
                "action_unimplemented", "approval_not_verified", "controller_job_uncertain",
                "controller_job_missing", "controller_job_blocked", "controller_state_unavailable",
                "controller_submit_uncertain", "flow_changed", "flow_required_for_resume",
                "lane_selection_not_enforced", "http_executor_unavailable",
                "parallel_execution_unimplemented", "trusted_checker_unavailable",
                "trusted_check_result_unavailable", "private_payload_reference_required",
                "effect_approval_binding_unavailable", "verified_approval_job_required",
                "approval_state_uncertain", "approval_state_unavailable", "step_limit",
            } else "flow_stalled",
        }
        del node_id
        try:
            if self.stall_alert is not None:
                self.stall_alert(event)
            elif callable(getattr(self.controller, "_notify_stalls", None)):
                self.controller._notify_stalls([event])
        except Exception:
            pass
