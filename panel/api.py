"""Local HTTP API for panel interfaces."""

import hashlib
import hmac
import io
import json
import math
import os
import queue
import re
import sqlite3
import stat
import threading
from collections import deque
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote_to_bytes, urlsplit
from uuid import UUID, uuid4

try:
    from factory.core.factory.control import controls_from_environment
except ModuleNotFoundError as exc:
    if exc.name != "factory.core":
        raise
    from factory.control import controls_from_environment
from panel.botlog import BotLogStore
from panel.control_api import ControlRouter, ControlStore
from panel.control_api_v11 import ControlRouterV11, ControlStoreV11
from panel.envelope import KINDS, PHONE_HEARTBEAT_FIELDS, validate_phone_heartbeat_fields
from panel.flow_store import FlowConflict, FlowNotFound, FlowStore, FlowStoreError
from panel.ledger import Ledger
from panel.controller import Controller
from panel.job_slips import JobSlips, make_error
from panel.jobs import JobStore
from panel.register import (
    LaneScoreStore,
    default_lane_score_path,
    load_register,
)
from panel.usage import GitHubUsage, LaneMeasurementUsage, owner_configured_lanes, write_owner_limit


_PRIVACY = {"kid", "micah", "public", "unknown"}
_STATUSES = {"queued", "running", "waiting", "done", "failed", "stalled"}
_MAX_BODY = 1024
_MAX_CONTROL_BODY = 8192
_MAX_SLIP_BODY = 131072  # 6,000 characters can take 12 bytes each in JSON
_MAX_CALLBACK_BODY = 1024 * 1024
_MAX_FLOW_BODY = 512 * 1024
_MAX_JOB_BODY = 64 * 1024
_FLOW_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
_FLOW_REQUESTER = re.compile(r"Flow [A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
_DAY = timedelta(days=1)


class _UntrustedLegalClassification(ValueError):
    pass


class _InvalidStoredFlow(Exception):
    pass


def _parse_time(value):
    if not isinstance(value, str):
        return None
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if result.tzinfo is None:
        return None
    return result.astimezone(timezone.utc)


def _utc_now():
    return datetime.now(timezone.utc)


def _text(value, field, *, nullable=False):
    if nullable and value is None:
        return None
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field} must be a non-empty string")
    return value


def _approval_effect(kind, target, privacy):
    if privacy == "kid":
        return "Effect details hidden for privacy."
    if kind == "lane_switch" and isinstance(target, dict):
        return "Enable the selected lane." if target.get("on") is True else "Disable the selected lane."
    if kind == "requeue" and isinstance(target, dict):
        return "Re-queue the failed job."
    if kind == "takeover" and isinstance(target, dict):
        lane = target.get("lane")
        if isinstance(lane, str) and lane:
            return f"Move the job to the {lane} lane."
    return "Effect details are not recorded."


def _approval_requester(value, privacy):
    if privacy == "kid":
        return "unknown — not recorded"
    if value == "Panel API":
        return value
    if isinstance(value, str) and _FLOW_REQUESTER.fullmatch(value):
        return value
    return "unknown — not recorded"


