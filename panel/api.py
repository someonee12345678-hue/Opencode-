"""Local, metadata-only HTTP API for panel interfaces."""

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
from uuid import uuid4

try:
    from factory.core.factory.control import controls_from_environment
except ModuleNotFoundError as exc:
    if exc.name != "factory.core":
        raise
    from factory.control import controls_from_environment
from panel.envelope import PHONE_HEARTBEAT_FIELDS, validate_phone_heartbeat_fields
from panel.ledger import Ledger
from panel.register import (
    LaneScoreStore,
    default_lane_score_path,
    load_register,
)
from panel.usage import GitHubUsage, LaneMeasurementUsage


_PRIVACY = {"kid", "micah", "public", "unknown"}
_STATUSES = {"queued", "running", "waiting", "done", "failed", "stalled"}
_MAX_BODY = 1024
_MAX_CONTROL_BODY = 8192
_MAX_CALLBACK_BODY = 1024 * 1024
_DAY = timedelta(days=1)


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
        self._controller_db = Path(state_dir) / "controller.sqlite3" if state_dir else None
        self._default_action_store = not bool(state_dir)
        self._idempotency_db = ((Path(state_dir) if state_dir
                                 else Path.home() / ".local" / "state" / "opencode-panel")
                                / "panel-actions.sqlite3")
        self._instance_id = str(uuid4())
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
        self._revision = 0
        self._listeners = set()
        self.set_nodes(nodes)
        self._jobs = [self._clean_job(item) for item in jobs]
        self._approvals = [self._clean_approval(item) for item in approvals]
        if usage:
            for item in usage:
                self.set_usage(item["lane"], item.get("used", "unknown"),
                               item.get("left", "unknown"))
        self.set_logs(logs)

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
        repo = job.get("target_repo")
        if privacy in {"public", "micah"} and isinstance(repo, str) and re.fullmatch(
                r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) and len(repo) <= 201:
            result["target_repo"] = repo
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
        return {
            "id": _text(approval.get("id"), "id"),
            "kind": _text(approval.get("kind"), "kind"),
            "privacy": privacy,
            "status": status,
            "requested_at": requested_at,
        }

    def set_nodes(self, nodes):
        cleaned = [self._clean_node(item) for item in nodes]
        with self._lock:
            self._nodes = cleaned
            self._changed()

    def _changed(self):
        self._revision += 1
        event = {"type": "queue_changed", "revision": self._revision}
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

    def request_action(self, kind, target):
        with self._lock:
            if kind == "lane_switch" and isinstance(target, dict) and set(target) == {"lane", "on"}:
                if not isinstance(target["on"], bool) or not any(
                        lane["name"] == target["lane"] for lane in self._lanes):
                    raise ValueError("invalid lane")
                privacy = "public"
            elif kind == "takeover" and isinstance(target, dict) and set(target) == {"job_id", "lane"}:
                jobs = [job for job in self._jobs if job["job_id"] == target["job_id"]]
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
                jobs = [job for job in self._jobs if job["job_id"] == job_id and job["status"] == "failed"]
                matching_jobs = [job for job in self._jobs if job["job_id"] == job_id]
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
            item = {"id": str(uuid4()), "kind": kind, "target": dict(target),
                    "privacy": privacy, "status": "pending", "requested_at": _utc_now().isoformat()}
            self._audit_action(item, "action_requested", "pending")
            self._approvals.append(item)
            self._changed()
            return dict(item)

    def decide_approval(self, approval_id, action, actions=None, takeover=None):
        with self._lock:
            for item in self._approvals:
                if item["id"] == approval_id:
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
        with self._lock:
            grouped = {lane["name"]: [] for lane in self._lanes}
            for job in self._jobs:
                lane = grouped.setdefault(job["lane"], [])
                item = {key: value for key, value in job.items() if key != "lane"}
                try:
                    control = self._controls.status(job["job_id"]) if self._controls else None
                except (OSError, sqlite3.Error):
                    control = None
                if control is not None:
                    item["control"] = control
                lane.append(item)
            return {"lanes": [{"lane": name, "jobs": jobs} for name, jobs in grouped.items()]}

    def lanes(self):
        with self._lock:
            return {"lanes": [{
                "name": item["name"],
                "provider": item["provider"],
                "target": item["target"],
                "on": item["on"],
                "abilities": dict(item["capabilities"]),
                "limits": dict(item["limits"]),
                "backup": item.get("backup"),
            } for item in self._lanes]}

    def approvals(self):
        with self._lock:
            return {"approvals": [dict(item) for item in self._approvals]}

    def usage(self):
        readings = {}
        for name, source in self._meters.items():
            try:
                readings[name] = source()
            except Exception:
                pass
        with self._lock:
            result = []
            for lane in self._lanes:
                if lane["name"] in readings:
                    result.append(readings[lane["name"]])
                    continue
                allowance = lane.get("limits", {}).get("daily_allowance", "unknown")
                if allowance == "unknown":
                    continue
                values = self._usage.get(lane["name"], {"used": "unknown", "left": "unknown"})
                result.append({
                    "lane": lane["name"],
                    "allowance": allowance,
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
            return {"items": items}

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
            reference = record.get("reference")
            if not isinstance(reference, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", reference):
                continue
            at = _parse_time(record.get("time"))
            if at is None or not since <= at <= now:
                continue
            items.setdefault(reference, {
                "id": reference,
                "privacy": record["privacy"],
                "state": "opened" if event == "pull_request_opened" else "recorded",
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


class PanelHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, data, write_token, webhook_adapter=None, actions=None,
                 takeover=None):
        self.data = data
        self.write_token = write_token
        self.webhook_adapter = webhook_adapter
        self.actions = actions
        self.takeover = takeover
        super().__init__(address, PanelRequestHandler)

    def handle_error(self, _request, _client_address):
        return


class PanelRequestHandler(BaseHTTPRequestHandler):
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

    def do_GET(self):
        parsed = urlsplit(self.path)
        static = {
            "/": ("ui/index.html", "text/html; charset=utf-8"),
            "/theme.css": ("ui/theme.css", "text/css; charset=utf-8"),
            "/app.js": ("ui/app.js", "text/javascript; charset=utf-8"),
            "/offline.js": ("ui/offline.js", "text/javascript; charset=utf-8"),
            "/service-worker.js": ("ui/service-worker.js", "text/javascript; charset=utf-8"),
        }
        fixtures = {"nodes", "queue", "approvals", "usage", "logs", "morning-report", "lanes", "stalled"}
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
            "/v1/approvals": self.server.data.approvals,
            "/v1/usage": self.server.data.usage,
            "/v1/stalled": self.server.data.stalled,
        }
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

    def do_POST(self):
        key = self.headers.get("Idempotency-Key")
        parsed = urlsplit(self.path)
        if key is None or parsed.path == "/v1/adapters/webhook/callback":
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
        result, error = self.server.data.decide_approval(
            approval_id, action, self.server.actions, self.server.takeover)
        if error == "not_found":
            self._json(404, {"error": "not_found"})
        elif error == "conflict":
            self._json(409, {"error": "approval_not_pending"})
        else:
            self._json(200, result)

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


def create_server(*, port=8765, data=None, write_token=None, webhook_adapter=None, actions=None,
                  takeover=None):
    """Create the local API server; writes require the configured paired token."""
    token = write_token if write_token is not None else os.environ.get("PANEL_WRITE_TOKEN")
    return PanelHTTPServer(("localhost", port), data or PanelData(), token, webhook_adapter,
                           actions, takeover)


def main():
    port = int(os.environ.get("PANEL_API_PORT", "8765"))
    server = create_server(port=port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