class PanelData:
    """Thread-safe, sanitized snapshots supplied by local panel components."""

    def __init__(self, *, lanes=None, nodes=(), jobs=(), approvals=(), usage=None, logs=(),
                 ledger_path=None, controller_state_dir=None, meters=None, controls=None,
                 score_store=None):
        self._lanes = lanes if lanes is not None else load_register()
        github = GitHubUsage()
        self._meters = meters if meters is not None else {
            "copilot-agent": github.copilot, "muse": github.muse,
        }
        state_dir = controller_state_dir or os.environ.get("PANEL_CONTROLLER_STATE_DIR")
        self._owner_register = Path(state_dir) / "owner-register.json" if state_dir else None
        self._controller_db = Path(state_dir) / "controller.sqlite3" if state_dir else None
        self._default_action_store = not bool(state_dir)
        self._idempotency_db = ((Path(state_dir) if state_dir
                                 else Path.home() / ".local" / "state" / "opencode-panel")
                                / "panel-actions.sqlite3")
        self._instance_id = str(uuid4())
        job_store_path = os.environ.get("OPENCODE_JOBS_DB")
        if job_store_path is None and state_dir:
            job_store_path = str(Path(state_dir) / "jobs.sqlite3")
        self._job_store = JobStore(job_store_path) if job_store_path else None
        self._job_slips = None
        configured_path = (ledger_path or os.environ.get("PANEL_LEDGER_PATH")
                           or (Path(state_dir) / "routing.jsonl" if state_dir else None))
        self._ledger_path = Path(configured_path) if configured_path else None
        try:
            self._score_store = (
                score_store if score_store is not None
                else LaneScoreStore(default_lane_score_path())
            )
        except (OSError, sqlite3.Error, ValueError):
            self._score_store = None
        self._measurements = LaneMeasurementUsage(
            self._score_store, ledger_path=self._ledger_path,
        )
        self._lock = threading.RLock()
        self._controls = controls if controls is not None else controls_from_environment()
        self._nodes = []
        self._jobs = []
        self._approvals = []
        self._usage = {}
        self._logs = []
        self._critic_logs = deque(maxlen=1000)
        self._lane_progress = {}
        self._flow_stalls = deque(maxlen=1000)
        self._component_health = {}
        self._revision = 0
        self._listeners = set()
        self._controller_jobs = None
        self._controller_listener = None
        self.set_nodes(nodes)
        self._jobs = [self._clean_job(item) for item in jobs]
        self._approvals = [self._clean_approval(item) for item in approvals]
        if usage:
            for item in usage:
                self.set_usage(item["lane"], item.get("used", "unknown"),
                               item.get("left", "unknown"))
        self.set_logs(logs)

    def bind_controller(self, jobs_provider, subscribe=None):
        if not callable(jobs_provider):
            raise ValueError("controller jobs provider must be callable")
        self._controller_jobs = jobs_provider
        if subscribe is not None:
            self._controller_listener = subscribe(lambda: self._changed("queue_changed"))

    @staticmethod
    def _clean_node(node):
        node_id = _text(node.get("node_id"), "node_id")
        model_id = _text(node.get("model_id"), "model_id", nullable=True)
        last_seen = node.get("last_seen")
        if last_seen is not None and _parse_time(last_seen) is None:
            raise ValueError("last_seen must be an ISO-8601 timestamp or null")
        depth = node.get("queue_depth", 0)
        if not isinstance(depth, int) or isinstance(depth, bool) or depth < 0:
            raise ValueError("queue_depth must be a nonnegative integer")
        current_job = _text(node.get("current_job"), "current_job", nullable=True)
        validate_phone_heartbeat_fields(node)
        return {
            "node_id": node_id,
            "model_id": model_id,
            "last_seen": last_seen,
            "queue_depth": depth,
            "current_job": current_job,
            **{field: node[field] for field in PHONE_HEARTBEAT_FIELDS if field in node},
        }

    @staticmethod
    def _clean_job(job):
        privacy = job.get("privacy", "unknown")
        status = job.get("status", "queued")
        if (not isinstance(privacy, str) or privacy not in _PRIVACY
                or not isinstance(status, str) or status not in _STATUSES):
            raise ValueError("invalid job privacy or status")
        queued_at = job.get("queued_at")
        if queued_at is not None and _parse_time(queued_at) is None:
            raise ValueError("queued_at must be an ISO-8601 timestamp or null")
        result = {
            "job_id": _text(job.get("job_id"), "job_id"),
            "lane": _text(job.get("lane"), "lane"),
            "privacy": privacy,
            "status": status,
            "queued_at": queued_at,
        }
        if "parent_id" in job and job["parent_id"] is not None:
            parent_id = job["parent_id"]
            if not isinstance(parent_id, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", parent_id):
                raise ValueError("invalid parent_id")
            result["parent_id"] = parent_id
        if "kind" in job:
            if job["kind"] not in KINDS:
                raise ValueError("invalid job kind")
            result["kind"] = job["kind"]
        repo = job.get("target_repo")
        if privacy in {"public", "micah"} and isinstance(repo, str) and re.fullmatch(
                r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) and len(repo) <= 201:
            result["target_repo"] = repo
        # Optional, explicitly recorded work metadata for read-only grouping.
        # Never infer an ETA from a deadline or expose free-text/private fields.
        if privacy == "public":
            category = job.get("work_category")
            if isinstance(category, str) and category in {"research", "building", "legal", "training"}:
                result["work_category"] = category
            batch = job.get("batch_id")
            if isinstance(batch, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", batch):
                result["batch_id"] = batch
            if type(job.get("auto_run")) is bool:
                result["auto_run"] = job["auto_run"]
            finish = job.get("finish_at")
            if _parse_time(finish) is not None:
                result["finish_at"] = finish
        # B28 part `spec` rule 1: the job's current owner, when known.
        owner = job.get("owner")
        if owner is not None:
            result["owner"] = _text(owner, "owner", nullable=True)
        return result

    @staticmethod
    def _clean_approval(approval):
        privacy = approval.get("privacy", "unknown")
        status = approval.get("status", "pending")
        if (not isinstance(privacy, str) or privacy not in _PRIVACY
                or not isinstance(status, str)
                or status not in {"pending", "approved", "declined"}):
            raise ValueError("invalid approval privacy or status")
        requested_at = approval.get("requested_at")
        if _parse_time(requested_at) is None:
            raise ValueError("requested_at must be an ISO-8601 timestamp")
        kind = _text(approval.get("kind"), "kind")
        target = approval.get("target")
        if target is not None:
            if not isinstance(target, dict):
                raise ValueError("target must be an object")
            if kind == "lane_switch":
                if (set(target) != {"lane", "on"}
                        or not isinstance(target["lane"], str) or not target["lane"]
                        or type(target["on"]) is not bool):
                    raise ValueError("invalid lane switch target")
            elif kind == "requeue":
                if (set(target) != {"job_id"}
                        or not isinstance(target["job_id"], str) or not target["job_id"]):
                    raise ValueError("invalid re-queue target")
            elif kind == "takeover":
                if (set(target) != {"job_id", "lane"}
                        or not isinstance(target["job_id"], str) or not target["job_id"]
                        or not isinstance(target["lane"], str) or not target["lane"]):
                    raise ValueError("invalid takeover target")
            else:
                raise ValueError("target is unsupported for this approval")
        requested_by = _approval_requester(
            approval.get("requested_by", "unknown — not recorded"), privacy,
        )
        # Never reflect externally supplied effect prose; render only a bounded
        # description derived from the validated action and privacy class.
        approval_effect = _approval_effect(kind, target, privacy)
        approval_source = approval.get("approval_source", "panel_action")
        if approval_source not in {"panel_action", "controller"}:
            raise ValueError("invalid approval_source")
        result = {
            "id": _text(approval.get("id"), "id"),
            "kind": kind,
            "privacy": privacy,
            "status": status,
            "requested_at": requested_at,
            "requested_by": requested_by,
            "approval_effect": approval_effect,
            "approval_source": approval_source,
        }
        if target is not None:
            result["target"] = dict(target)
        for field in ("action_status", "audit_status"):
            value = approval.get(field)
            if value is not None:
                allowed = ({"completed", "not_connected", "failed", "declined"}
                           if field == "action_status" else {"failed"})
                if value not in allowed:
                    raise ValueError(f"invalid {field}")
                result[field] = value
        return result

    def set_nodes(self, nodes):
        cleaned = [self._clean_node(item) for item in nodes]
        with self._lock:
            self._nodes = cleaned
            self._changed()

    def _changed(self, event_type="queue_changed"):
        self._revision += 1
        event = {"type": event_type, "revision": self._revision}
        for listener in tuple(self._listeners):
            try:
                listener.put_nowait(event)
            except queue.Full:
                try:
                    listener.get_nowait()
                except queue.Empty:
                    pass
                listener.put_nowait(event)

    def set_queue(self, jobs):
        cleaned = [self._clean_job(item) for item in jobs]
        with self._lock:
            self._jobs = cleaned
            self._changed()

    def close(self):
        if self._job_store is not None:
            self._job_store.close()
            self._job_store = None
            self._job_slips = None

    def job_slips(self):
        """The slips live in the one job database; his words go to the one log."""
        with self._lock:
            if self._job_slips is None and self._job_store is not None:
                self._job_slips = JobSlips(self._job_store, BotLogStore)
            return self._job_slips

    def set_approvals(self, approvals):
        cleaned = [self._clean_approval(item) for item in approvals]
        with self._lock:
            self._approvals = cleaned
            self._changed()

    def _audit_action(self, item, event, outcome):
        record = {"event": event, "lane": item["target"].get("lane"),
                  "kind": item["kind"], "privacy": item["privacy"], "error": None,
                  "next_action": outcome,
                  "reference": item["target"].get("job_id", item["id"])}
        if self._ledger_path is not None:
            Ledger(self._ledger_path).append(**record)
        else:
            self._logs.extend(self._clean_logs([{
                "time": _utc_now().isoformat(), "event": event, "lane": record["lane"],
                "kind": item["kind"], "privacy": item["privacy"], "next": outcome,
                "reference": record["reference"],
            }]))

    def request_action(self, kind, target, *, requested_by="Panel API"):
        controller_jobs = self._load_controller_jobs() or []
        with self._lock:
            if kind == "lane_switch" and isinstance(target, dict) and set(target) == {"lane", "on"}:
                if not isinstance(target["on"], bool) or not any(
                        lane["name"] == target["lane"] for lane in self._lanes):
                    raise ValueError("invalid lane")
                privacy = "public"
            elif kind == "takeover" and isinstance(target, dict) and set(target) == {"job_id", "lane"}:
                jobs = [job for job in [*self._jobs, *controller_jobs]
                        if job["job_id"] == target["job_id"]]
                if len(jobs) != 1 or jobs[0]["status"] not in {"running", "stalled"}:
                    raise ValueError("job is not eligible for takeover")
                if jobs[0]["privacy"] != "public":
                    raise ValueError("private jobs cannot be taken over")
                destinations = [lane for lane in self._lanes if lane["name"] == target["lane"]
                                and lane["on"] and not lane.get("owner_only")]
                if len(destinations) != 1 or jobs[0]["lane"] == target["lane"]:
                    raise ValueError("invalid takeover destination")
                if any(item.get("kind") == "takeover"
                       and item.get("target", {}).get("job_id") == target["job_id"]
                       and item["status"] == "pending" for item in self._approvals):
                    raise ValueError("takeover already pending")
                privacy = jobs[0]["privacy"]
            elif kind == "requeue" and isinstance(target, dict) and set(target) == {"job_id"}:
                job_id = target["job_id"]
                all_jobs = [*self._jobs, *controller_jobs]
                jobs = [job for job in all_jobs if job["job_id"] == job_id and job["status"] == "failed"]
                matching_jobs = [job for job in all_jobs if job["job_id"] == job_id]
                failures = [log for log in self.logs(1000)["logs"]
                            if log["event"] == "failed_run" and log.get("reference") == job_id
                            and log["error"] in {"execution_failed", "quality_check_failed"}]
                if matching_jobs and not jobs:
                    raise ValueError("job is not failed")
                if not jobs and not failures:
                    raise ValueError("unknown failed job")
                privacy = jobs[0]["privacy"] if jobs else failures[0]["privacy"]
            else:
                raise ValueError("invalid action")
            if _approval_requester(requested_by, privacy) != requested_by:
                raise ValueError("requested_by must be a non-empty string")
            item = {"id": str(uuid4()), "kind": kind, "target": dict(target),
                    "privacy": privacy, "status": "pending", "requested_at": _utc_now().isoformat(),
                    "requested_by": requested_by,
                    "approval_effect": _approval_effect(kind, target, privacy),
                    "approval_source": "panel_action"}
            self._audit_action(item, "action_requested", "pending")
            self._approvals.append(item)
            self._changed()
            exposed = dict(item)
            if privacy == "kid":
                exposed.pop("target", None)
            return exposed

    def decide_approval(self, approval_id, action, actions=None, takeover=None):
        with self._lock:
            if any(item["id"] == approval_id for item in self._controller_approvals()):
                return None, "owner_verifier_required"
            for item in self._approvals:
                if item["id"] == approval_id:
                    if item.get("approval_source") == "controller":
                        return None, "owner_verifier_required"
                    if item["status"] != "pending":
                        return None, "conflict"
                    item["status"] = "approved" if action == "approve" else "declined"
                    if "target" in item and item["kind"] in {"lane_switch", "requeue", "takeover"}:
                        outcome = "declined"
                        if action == "approve":
                            handler = takeover if item["kind"] == "takeover" else actions
                            if item["kind"] == "takeover":
                                # Queue snapshots omit trusted job kind and legal classification.
                                # A handoff cannot safely be routed from this metadata.
                                outcome = "refused"
                            elif handler is None:
                                outcome = "not_connected"
                            else:
                                try:
                                    handler(item["kind"], dict(item["target"]))
                                    outcome = "completed"
                                except Exception:
                                    outcome = "failed"
                        item["action_status"] = outcome
                        try:
                            self._audit_action(item, "action_decided", outcome)
                        except OSError:
                            item["audit_status"] = "failed"
                    self._changed()
                    result = {"id": approval_id, "status": item["status"]}
                    if "action_status" in item:
                        result["action_status"] = item["action_status"]
                    return result, None
        return None, "not_found"

    def control_job(self, job_id, action, note=None):
        if self._controls is None:
            return None, "unavailable"
        try:
            result, error = self._controls.control(job_id, action, note)
        except (OSError, sqlite3.Error):
            return None, "unavailable"
        if error is None:
            with self._lock:
                self._changed()
        return result, error

    def set_usage(self, lane, used="unknown", left="unknown"):
        if not isinstance(lane, str) or not lane:
            raise ValueError("lane must be a non-empty string")
        for value in (used, left):
            if value != "unknown" and (
                not isinstance(value, (int, float)) or isinstance(value, bool)
                or not math.isfinite(value) or value < 0
            ):
                raise ValueError("usage values must be nonnegative numbers or unknown")
        with self._lock:
            self._usage[lane] = {"used": used, "left": left}
            self._changed()

    @staticmethod
    def _clean_logs(logs):
        cleaned = []
        for record in logs:
            privacy = record.get("privacy", "unknown")
            if not isinstance(privacy, str) or privacy not in {"kid", "micah", "public"}:
                privacy = "kid"
            timestamp = record.get("time")
            if _parse_time(timestamp) is None:
                continue
            item = {
                "time": timestamp,
                "privacy": privacy,
                "event": record.get("event") if isinstance(record.get("event"), str) else None,
                "lane": record.get("lane") if isinstance(record.get("lane"), str) else None,
                "kind": record.get("kind") if isinstance(record.get("kind"), str) else None,
                "error": record.get("error") if isinstance(record.get("error"), str) else None,
                "next": record.get("next") if isinstance(record.get("next"), str) else None,
            }
            reference = record.get("reference")
            if isinstance(reference, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", reference):
                item["reference"] = reference
            repo = record.get("target_repo")
            if privacy in {"public", "micah"} and isinstance(repo, str) and len(repo) <= 201 and re.fullmatch(
                    r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
                item["target_repo"] = repo
            cleaned.append(item)
        return cleaned

    def set_logs(self, logs):
        cleaned = self._clean_logs(logs)
        with self._lock:
            self._logs = cleaned
            self._changed()

    def critic_sink(self, sanitize):
        """Create an opt-in sink; the trusted sanitizer must approve public output."""
        def publish(job, lane, result):
            if job["privacy"] != "public":
                return
            safe = sanitize(result)
            if safe is None:
                return
            # Copy the approved JSON so later callers cannot mutate the published snapshot.
            safe = json.loads(json.dumps(safe, allow_nan=False))
            with self._lock:
                self._critic_logs.append({
                    "time": _utc_now().isoformat(), "privacy": "public",
                    "event": "critic_result", "lane": lane["name"], "kind": job["kind"],
                    "error": None, "next": None, "job_id": job["id"], "result": safe,
                })
                self._changed()
        return publish

    def set_lane_progress(self, lane, last_progress):
        if not isinstance(lane, str) or not lane or _parse_time(last_progress) is None:
            raise ValueError("last_progress must be an ISO-8601 timestamp")
        with self._lock:
            self._lane_progress[lane] = last_progress
            self._changed()

    def set_component_health(self, component, state, failures=0):
        if (not isinstance(component, str)
                or not re.fullmatch(r"[a-z][a-z0-9_-]{0,39}", component)
                or not isinstance(state, str)
                or state not in {"running", "disabled", "restarting", "stalled"}
                or type(failures) is not int or failures < 0):
            raise ValueError("invalid component health")
        with self._lock:
            self._component_health[component] = {
                "state": state,
                "failures": failures,
            }
            self._changed("health_changed")

    def health(self):
        with self._lock:
            components = {
                name: dict(value) for name, value in self._component_health.items()
            }
        return {
            "ok": all(item["state"] in {"running", "disabled"}
                      for item in components.values()),
            "components": components,
        }

    def nodes(self):
        with self._lock:
            result = []
            now = _utc_now()
            nodes = {node["node_id"]: node for node in self._nodes}
            if self._controller_db is not None:
                try:
                    uri = self._controller_db.resolve().as_uri() + "?mode=ro"
                    with sqlite3.connect(uri, uri=True) as db:
                        rows = db.execute("SELECT id, heartbeat, seen FROM nodes").fetchall()
                    for node_id, encoded, seen in rows:
                        try:
                            heartbeat = json.loads(encoded)
                            heartbeat.update(node_id=node_id, last_seen=seen)
                            nodes[node_id] = self._clean_node(heartbeat)
                        except (TypeError, ValueError, AttributeError):
                            continue
                except (OSError, sqlite3.Error):
                    pass
            for node in nodes.values():
                seen = _parse_time(node["last_seen"])
                age = now - seen if seen else None
                health = "grey" if age is None or age >= _DAY else (
                    "green" if age <= timedelta(seconds=90) else "amber"
                )
                result.append({**node, "health": health})
            return {"nodes": result}

    def queue(self):
        controller_jobs = self._load_controller_jobs()
        with self._lock:
            grouped = {lane["name"]: [] for lane in self._lanes}
            authoritative = {job["job_id"]: job for job in self._jobs}
            for job in controller_jobs or []:
                authoritative[job["job_id"]] = job
            for job in authoritative.values():
                lane = grouped.setdefault(job["lane"], [])
                item = {key: value for key, value in job.items() if key != "lane"}
                try:
                    control = self._controls.status(job["job_id"]) if self._controls else None
                except (OSError, sqlite3.Error):
                    control = None
                if control is not None:
                    item["control"] = control
                lane.append(item)
            result = {"lanes": [{"lane": name, "jobs": jobs} for name, jobs in grouped.items()]}
            if self._controller_jobs is not None:
                result["controller_available"] = controller_jobs is not None
            if self._job_store is not None:
                try:
                    result["help_requests"] = [{
                        "job_id": item["job_id"], "lane": item["lane"],
                        "helper": item["helper"], "kind": item["kind"],
                        "step": item["step_name"], "stuck_on": item["stuck_on"],
                    } for item in self._job_store.help_requests()]
                except (sqlite3.Error, ValueError, KeyError):
                    result["help_requests"] = []
            return result

    def _load_controller_jobs(self):
        if self._controller_jobs is None:
            return []
        try:
            jobs = self._controller_jobs()
            if not isinstance(jobs, list):
                return None
            return [self._clean_job(item) for item in jobs]
        except Exception:
            return None

    def job_claim(self, body):
        if self._job_store is None:
            raise RuntimeError("job store unavailable")
        if set(body) - {"lane", "step", "lease_seconds"}:
            raise ValueError("invalid claim fields")
        return self._job_store.claim(
            body.get("lane"), step=body.get("step"),
            lease_seconds=body.get("lease_seconds", 60),
        )

    def job_checkpoint(self, body):
        if self._job_store is None:
            raise RuntimeError("job store unavailable")
        if set(body) - {"job_id", "lease_token", "context", "release", "next_lane",
                        "saved_tokens", "saved_requests"}:
            raise ValueError("invalid checkpoint fields")
        if not isinstance(body.get("job_id"), str) or not isinstance(
            body.get("lease_token"), str
        ) or type(body.get("release", False)) is not bool:
            raise ValueError("invalid checkpoint request")
        return self._job_store.checkpoint(
            body["job_id"], body["lease_token"], body.get("context", {}),
            release=body.get("release", False), next_lane=body.get("next_lane"),
            saved_tokens=body.get("saved_tokens", 0),
            saved_requests=body.get("saved_requests", 0),
        )

    def job_result(self, body):
        if self._job_store is None:
            raise RuntimeError("job store unavailable")
        if set(body) - {"job_id", "lease_token", "result", "test_result", "cost"}:
            raise ValueError("invalid result fields")
        if not isinstance(body.get("job_id"), str) or not isinstance(
            body.get("lease_token"), str
        ):
            raise ValueError("invalid result request")
        return self._job_store.result(
            body["job_id"], body["lease_token"], body.get("result"),
            test_result=body.get("test_result"), cost=body.get("cost"),
        )

    def job_help(self, body):
        if self._job_store is None:
            raise RuntimeError("job store unavailable")
        if "help_id" in body or "answer" in body:
            if set(body) - {"job_id", "help_id", "lane", "answer"}:
                raise ValueError("invalid help answer fields")
            if not isinstance(body.get("job_id"), str) or not isinstance(
                body.get("help_id"), str
            ) or not isinstance(body.get("lane"), str) or not isinstance(
                body.get("answer"), dict
            ):
                raise ValueError("invalid help answer request")
            return self._job_store.answer_help(
                body["job_id"], body["help_id"], body["lane"], body["answer"],
            )
        if set(body) - {"job_id", "lease_token", "stuck_on", "kind", "step"}:
            raise ValueError("invalid help fields")
        if not isinstance(body.get("job_id"), str) or not isinstance(
            body.get("lease_token"), str
        ) or not isinstance(body.get("stuck_on"), str) or not isinstance(
            body.get("kind"), str
        ):
            raise ValueError("invalid help request")
        return self._job_store.request_help(
            body["job_id"], body["lease_token"], stuck_on=body["stuck_on"],
            kind=body["kind"], step=body.get("step"),
        )

    def lanes(self):
        with self._lock:
            lanes = [{
                "name": item["name"],
                "provider": item["provider"],
                "target": item["target"],
                "on": item["on"],
                "abilities": dict(item["capabilities"]),
                "limits": dict(item["limits"]),
                "backup": item.get("backup"),
            } for item in self._lanes]
            live = self._job_store.live_lanes() if self._job_store is not None else {}
            live_lanes = live.get("lanes", {}) if isinstance(live, dict) else {}
            names = {item["name"] for item in lanes}
            for name, state in live_lanes.items():
                if name in names or not isinstance(state, dict):
                    continue
                if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", name):
                    continue
                resources = state.get("resources")
                if not isinstance(resources, list) or any(
                    not isinstance(item, str) or not re.fullmatch(
                        r"[A-Za-z0-9_.-]{1,80}", item
                    ) for item in resources
                ):
                    continue
                lanes.append({
                    "name": name, "provider": "unknown", "target": "panel",
                    "on": not state.get("dead", True),
                    "abilities": {kind: "unknown" for kind in
                                  ("chat", "code", "scrape", "health", "control", "report")},
                    "limits": {}, "backup": None, "resources": resources,
                    "heartbeat": state.get("heartbeat"),
                })
            return {"lanes": lanes}

    def approvals(self):
        with self._lock:
            actions = []
            for item in self._approvals:
                exposed = dict(item)
                if item["privacy"] == "kid":
                    exposed.pop("target", None)
                actions.append(exposed)
            return {"approvals": [*self._controller_approvals(), *actions]}

    def _controller_approvals(self):
        if self._controller_db is None:
            return []
        try:
            uri = self._controller_db.resolve().as_uri() + "?mode=ro"
            with sqlite3.connect(uri, uri=True) as db:
                try:
                    rows = db.execute(
                        "SELECT id,envelope,created,requested_by,approval_effect FROM jobs "
                        "WHERE state='approval' ORDER BY created,id",
                    ).fetchall()
                except sqlite3.OperationalError:
                    rows = [
                        (*row, None, None)
                        for row in db.execute(
                            "SELECT id,envelope,created FROM jobs "
                            "WHERE state='approval' ORDER BY created,id",
                        ).fetchall()
                    ]
            return Controller.approval_items_from_rows(rows)
        except (OSError, sqlite3.Error):
            return []

    def set_codex_limit(self, value):
        if type(value) is not int or not 0 < value <= 2**53 - 1:
            raise ValueError("limit must be a positive whole number")
        if self._owner_register is None:
            raise OSError("controller state unavailable")
        return write_owner_limit(self._owner_register, "codex", kind="requests",
                                 value=value, window="day", reset_rule="rolling",
                                 approved_by="micah")

    def usage(self):
        readings = {}
        for name, source in self._meters.items():
            try:
                readings[name] = source()
            except Exception:
                pass
        with self._lock:
            result = []
            for lane in owner_configured_lanes(self._lanes, self._owner_register):
                limits = lane.get("limits_v2", [])
                if lane["name"] in readings:
                    result.append({**readings[lane["name"]], "limits_v2": limits})
                    continue
                allowance = lane.get("limits", {}).get("daily_allowance", "unknown")
                values = self._usage.get(lane["name"], {"used": "unknown", "left": "unknown"})
                result.append({
                    "lane": lane["name"],
                    "allowance": allowance,
                    "limits_v2": limits,
                    **values,
                })
            return {"lanes": result, **self._measurements.readings()}

    def stalled(self):
        cutoff = _utc_now() - _DAY
        with self._lock:
            items = []
            for node in self._nodes:
                last_progress = node["last_seen"]
                parsed = _parse_time(last_progress)
                if parsed is not None and parsed <= cutoff:
                    items.append({
                        "type": "node",
                        "id": node["node_id"],
                        "last_progress": last_progress,
                    })
            for lane, last_progress in self._lane_progress.items():
                if _parse_time(last_progress) <= cutoff:
                    items.append({
                        "type": "lane",
                        "id": lane,
                        "last_progress": last_progress,
                    })
            items.extend(dict(item) for item in self._flow_stalls)
            items.extend({
                "type": "component",
                "id": name,
                "failures": value["failures"],
            } for name, value in self._component_health.items()
                if value["state"] == "stalled")
            return {"items": items}

    def flow_stall_alert(self, event):
        allowed_errors = {
            "action_unimplemented", "approval_not_verified", "controller_job_uncertain",
            "controller_job_missing", "controller_job_blocked", "controller_state_unavailable",
            "controller_submit_uncertain", "flow_changed", "flow_required_for_resume",
            "lane_selection_not_enforced", "lane_selection_unavailable",
            "http_executor_unavailable", "parallel_execution_unimplemented",
            "trusted_checker_unavailable", "trusted_check_result_unavailable",
            "private_payload_reference_required", "effect_approval_binding_unavailable",
            "verified_approval_job_required", "approval_state_uncertain",
            "approval_state_unavailable", "step_limit", "flow_stalled",
            "flow_recovery_unavailable", "fallback_unavailable",
        }
        if (not isinstance(event, dict) or event.get("type") != "flow"
                or not isinstance(event.get("id"), str)
                or not re.fullmatch(r"[0-9a-fA-F-]{36}|recovery", event["id"])):
            raise ValueError("invalid flow stall alert")
        error = event.get("error")
        if error not in allowed_errors:
            error = "flow_stalled"
        item = {"type": "flow", "id": event["id"], "error": error}
        with self._lock:
            if item not in self._flow_stalls:
                self._flow_stalls.append(item)
                self._changed("flow_stalled")

    def logs(self, tail):
        with self._lock:
            records = self._logs[-tail:]
            if self._ledger_path is not None:
                try:
                    with self._ledger_path.open("rb") as source:
                        raw = []
                        for line in deque(source, maxlen=tail):
                            try:
                                record = json.loads(line.decode("utf-8"))
                            except (json.JSONDecodeError, UnicodeDecodeError):
                                continue
                            if isinstance(record, dict):
                                raw.append(record)
                    records = self._clean_logs(raw)
                except OSError:
                    records = []
            records = sorted([*records, *self._critic_logs],
                             key=lambda record: _parse_time(record["time"]))[-tail:]
            result = []
            for record in records:
                if record["privacy"] == "kid":
                    result.append({
                        "time": record["time"],
                        "privacy": "kid",
                        "event": "redacted",
                        "lane": None,
                        "kind": None,
                        "error": None,
                        "next": None,
                    })
                else:
                    result.append(dict(record))
            return {"logs": result}

    def _report_activity(self, event, since, now):
        if self._ledger_path is None:
            return None
        try:
            with self._ledger_path.open(encoding="utf-8") as source:
                records = []
                for line in source:
                    try:
                        records.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
        except (OSError, UnicodeError):
            return None
        items = {}
        for record in records:
            if (not isinstance(record, dict) or record.get("event") != event
                    or record.get("privacy") not in {"public", "micah"}):
                continue
            if event == "stall_alert" and record.get("error") != "pull_request_record_failed":
                continue
            reference = record.get("reference")
            if not isinstance(reference, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", reference):
                continue
            at = _parse_time(record.get("time"))
            if at is None or not since <= at <= now:
                continue
            items.setdefault(reference, {
                "id": reference,
                "privacy": record["privacy"],
                "state": {
                    "pull_request_opened": "opened",
                    "stall_alert": "pull_request_record_failed",
                }.get(event, "recorded"),
                "last_progress": record["time"],
            })
        return list(items.values())

    def morning_report(self, since):
        now = _utc_now()
        jobs = failures = stalls = None
        if self._controller_db is not None:
            try:
                with sqlite3.connect(self._controller_db.resolve().as_uri() + "?mode=ro",
                                     uri=True) as db:
                    rows = db.execute(
                        "SELECT id, state, progress, envelope FROM jobs"
                    ).fetchall()
                jobs, failures, stalls = [], [], []
                for job_id, state, progress, encoded in rows:
                    try:
                        privacy = json.loads(encoded).get("privacy")
                    except (ValueError, AttributeError):
                        continue
                    if not isinstance(privacy, str) or privacy not in {"public", "micah"}:
                        continue
                    at = _parse_time(progress)
                    if at is None or at > now:
                        continue
                    item = {"id": job_id, "privacy": privacy,
                            "state": state, "last_progress": progress}
                    if state in {"done", "failed"} and since <= at:
                        jobs.append(item)
                        if state == "failed":
                            failures.append(item)
                    if (state in {"queued", "blocked", "selected", "manual", "running", "uncertain"}
                            and since <= at + _DAY <= now):
                        stalls.append(item)
            except sqlite3.Error:
                pass
        alerts = self._report_activity("stall_alert", since, now)
        if alerts is not None:
            if stalls is None:
                stalls = []
            seen = {(item["id"], item["last_progress"]) for item in stalls}
            stalls.extend(item for item in alerts
                          if (item["id"], item["last_progress"]) not in seen)
        records = [record for record in self.logs(1000)["logs"]
                   if since <= _parse_time(record["time"]) <= now]
        return {
            "since": since.isoformat(), "generated_at": now.isoformat(),
            "jobs_run": jobs,
            "pull_requests_opened": self._report_activity("pull_request_opened", since, now),
            "scrape_results": self._report_activity("scrape_result", since, now),
            "failures": failures, "stalls": stalls, "logs": records,
            "lane_measurements": self._measurements.morning_report(since, now),
        }

    def subscribe(self):
        listener = queue.Queue(maxsize=1)
        with self._lock:
            self._listeners.add(listener)
        return listener

    def unsubscribe(self, listener):
        with self._lock:
            self._listeners.discard(listener)

    def flow_changed(self):
        """Publish only a monotonically increasing revision, never flow data."""
        with self._lock:
            self._changed("flow_changed")

    def flow_run_changed(self):
        """Publish a revision-only signal that run metadata has changed."""
        with self._lock:
            self._changed("flow_run_changed")


class PanelHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, data, write_token, webhook_adapter=None, actions=None,
                 takeover=None, flow_store=None, flow_runner=None, flow_state_dir=None,
                 flow_dispatcher=None, flow_service=None, control=None):
        if (not isinstance(address, tuple) or len(address) != 2
                or not isinstance(address[0], str)
                or address[0] not in {"localhost", "127.0.0.1"}):
            raise ValueError("panel API must bind to localhost")
        self.data = data
        self.control = control
        self.write_token = write_token
        self.webhook_adapter = webhook_adapter
        self.actions = actions
        self.takeover = takeover
        self.flow_store = flow_store
        self.flow_service = flow_service
        self.flow_runner = flow_service.flow_runner if flow_service is not None else flow_runner
        self.flow_state_dir = flow_state_dir
        self.flow_dispatcher = (
            flow_service.dispatch if flow_service is not None else flow_dispatcher
        )
        self._flow_store_lock = threading.Lock()
        self._flow_event_runner = None
        super().__init__(address, PanelRequestHandler)
        self.bind_flow_run_events(self.flow_runner)

    def server_close(self):
        try:
            super().server_close()
        finally:
            if self.flow_service is not None:
                self.flow_service.close()

    def bind_flow_run_events(self, runner):
        if runner is None or not hasattr(runner, "run_changed"):
            return False
        with self._flow_store_lock:
            if self._flow_event_runner is runner:
                return True
            previous = runner.run_changed

            def publish_run_revision():
                self.data.flow_run_changed()
                if callable(previous):
                    previous()

            try:
                runner.run_changed = publish_run_revision
            except (AttributeError, TypeError):
                return False
            self._flow_event_runner = runner
            return True

    def get_flow_store(self):
        if self.flow_store is False:
            return False
        with self._flow_store_lock:
            if self.flow_store is None:
                self.flow_store = FlowStore(self.flow_state_dir)
            return self.flow_store

    def handle_error(self, _request, _client_address):
        return

    def server_close(self):
        super().server_close()
        close = getattr(self.data, "close", None)
        if callable(close):
            close()


class PanelRequestHandler(ControlRouterV11, ControlRouter, BaseHTTPRequestHandler):
    server_version = "PanelAPI"
    sys_version = ""

    def log_message(self, _format, *args):
        return

    def _json(self, status, body):
        if getattr(self, "_idempotency_key", None):
            try:
                self._finish_idempotency(status, body)
            except (OSError, sqlite3.Error):
                status, body = 503, {"error": "idempotency_uncertain"}
            self._idempotency_key = None
        encoded = json.dumps(body, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(encoded)

    def _flow_authorized(self):
        expected = self.server.write_token
        supplied = self.headers.get("X-Panel-Token", "")
        return bool(expected and hmac.compare_digest(
            supplied.encode("utf-8"), expected.encode("utf-8")))

    def _flow_body(self, *, optional=False):
        if self.headers.get("Transfer-Encoding"):
            raise ValueError
        raw_length = self.headers.get("Content-Length")
        if raw_length is None and optional:
            return {}
        if raw_length is None or not raw_length.isdecimal():
            raise ValueError
        length = int(raw_length)
        if (length == 0 and optional) or not 0 < length <= _MAX_FLOW_BODY:
            if optional and length == 0:
                return {}
            raise ValueError
        if self.headers.get_content_type() != "application/json":
            raise ValueError
        encoded = self.rfile.read(length)
        if len(encoded) != length:
            raise ValueError
        body = json.loads(encoded)
        if not isinstance(body, dict):
            raise ValueError
        return body

    def _job_body(self):
        if self.headers.get("Transfer-Encoding"):
            raise ValueError
        length = self.headers.get("Content-Length", "")
        if (not length.isdecimal() or not 0 < int(length) <= _MAX_JOB_BODY
                or self.headers.get_content_type() != "application/json"):
            raise ValueError
        encoded = self.rfile.read(int(length))
        if len(encoded) != int(length):
            raise ValueError
        body = json.loads(encoded)
        if not isinstance(body, dict):
            raise ValueError
        return body

    def _job_authorized(self):
        expected = self.server.write_token
        supplied = self.headers.get("X-Panel-Token", "")
        return bool(expected and hmac.compare_digest(
            supplied.encode("utf-8"), expected.encode("utf-8")))

    def _mcp(self):
        if not self._job_authorized():
            self._json(401, {"error": "unauthorized"})
            return
        try:
            request = self._job_body()
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            self._json(400, {"error": "invalid_request"})
            return
        if request.get("jsonrpc") != "2.0" or not isinstance(request.get("method"), str):
            self._json(400, {"error": "invalid_jsonrpc"})
            return
        request_id = request.get("id")
        method = request["method"]
        if method == "notifications/initialized":
            self.send_response(202)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        try:
            if method == "initialize":
                result = {
                    "protocolVersion": request.get("params", {}).get(
                        "protocolVersion", "2024-11-05"
                    ),
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "opencode-jobs", "version": "1"},
                }
            elif method == "tools/list":
                result = {"tools": [
                    {"name": "jobs.claim", "description": "Claim the next eligible public job step.",
                     "inputSchema": {"type": "object", "required": ["lane"], "properties": {
                         "lane": {"type": "string"}, "step": {"type": "string"},
                         "lease_seconds": {"type": "number"},
                     }}},
                    {"name": "jobs.checkpoint", "description": "Save a compact step checkpoint.",
                     "inputSchema": {"type": "object", "required": [
                         "job_id", "lease_token", "context"], "properties": {
                         "job_id": {"type": "string"}, "lease_token": {"type": "string"},
                         "context": {"type": "object"}, "release": {"type": "boolean"},
                         "next_lane": {"type": "string"},
                         "saved_tokens": {"type": "integer", "minimum": 0},
                         "saved_requests": {"type": "integer", "minimum": 0},
                     }}},
                    {"name": "jobs.result", "description": "Record step result metadata.",
                     "inputSchema": {"type": "object", "required": [
                         "job_id", "lease_token", "result"], "properties": {
                         "job_id": {"type": "string"}, "lease_token": {"type": "string"},
                         "result": {"type": "object"}, "test_result": {},
                         "cost": {"type": "object"},
                     }}},
                    {"name": "jobs.help", "description": "Request help on the active step "
                     "or attach the assigned helper's answer.",
                     "inputSchema": {"type": "object", "properties": {
                         "job_id": {"type": "string"}, "lease_token": {"type": "string"},
                         "stuck_on": {"type": "string"}, "kind": {"type": "string"},
                         "step": {"type": "string"}, "help_id": {"type": "string"},
                         "lane": {"type": "string"}, "answer": {"type": "object"},
                     }}},
                ]}
            elif method == "tools/call":
                params = request.get("params")
                if not isinstance(params, dict) or not isinstance(params.get("arguments", {}), dict):
                    raise ValueError("invalid tool call")
                name = params.get("name")
                arguments = params.get("arguments", {})
                operations = {
                    "jobs.claim": self.server.data.job_claim,
                    "jobs.checkpoint": self.server.data.job_checkpoint,
                    "jobs.result": self.server.data.job_result,
                    "jobs.help": self.server.data.job_help,
                }
                operation = operations.get(name)
                if operation is None:
                    raise ValueError("unknown tool")
                tool_result = operation(arguments)
                result = {
                    "content": [{"type": "text", "text": json.dumps(
                        tool_result, separators=(",", ":"), ensure_ascii=True
                    )}],
                    "structuredContent": tool_result,
                    "isError": False,
                }
            else:
                raise ValueError("unsupported method")
            payload = {"jsonrpc": "2.0", "id": request_id, "result": result}
        except RuntimeError:
            payload = {"jsonrpc": "2.0", "id": request_id,
                       "error": {"code": -32000, "message": "job store unavailable"}}
        except (ValueError, PermissionError):
            payload = {"jsonrpc": "2.0", "id": request_id,
                       "error": {"code": -32602, "message": "invalid job request"}}
        except Exception:
            payload = {"jsonrpc": "2.0", "id": request_id,
                       "error": {"code": -32000, "message": "job operation failed"}}
        self._json(200, payload)

    @staticmethod
    def _decode_flow_id(raw_id):
        if not raw_id or re.search(r"%(?![0-9a-fA-F]{2})", raw_id):
            raise ValueError
        try:
            flow_id = unquote_to_bytes(raw_id).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError from exc
        if not _FLOW_ID.fullmatch(flow_id):
            raise ValueError
        return flow_id

    @staticmethod
    def _validate_flow(flow):
        if not isinstance(flow, dict) or flow.get("version") != "flow/1":
            raise ValueError
        nodes = flow.get("nodes")
        for node in nodes if isinstance(nodes, list) else ():
            if (isinstance(node, dict) and node.get("kind") == "task"
                    and isinstance(node.get("config"), dict)
                    and "legal" in node["config"]):
                raise _UntrustedLegalClassification
        try:
            from panel.flows import validate_flow
        except ImportError as exc:
            raise ValueError("flow validation is unavailable") from exc
        lanes = load_register()
        validate_flow(flow, lanes=lanes)

    @staticmethod
    def _safe_run(value):
        if not isinstance(value, dict):
            raise ValueError("invalid runner response")
        identifier = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")
        statuses = {
            "queued", "running", "waiting", "completed", "done", "failed",
            "stalled", "uncertain", "needs_approval", "manual", "paused",
            "blocked", "approved", "rejected", "cancelled",
        }
        safe = {}
        run_id = value.get("run_id")
        status = value.get("status")
        if not isinstance(run_id, str) or not identifier.fullmatch(run_id):
            raise ValueError("invalid runner response")
        if not isinstance(status, str) or status not in statuses:
            raise ValueError("invalid runner response")
        safe.update(run_id=run_id, status=status)
        for key in ("flow_id", "node_id", "waiting_node"):
            item = value.get(key)
            if isinstance(item, str) and identifier.fullmatch(item):
                safe[key] = item
        for key in ("created", "updated"):
            item = value.get(key)
            if isinstance(item, str) and _parse_time(item) is not None:
                safe[key] = item
        completed = value.get("completed_nodes")
        if isinstance(completed, list) and len(completed) <= 500 and all(
                isinstance(node, str) and identifier.fullmatch(node) for node in completed):
            safe["completed_nodes"] = completed
        node_kinds = {
            "trigger_manual", "trigger_schedule", "trigger_webhook",
            "trigger_github_label", "trigger_folder_drop", "trigger_phone_state",
            "lane_select", "task", "http_request", "check", "if", "fallback",
            "parallel", "join", "approval", "merge", "publish", "retry", "output",
        }
        node_states = {
            "pending", "started", "running", "waiting", "done", "completed",
            "failed", "stalled", "uncertain", "skipped",
        }
        node_outputs = {
            "triggered", "selected", "manual", "success", "failed", "needs_approval",
            "stalled", "passed", "true", "false", "primary", "fallback", "approved",
            "rejected", "retry", "exhausted", "uncertain",
        }
        nodes = value.get("nodes")
        if isinstance(nodes, list) and len(nodes) <= 500:
            safe_nodes = []
            for node in nodes:
                if not isinstance(node, dict):
                    continue
                item = {}
                node_id, kind, state = node.get("node_id"), node.get("kind"), node.get("state")
                if not isinstance(node_id, str) or not identifier.fullmatch(node_id):
                    continue
                if kind not in node_kinds or state not in node_states:
                    continue
                item.update(node_id=node_id, kind=kind, state=state)
                output = node.get("output")
                if output in node_outputs or (
                    isinstance(output, str) and re.fullmatch(r"branch_[A-Za-z0-9_-]{1,32}", output)
                ):
                    item["output"] = output
                job_id = node.get("job_id")
                if isinstance(job_id, str) and re.fullmatch(
                        r"[0-9a-fA-F-]{36}", job_id):
                    item["job_id"] = job_id
                attempts = node.get("attempts")
                if type(attempts) is int and 0 <= attempts <= 5:
                    item["attempts"] = attempts
                safe_nodes.append(item)
            safe["nodes"] = safe_nodes
        return safe

    @staticmethod
    def _safe_unmapped(unmapped):
        safe = []
        if not isinstance(unmapped, list):
            return safe
        for item in unmapped[:100]:
            if isinstance(item, dict):
                node_id = item.get("id")
                node_type = item.get("type")
            else:
                node_id = None
                node_type = item
            safe_id = (node_id if isinstance(node_id, str)
                       and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", node_id) else None)
            safe_type = (node_type if isinstance(node_type, str)
                         and re.fullmatch(r"[A-Za-z0-9_.:-]{1,200}", node_type)
                         else "unsupported")
            safe.append({"id": safe_id, "type": safe_type})
        return safe

    def _flow_route(self, method, parsed):
        path = parsed.path
        if path != "/v1/flows" and not path.startswith("/v1/flows/"):
            return False
        if not self._flow_authorized():
            self._json(401, {"error": "unauthorized"})
            return True
        if parsed.query:
            self._json(400, {"error": "invalid_request"})
            return True
        try:
            store = self.server.get_flow_store()
        except (OSError, ValueError, sqlite3.Error):
            self._json(503, {"error": "flow_store_unavailable"})
            return True
        if store is False:
            self._json(503, {"error": "flow_store_unavailable"})
            return True

        try:
            if method == "GET" and path == "/v1/flows":
                self._json(200, {"flows": store.list_flows()})
                return True

            import_path = "/v1/flows/import-n8n"
            if method == "POST" and path == import_path:
                body = self._flow_body()
                try:
                    from panel.flows import import_n8n
                except ImportError:
                    self._json(503, {"error": "flow_import_unavailable"})
                    return True
                flow, unmapped = import_n8n(body)
                if not isinstance(flow, dict):
                    raise ValueError
                flow = dict(flow)
                flow["id"] = str(uuid4())
                safe_unmapped = self._safe_unmapped(unmapped)
                try:
                    self._validate_flow(flow)
                except ValueError:
                    self._json(422, {"error": "invalid_import", "draft": flow,
                                     "unmapped": safe_unmapped, "saved": False})
                    return True
                stored = store.create(flow)
                self.server.data.flow_changed()
                self._json(201, {"flow": stored, "unmapped": safe_unmapped, "saved": True})
                return True

            if method == "POST" and path == "/v1/flows":
                flow = self._flow_body()
                flow = dict(flow)
                flow.setdefault("id", str(uuid4()))
                self._validate_flow(flow)
                result = store.create(flow)
                self.server.data.flow_changed()
                self._json(201, {"flow": result})
                return True

            prefix = "/v1/flows/"
            remainder = path[len(prefix):]
            parts = remainder.split("/")
            flow_id = self._decode_flow_id(parts[0])
            if len(parts) == 1:
                if method == "GET":
                    self._json(200, {"flow": store.get_flow(flow_id)})
                    return True
                if method == "PUT":
                    flow = self._flow_body()
                    flow = dict(flow)
                    flow.setdefault("id", flow_id)
                    self._validate_flow(flow)
                    result = store.update(flow_id, flow)
                    self.server.data.flow_changed()
                    self._json(200, {"flow": result})
                    return True
                if method == "DELETE":
                    store.delete(flow_id)
                    self.server.data.flow_changed()
                    self._json(200, {"id": flow_id, "deleted": True})
                    return True

            if len(parts) == 2 and parts[1] == "history" and method == "GET":
                self._json(200, {"versions": store.history(flow_id)})
                return True

            if len(parts) == 2 and parts[1] == "runs":
                store.get_flow(flow_id)
                runner = self.server.flow_runner
                if runner is None:
                    self._json(503, {"error": "runner_unavailable"})
                    return True
                runs = runner.list_runs(flow_id=flow_id)
                if not isinstance(runs, (list, tuple)):
                    raise ValueError("invalid runner response")
                self._json(200, {"runs": [self._safe_run(item) for item in runs[:100]]})
                return True

            if len(parts) == 2 and parts[1] == "run" and method == "POST":
                body = self._flow_body(optional=True)
                trigger = "manual"
                event_id = None
                trigger_context = None
                if body:
                    if set(body) not in ({"trigger"}, {"trigger", "event_id"}, {"trigger", "event"}):
                        raise ValueError
                    trigger = body.get("trigger")
                    if trigger not in {"manual", "schedule", "webhook", "github_label",
                                       "folder_drop", "phone_state"}:
                        raise ValueError
                    event_id = body.get("event_id")
                    trigger_context = body.get("event")
                    if event_id is not None and trigger_context is None:
                        trigger_context = {"event_id": event_id}
                    if trigger == "manual" and (event_id is not None or trigger_context is not None):
                        raise ValueError
                flow = store.get_flow(flow_id)
                self._validate_flow(flow)
                runner = self.server.flow_runner
                if runner is None:
                    self._json(503, {"error": "runner_unavailable"})
                    return True
                has_run_events = self.server.bind_flow_run_events(runner)
                dispatcher = self.server.flow_dispatcher
                if dispatcher is None:
                    self._json(503, {"error": "flow_dispatcher_unavailable"})
                    return True
                request_key = self.headers.get("Idempotency-Key")
                if request_key is None:
                    request_key = str(uuid4())
                elif len(request_key) > 64:
                    raise ValueError
                try:
                    request_key = str(UUID(request_key))
                except (ValueError, AttributeError) as exc:
                    raise ValueError from exc
                run_id, _reused = store.reserve_run(flow_id, request_key, flow)
                if trigger == "manual":
                    result = dispatcher(lambda: runner.start(
                        flow, run_id=run_id, trigger="manual",
                    ))
                else:
                    result = dispatcher(lambda: runner.start(
                        flow, run_id=run_id, trigger=trigger,
                        event_id=event_id, trigger_context=trigger_context,
                    ))
                if not has_run_events:
                    self.server.data.flow_run_changed()
                self._json(202, {"run": self._safe_run(result)})
                return True

            if len(parts) == 3 and parts[1] == "restore" and method == "POST":
                if not parts[2].isdecimal():
                    raise ValueError
                version = int(parts[2])
                if version < 1:
                    raise ValueError
                historical = store.get_version(flow_id, version)
                try:
                    self._validate_flow(historical)
                except ValueError as exc:
                    if str(exc) == "flow validation is unavailable":
                        raise
                    raise _InvalidStoredFlow from None
                result = store.restore(flow_id, version)
                self.server.data.flow_changed()
                self._json(200, {"flow": result})
                return True
        except _UntrustedLegalClassification:
            self._json(400, {"error": "legal_classification_requires_trusted_source"})
            return True
        except _InvalidStoredFlow:
            self._json(422, {"error": "invalid_flow_version"})
            return True
        except FlowNotFound:
            self._json(404, {"error": "not_found"})
            return True
        except FlowConflict:
            self._json(409, {"error": "flow_conflict"})
            return True
        except FlowStoreError:
            self._json(503, {"error": "flow_store_unavailable"})
            return True
        except json.JSONDecodeError:
            self._json(400, {"error": "invalid_request"})
            return True
        except ValueError as exc:
            if str(exc) == "flow validation is unavailable":
                self._json(503, {"error": "flow_validation_unavailable"})
            else:
                self._json(400, {"error": "invalid_flow"})
            return True
        except Exception:
            self._json(503, {"error": "flow_operation_unavailable"})
            return True

        self._json(404, {"error": "not_found"})
        return True

    def _slips_route(self, method, parsed):
        """Job slips: his words, seen back and agreed. Nothing is started here."""
        if parsed.path != "/v1/slips" and not parsed.path.startswith("/v1/slips/"):
            return False
        if not self._decision_access():
            return True
        try:
            slips = self.server.data.job_slips()
        except (OSError, RuntimeError, sqlite3.Error):
            slips = None
        if slips is None:
            self._json(503, make_error("STOPPED", "The panel has no place to keep jobs yet.", step=1))
            return True
        body = None
        if method == "POST":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= _MAX_SLIP_BODY:
                    raise ValueError
                body = json.loads(self.rfile.read(length))
            except (ValueError, RecursionError):
                self._json(400, make_error("BAD_ANSWER_FORMAT", "The panel couldn't read that.", step=1))
                return True
        self._json(*slips.handle(method, self.path, body))
        return True

    def do_GET(self):
        parsed = urlsplit(self.path)
        if self._slips_route("GET", parsed):
            return
        if parsed.path == "/v1/decisions":
            if not self._decision_access():
                return
            ledger = self.server.data._ledger_path
            self._json(200, {"decisions": Ledger(ledger).decisions() if ledger else []})
            return
        if self._control_v11_route("GET", parsed):
            return
        if self._control_route("GET", parsed):
            return
        if self._flow_route("GET", parsed):
            return
        static = {
            "/": ("ui/index.html", "text/html; charset=utf-8"),
            "/theme.css": ("ui/theme.css", "text/css; charset=utf-8"),
            "/app.js": ("ui/app.js", "text/javascript; charset=utf-8"),
            "/offline.js": ("ui/offline.js", "text/javascript; charset=utf-8"),
            "/slips.js": ("ui/slips.js", "text/javascript; charset=utf-8"),
            "/slips.css": ("ui/slips.css", "text/css; charset=utf-8"),
            "/service-worker.js": ("ui/service-worker.js", "text/javascript; charset=utf-8"),
            "/manifest.webmanifest": ("ui/manifest.webmanifest", "application/manifest+json; charset=utf-8"),
            "/icon.svg": ("ui/icon.svg", "image/svg+xml; charset=utf-8"),
            "/icon-192.png": ("ui/icon-192.png", "image/png"),
            "/icon-512.png": ("ui/icon-512.png", "image/png"),
        }
        fixtures = {"nodes", "queue", "approvals", "usage", "logs", "morning-report", "lanes", "stalled", "decisions"}
        if parsed.path.startswith("/fixtures/") and parsed.path.endswith(".json"):
            name = parsed.path[len("/fixtures/"):-len(".json")]
            if name in fixtures:
                static[parsed.path] = (f"api/fixtures/{name}.json", "application/json; charset=utf-8")
        if parsed.path in static:
            path, content_type = static[parsed.path]
            try:
                body = (Path(__file__).parent / path).read_bytes()
            except FileNotFoundError:
                self._json(404, {"error": "not_found"})
                return
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/v1/events":
            self._events()
            return
        endpoints = {
            "/v1/nodes": self.server.data.nodes,
            "/v1/queue": self.server.data.queue,
            "/v1/lanes": self.server.data.lanes,
            "/v1/usage": self.server.data.usage,
            "/v1/stalled": self.server.data.stalled,
            "/v1/health": self.server.data.health,
        }
        if parsed.path == "/v1/approvals":
            result = self.server.data.approvals()
            service = self.server.flow_service
            if service is not None:
                try:
                    controller_items = service.approval_inbox()
                    existing = {item["id"] for item in result.get("approvals", [])}
                    result["approvals"].extend(
                        item for item in controller_items if item["id"] not in existing
                    )
                except Exception:
                    self._json(503, {"error": "approval_inbox_unavailable"})
                    return
            self._json(200, result)
            return
        if parsed.path == "/v1/logs":
            query = parse_qs(parsed.query, keep_blank_values=True)
            try:
                if set(query) - {"tail"} or len(query.get("tail", ["100"])) != 1:
                    raise ValueError
                tail = int(query.get("tail", ["100"])[0])
                if not 1 <= tail <= 1000:
                    raise ValueError
            except ValueError:
                self._json(400, {"error": "invalid_tail"})
                return
            self._json(200, self.server.data.logs(tail))
            return
        if parsed.path == "/v1/morning-report":
            query = parse_qs(parsed.query, keep_blank_values=True)
            if set(query) - {"since"} or len(query.get("since", [])) > 1:
                self._json(400, {"error": "invalid_since"})
                return
            since = _parse_time(query["since"][0]) if "since" in query else _utc_now() - _DAY
            if since is None or since > _utc_now():
                self._json(400, {"error": "invalid_since"})
                return
            self._json(200, self.server.data.morning_report(since))
            return
        getter = endpoints.get(parsed.path)
        if getter is None:
            self._json(404, {"error": "not_found"})
            return
        self._json(200, getter())

    def _idempotency_connect(self):
        path = self.server.data._idempotency_db
        if path is None:
            raise OSError("durable action store not configured")
        if self.server.data._default_action_store:
            home = Path.home()
            if home.resolve().is_relative_to(Path(__file__).resolve().parent.parent):
                raise OSError("action store must be outside the repository")
            for directory in (home, home / ".local", home / ".local" / "state", path.parent):
                if directory != home:
                    directory.mkdir(mode=0o700, exist_ok=True)
                info = directory.lstat()
                if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
                        or info.st_mode & 0o022):
                    raise OSError("action store path must be user-owned and not writable by others")
        directory = path.parent.resolve()
        if (directory.is_relative_to(Path(__file__).resolve().parent.parent)
                or directory.stat().st_mode & 0o077
                or directory.stat().st_uid != os.getuid()):
            raise OSError("action store directory must be private and outside the repository")
        fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077
                    or info.st_uid != os.getuid()):
                raise OSError("action store must be private")
        finally:
            os.close(fd)
        db = sqlite3.connect(path, timeout=10)
        db.execute("""CREATE TABLE IF NOT EXISTS actions (
            key TEXT PRIMARY KEY, digest TEXT NOT NULL, instance TEXT NOT NULL,
            status INTEGER, response TEXT
        )""")
        return db

    def _finish_idempotency(self, status, body):
        with self._idempotency_connect() as db:
            db.execute("UPDATE actions SET status=?, response=? WHERE key=?",
                       (status, json.dumps(body, ensure_ascii=True), self._idempotency_key))

    def _decision_access(self):
        expected = self.server.write_token
        supplied = self.headers.get("X-Panel-Token", "")
        if expected and hmac.compare_digest(supplied.encode(), expected.encode()):
            return True
        self._json(401, {"error": "unauthorized"})
        return False

    def _submit_decision_feedback(self, decision_id):
        if not self._decision_access():
            return
        service = self.server.flow_service
        if service is None:
            self._json(503, {"error": "controller_unavailable"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= _MAX_BODY:
                raise ValueError("invalid body size")
            body = json.loads(self.rfile.read(length))
            if (not isinstance(body, dict) or "verdict" not in body
                    or set(body) - {"verdict", "lane", "reason"}):
                raise ValueError("invalid feedback")
            result = service.dispatch(lambda: service.controller.decision_feedback(
                decision_id, body["verdict"], body.get("lane"), body.get("reason")))
        except LookupError:
            self._json(404, {"error": "decision_unavailable"})
        except (ValueError, UnicodeError):
            self._json(400, {"error": "invalid_feedback"})
        except (RuntimeError, OSError, sqlite3.Error):
            self._json(503, {"error": "feedback_unavailable"})
        else:
            self._json(200, result)

    def do_POST(self):
        key = self.headers.get("Idempotency-Key")
        parsed = urlsplit(self.path)
        if self._slips_route("POST", parsed):
            return
        feedback = re.fullmatch(r"/v1/decisions/([0-9a-f-]{36})/feedback", parsed.path)
        if feedback:
            self._submit_decision_feedback(feedback[1])
            return
        if parsed.path == "/v1/usage/codex-limit":
            expected = self.server.write_token
            supplied = self.headers.get("X-Panel-Token", "")
            if not expected or not hmac.compare_digest(supplied.encode(), expected.encode()):
                self._json(401, {"error": "unauthorized"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= _MAX_BODY:
                    raise ValueError
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict) or set(body) != {"value"}:
                    raise ValueError
                limits = self.server.data.set_codex_limit(body["value"])
            except (ValueError, UnicodeError):
                self._json(400, {"error": "invalid_limit"})
            except OSError:
                self._json(503, {"error": "storage_unavailable"})
            else:
                self._json(200, {"limits_v2": limits})
            return
        if self._control_v11_route("POST", parsed):
            return
        if self._control_route("POST", parsed):
            return
        if (key is None or parsed.path == "/v1/adapters/webhook/callback"
                or re.fullmatch(r"/v1/flows/[^/]+/run", parsed.path)):
            self._dispatch_post()
            return
        expected = self.server.write_token
        supplied = self.headers.get("X-Panel-Token", "")
        if not expected or not hmac.compare_digest(supplied.encode(), expected.encode()):
            self._json(401, {"error": "unauthorized"})
            return
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", key):
            self._json(400, {"error": "invalid_idempotency_key"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > _MAX_CONTROL_BODY:
                raise ValueError
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError
        except ValueError:
            self._json(400, {"error": "invalid_request"})
            return
        digest = hmac.new(expected.encode(), self.path.encode() + b"\0" + body,
                          hashlib.sha256).hexdigest()
        try:
            with self._idempotency_connect() as db:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT digest,instance,status,response FROM actions WHERE key=?",
                                 (key,)).fetchone()
                if row is None:
                    db.execute("INSERT INTO actions(key,digest,instance) VALUES(?,?,?)",
                               (key, digest, self.server.data._instance_id))
        except (OSError, sqlite3.Error):
            self._json(503, {"error": "idempotency_unavailable"})
            return
        if row is not None:
            old_digest, instance, status, response = row
            if not hmac.compare_digest(old_digest, digest):
                self._json(409, {"error": "idempotency_conflict"})
            elif status is None or (instance != self.server.data._instance_id
                                    and (parsed.path.startswith("/v1/approvals")
                                         or parsed.path.endswith("/takeover"))):
                self._json(409, {"error": "idempotency_uncertain"})
            else:
                self._json(status, json.loads(response))
            return
        self._idempotency_key = key
        self.rfile = io.BytesIO(body)
        try:
            self._dispatch_post()
        except Exception:
            self._idempotency_key = None
            self._json(503, {"error": "idempotency_uncertain"})

    def _dispatch_post(self):
        parsed = urlsplit(self.path)
        if parsed.path == "/mcp":
            if parsed.query:
                self._json(404, {"error": "not_found"})
                return
            self._mcp()
            return
        job_paths = {
            "/v1/jobs/claim": self.server.data.job_claim,
            "/v1/jobs/checkpoint": self.server.data.job_checkpoint,
            "/v1/jobs/result": self.server.data.job_result,
            "/v1/jobs/help": self.server.data.job_help,
        }
        operation = job_paths.get(parsed.path)
        if operation is not None:
            if parsed.query:
                self._json(404, {"error": "not_found"})
                return
            if not self._job_authorized():
                self._json(401, {"error": "unauthorized"})
                return
            try:
                body = self._job_body()
                result = operation(body)
            except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
                self._json(400, {"error": "invalid_request"})
                return
            except PermissionError:
                self._json(403, {"error": "lane_forbidden"})
                return
            except (RuntimeError, sqlite3.Error):
                self._json(503, {"error": "job_store_unavailable"})
                return
            if result is False:
                self._json(409, {"error": "lease_conflict"})
            else:
                self._json(200, {"claim": result} if parsed.path.endswith("/claim")
                            else {"help": result} if parsed.path == "/v1/jobs/help"
                            else {"accepted": True})
            return
        if self._flow_route("POST", parsed):
            return
        if parsed.path == "/v1/adapters/webhook/callback" and not parsed.query:
            adapter = self.server.webhook_adapter
            if adapter is None:
                self._json(404, {"error": "not_found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > _MAX_CALLBACK_BODY:
                    raise ValueError
                adapter.callback(self.rfile.read(length), self.headers.get("X-Adapter-Signature", ""))
            except PermissionError:
                self._json(401, {"error": "unauthorized"})
                return
            except (ValueError, TypeError, UnicodeError):
                self._json(400, {"error": "invalid_request"})
                return
            self._json(200, {"status": "accepted"})
            return
        prefix = "/v1/queue/"
        takeover_suffix = "/takeover"
        if parsed.path.startswith(prefix) and parsed.path.endswith(takeover_suffix):
            raw_id = parsed.path[len(prefix):-len(takeover_suffix)]
            if parsed.query or not raw_id or "/" in raw_id:
                self._json(404, {"error": "not_found"})
                return
            expected = self.server.write_token
            supplied = self.headers.get("X-Panel-Token", "")
            if not expected or not hmac.compare_digest(supplied.encode(), expected.encode()):
                self._json(401, {"error": "unauthorized"})
                return
            try:
                if re.search(r"%(?![0-9a-fA-F]{2})", raw_id):
                    raise ValueError
                job_id = unquote_to_bytes(raw_id).decode("utf-8")
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > _MAX_BODY:
                    raise ValueError
                body = json.loads(self.rfile.read(length))
                if (not isinstance(body, dict) or set(body) != {"lane"}
                        or not isinstance(body["lane"], str)):
                    raise ValueError
                if self.server.takeover is None:
                    self._json(503, {"error": "takeover_unavailable"})
                    return
                result = self.server.data.request_action(
                    "takeover", {"job_id": job_id, "lane": body["lane"]})
            except (ValueError, UnicodeDecodeError):
                self._json(400, {"error": "invalid_request"})
                return
            except OSError:
                self._json(503, {"error": "audit_unavailable"})
                return
            self._json(201, result)
            return
        suffix = "/control"
        if parsed.path.startswith(prefix) and parsed.path.endswith(suffix):
            raw_id = parsed.path[len(prefix):-len(suffix)]
            if parsed.query or not raw_id or "/" in raw_id:
                self._json(404, {"error": "not_found"})
                return
            if re.search(r"%(?![0-9a-fA-F]{2})", raw_id):
                self._json(400, {"error": "invalid_request"})
                return
            try:
                job_id = unquote_to_bytes(raw_id).decode("utf-8")
            except UnicodeDecodeError:
                self._json(400, {"error": "invalid_request"})
                return
            expected = self.server.write_token
            supplied = self.headers.get("X-Panel-Token", "")
            if (not expected or not hmac.compare_digest(
                    supplied.encode("utf-8"), expected.encode("utf-8"))):
                self._json(401, {"error": "unauthorized"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > _MAX_CONTROL_BODY:
                    raise ValueError
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict):
                    raise ValueError
                action = body.get("action")
                if action == "steer":
                    note = body.get("note")
                    if (set(body) != {"action", "note"} or not isinstance(note, str)
                            or not note.strip() or len(note) > 500):
                        raise ValueError
                elif action in ("pause", "resume"):
                    if set(body) != {"action"}:
                        raise ValueError
                    note = None
                else:
                    raise ValueError
            except (ValueError, UnicodeDecodeError):
                self._json(400, {"error": "invalid_request"})
                return
            result, error = self.server.data.control_job(job_id, action, note)
            errors = {"not_found": (404, "not_found"),
                      "conflict": (409, "control_conflict"),
                      "invalid_request": (400, "invalid_request"),
                      "unavailable": (503, "control_unavailable")}
            if error is not None:
                status, code = errors[error]
                self._json(status, {"error": code})
            else:
                self._json(200, result)
            return

        prefix = "/v1/approvals/"
        creating = parsed.path == "/v1/approvals" and not parsed.query
        if not creating and (not parsed.path.startswith(prefix) or not parsed.path[len(prefix):]):
            self._json(404, {"error": "not_found"})
            return
        raw_id = parsed.path[len(prefix):] if not creating else ""
        if parsed.query or "/" in raw_id:
            self._json(404, {"error": "not_found"})
            return
        if re.search(r"%(?![0-9a-fA-F]{2})", raw_id):
            self._json(400, {"error": "invalid_request"})
            return
        try:
            approval_id = unquote_to_bytes(raw_id).decode("utf-8")
        except UnicodeDecodeError:
            self._json(400, {"error": "invalid_request"})
            return
        expected = self.server.write_token
        supplied = self.headers.get("X-Panel-Token", "")
        if (not expected
                or not hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8"))):
            self._json(401, {"error": "unauthorized"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > _MAX_BODY:
                raise ValueError
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError
            if creating:
                if set(body) != {"kind", "target"} or body["kind"] == "takeover":
                    raise ValueError
                result = self.server.data.request_action(body["kind"], body["target"])
            else:
                if set(body) != {"action"} or body["action"] not in ("approve", "decline"):
                    raise ValueError
                action = body["action"]
        except (ValueError, json.JSONDecodeError, UnicodeDecodeError):
            self._json(400, {"error": "invalid_request"})
            return
        except OSError:
            self._json(503, {"error": "audit_unavailable"})
            return
        if creating:
            self._json(201, result)
            return
        service = self.server.flow_service
        if service is not None:
            try:
                controller_ids = {
                    item["id"] for item in service.approval_inbox()
                }
            except Exception:
                self._json(503, {"error": "approval_inbox_unavailable"})
                return
            if approval_id in controller_ids:
                try:
                    service.decide_approval(
                        approval_id, approve=action == "approve", proof=expected,
                    )
                except PermissionError:
                    self._json(403, {"error": "approval_not_verified"})
                except ValueError:
                    self._json(409, {"error": "approval_not_pending"})
                except Exception:
                    self._json(503, {"error": "approval_decision_unavailable"})
                else:
                    self._json(200, {
                        "id": approval_id,
                        "status": "approved" if action == "approve" else "declined",
                    })
                return
        result, error = self.server.data.decide_approval(
            approval_id, action, self.server.actions, self.server.takeover)
        if error == "not_found":
            self._json(404, {"error": "not_found"})
        elif error == "conflict":
            self._json(409, {"error": "approval_not_pending"})
        elif error == "owner_verifier_required":
            self._json(403, {"error": "owner_verifier_required"})
        else:
            self._json(200, result)

    def do_PUT(self):
        if self._flow_route("PUT", urlsplit(self.path)):
            return
        self._json(404, {"error": "not_found"})

    def do_DELETE(self):
        parsed = urlsplit(self.path)
        if self._control_v11_route("DELETE", parsed):
            return
        if self._control_route("DELETE", parsed):
            return
        if self._flow_route("DELETE", parsed):
            return
        self._json(404, {"error": "not_found"})

    def _events(self):
        listener = self.server.data.subscribe()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.flush()
        try:
            while True:
                try:
                    event = listener.get(timeout=15)
                except queue.Empty:
                    self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
                    continue
                payload = json.dumps(event, separators=(",", ":"))
                self.wfile.write(f"event: {event['type']}\ndata: {payload}\n\n".encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            self.server.data.unsubscribe(listener)


def create_server(*, host="localhost", port=8765, data=None, write_token=None, webhook_adapter=None, actions=None,
                  takeover=None, flow_store=None, flow_state_dir=None, flow_runner=None,
                  flow_dispatcher=None, flow_service=None, controller=None,
                 controller_dispatcher=None, control=None):
    """Create a local API server.

    Flow runner mutations are unavailable unless a ``flow_service`` or
    ``flow_dispatcher`` is injected. Dispatch must synchronously marshal work
    onto the runner/controller owner thread.
    Controller-backed swarm data and takeover require ``controller_dispatcher`` to
    synchronously marshal access onto the controller's owner thread.
    All write endpoints require the configured paired token.
    """
    if not isinstance(host, str) or host not in {"localhost", "127.0.0.1"}:
        raise ValueError("panel API must bind to localhost")
    token = write_token if write_token is not None else os.environ.get("PANEL_WRITE_TOKEN")
    panel_data = data or PanelData()
    if controller is not None:
        if controller_dispatcher is None:
            raise ValueError("controller_dispatcher is required for controller integration")
        dispatch = controller_dispatcher
        if panel_data._ledger_path is None:
            panel_data._ledger_path = controller.state_dir / "routing.jsonl"
            panel_data._measurements.ledger_path = panel_data._ledger_path
        panel_data.bind_controller(
            lambda: dispatch(controller.panel_jobs),
            controller.subscribe_panel,
        )
        if takeover is None:
            takeover = lambda target: dispatch(
                lambda: controller.takeover(target["job_id"], target["lane"])
            )
    control_store = control if control is not None else ControlStoreV11()
    if getattr(control_store, "_queue_provider", None) is None:
        control_store._queue_provider = panel_data.queue
    return PanelHTTPServer((host, port), panel_data, token, webhook_adapter,
                           actions, takeover, flow_store, flow_runner, flow_state_dir,
                           flow_dispatcher, flow_service, control_store)


def main():
    port = int(os.environ.get("PANEL_API_PORT", "8765"))
    state_home = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
    controller_state_dir = Path(os.environ.get(
        "PANEL_CONTROLLER_STATE_DIR", state_home / "opencode-panel" / "controller",
    ))
    flow_state_dir = Path(os.environ.get(
        "PANEL_FLOW_STATE_DIR", state_home / "opencode-panel" / "flows",
    ))
    write_token = os.environ.get("PANEL_WRITE_TOKEN")
    data = PanelData(controller_state_dir=controller_state_dir)
    from panel.controller import ControllerService
    approval_verifier = None
    if write_token:
        approval_verifier = lambda job_id, proof: (
            isinstance(job_id, str)
            and bool(re.fullmatch(r"[0-9a-fA-F-]{36}", job_id))
            and isinstance(proof, str)
            and hmac.compare_digest(proof.encode("utf-8"), write_token.encode("utf-8"))
        )
    def trigger_verifier(trigger, flow, context):
        del flow
        if not isinstance(context, dict) or set(context) != {"event_id"}:
            return None
        event_id = context["event_id"]
        if (not isinstance(event_id, str) or not event_id or len(event_id) > 256
                or any(ord(char) < 32 or ord(char) == 127 for char in event_id)):
            return None
        if trigger not in {"schedule", "webhook", "github_label", "folder_drop", "phone_state"}:
            return None
        return event_id

    def trigger_executor(trigger, context):
        del trigger, context
        return True

    service = ControllerService(
        controller_state_dir,
        flow_state_dir=flow_state_dir,
        stall_alert=data.flow_stall_alert,
        approval_verifier=approval_verifier,
        trigger_verifier=trigger_verifier,
        trigger_executor=trigger_executor,
    )
    server = create_server(
        port=port, data=data, write_token=write_token,
        flow_state_dir=flow_state_dir, flow_service=service,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
