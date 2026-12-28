"""Control-panel backend endpoints for app 0.9.10.

Adds the services / bots / connections / secrets / health / factory /
sandbox / savings endpoints the app GUI needs. State lives in small JSON
files under the user's state directory plus the factory ledger; nothing
is hard-required, so every endpoint answers even when a backend is down.
Secrets are stored on the phone with 0600 permissions and are never
logged, never returned, never committed.
"""

import json
import os
import re
import subprocess
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
_MAX_PREVIEW = 280
_HEARTBEAT_MAX_AGE = 600
_LAST_LEDGER = 200

_SERVICES = (
    ("panel", 8765),
    ("orchestrator", 8770),
    ("factory", 8085),
    ("door", 8766),
    ("bothub", 9131),
    ("bridge", None),
    ("job-worker", None),
    ("github-relay", None),
    ("gateway", None),
    ("watchdog-bridge", None),
    ("watchdoor", None),
    ("watchdog-intake", None),
    ("termux", None),
)

_LANE_STATUS_KEYS = ("paused", "banned", "blocked", "off")


def _utc_now_iso():
    return datetime.now(timezone.utc).isoformat()


def _read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _read_jsonl(path, limit=None):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return []
    lines = [line for line in text.splitlines() if line.strip()]
    if limit is not None:
        lines = lines[-limit:]
    result = []
    for line in lines:
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            result.append(item)
    return result


def _write_json_private(path, payload, *, private_dir=False):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if private_dir:
        info = path.parent.stat()
        if info.st_mode & 0o077:
            raise OSError("state directory must be private")
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, separators=(",", ":"))
            handle.write("\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


class ControlStore:
    """File-backed state for the 0.9.10 control endpoints."""

    def __init__(self, *, state_dir=None, register=None, overrides_path=None,
                 ledger_path=None, queue_state_path=None, inbox_dir=None,
                 sandbox_dir=None, actor=None, queue_provider=None,
                 preview_dir=None, audit_path=None, errors_path=None):
        state = Path(state_dir or os.environ.get(
            "PANEL_CONTROL_STATE_DIR",
            Path.home() / ".local" / "state" / "opencode-panel",
        ))
        self.state_dir = state
        self.heartbeat_dir = state / "heartbeats"
        self.preview_dir = Path(preview_dir or state / "bots")
        self.secrets_path = state / "secrets.json"
        self.connections_path = state / "connections.json"
        self.sandbox_dir = Path(sandbox_dir or state / "sandboxes")
        self.overrides_path = Path(overrides_path or (
            Path.home() / ".local" / "state" / "opencode-jobs" / "lane-overrides.json"
        ))
        factory_data = Path.home() / "factory" / "data"
        self.ledger_path = Path(ledger_path or factory_data / "ledger.jsonl")
        self.queue_state_path = Path(queue_state_path or factory_data / "queue_state.json")
        self.inbox_dir = Path(inbox_dir or factory_data / "inbox")
        self.audit_path = Path(audit_path) if audit_path else None
        self.errors_path = Path(errors_path) if errors_path else None
        self._register = register
        self._actor = actor
        self._queue_provider = queue_provider
        self._lock = threading.Lock()

    # -- services ---------------------------------------------------------

    def services(self):
        now = datetime.now(timezone.utc).timestamp()
        result = []
        for name, port in _SERVICES:
            entry = {"name": name, "port": port, "status": "down",
                     "last_heartbeat": None}
            beat = _read_json(self.heartbeat_dir / f"{name}.json")
            if isinstance(beat, dict):
                stamp = beat.get("at") or beat.get("time")
                if isinstance(stamp, str):
                    entry["last_heartbeat"] = stamp
                    try:
                        when = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
                        if when.tzinfo is None:
                            when = when.replace(tzinfo=timezone.utc)
                        if (now - when.timestamp()) <= _HEARTBEAT_MAX_AGE:
                            entry["status"] = "up"
                    except ValueError:
                        pass
            result.append(entry)
        return {"services": result}

    def service_action(self, name, action):
        if not any(item[0] == name for item in _SERVICES):
            return 404, {"error": "unknown_service"}
        if action not in ("start", "stop", "restart"):
            return 400, {"error": "invalid_action"}
        actor = self._actor or self._default_actor
        try:
            actor(name, action)
        except OSError:
            return 503, {"error": "service_action_unavailable"}
        return 202, {"service": name, "action": action, "accepted": True}

    @staticmethod
    def _default_actor(name, action):
        script = f"panel-service {action} {name}"
        subprocess.run(
            ["/data/data/com.termux/files/usr/bin/am", "broadcast",
             "-a", "com.termux.RUN_COMMAND",
             "--es", "com.termux.RUN_COMMAND_PATH",
             "/data/data/com.termux/files/usr/bin/bash",
             "--es", "com.termux.RUN_COMMAND_ARGUMENTS", script],
            check=True, timeout=10,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

    # -- bots -------------------------------------------------------------

    def _lanes(self):
        if self._register is not None:
            return self._register
        return _read_json(Path(__file__).resolve().parent / "register.json") or {}

    def bots(self):
        lanes = self._lanes()
        names = [lane.get("name") for lane in lanes.get("lanes", [])
                 if isinstance(lane, dict) and isinstance(lane.get("name"), str)]
        overrides = _read_json(self.overrides_path) or {}
        if not isinstance(overrides, dict):
            overrides = {}
        containers = self._sandbox_count()
        connections = self._connections()
        result = []
        for name in names:
            status, why = "running", None
            for key in _LANE_STATUS_KEYS:
                block = overrides.get(key)
                if isinstance(block, dict) and name in block:
                    detail = block[name]
                    reason = (detail.get("why") if isinstance(detail, dict)
                              else None) or "set by owner"
                    status, why = key if key != "off" else "off", reason
                    break
            else:
                lane = next((item for item in lanes.get("lanes", [])
                             if isinstance(item, dict) and item.get("name") == name),
                            None)
                if lane is not None and lane.get("on") is False:
                    status, why = "off", "lane is off"
            preview = self._preview(name)
            lane_connections = [
                item for item in connections
                if item.get("bot") in (None, name)
            ]
            result.append({
                "id": name,
                "status": status,
                "why": why,
                "where": (next((item.get("target") for item in lanes.get("lanes", [])
                                if isinstance(item, dict) and item.get("name") == name),
                               "unknown")),
                "provider": next((item.get("provider") for item in lanes.get("lanes", [])
                                  if isinstance(item, dict) and item.get("name") == name),
                                 "unknown"),
                "backup": next((item.get("backup") for item in lanes.get("lanes", [])
                                if isinstance(item, dict) and item.get("name") == name),
                               None),
                "container": preview.get("container"),
                "connections_count": len(lane_connections),
                "permissions": preview.get("permissions", []),
            })
        return {"bots": result, "containers_total": containers,
                "connections_total": len(connections)}

    def preview(self, bot_id):
        if not _ID.fullmatch(bot_id or ""):
            return 400, {"error": "invalid_bot_id"}
        known = [lane.get("name") for lane in self._lanes().get("lanes", [])
                 if isinstance(lane, dict)]
        if bot_id not in known:
            return 404, {"error": "unknown_bot"}
        preview = self._preview(bot_id)
        current = None
        if self._queue_provider is not None:
            try:
                queue = self._queue_provider() or {}
                for lane in queue.get("lanes", []):
                    if lane.get("lane") == bot_id and lane.get("jobs"):
                        current = lane["jobs"][0]
                        break
            except Exception:
                current = None
        return 200, {
            "bot": bot_id,
            "current_job": current,
            "last_reply": preview.get("last_reply"),
            "notes_path": preview.get("notes_path"),
            "touched": preview.get("touched"),
            "permissions": preview.get("permissions", []),
        }

    def _preview(self, bot_id):
        data = _read_json(self.preview_dir / f"{bot_id}.json")
        if not isinstance(data, dict):
            return {}
        reply = data.get("last_reply")
        if isinstance(reply, str) and len(reply) > _MAX_PREVIEW:
            data["last_reply"] = reply[:_MAX_PREVIEW]
        permissions = data.get("permissions")
        if not isinstance(permissions, list):
            data["permissions"] = []
        return data

    # -- connections & secrets -------------------------------------------

    def _connections(self):
        data = _read_json(self.connections_path)
        if not isinstance(data, dict):
            return []
        items = data.get("connections")
        return [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []

    def connections(self):
        known = [
            {"name": "door", "port": 8766},
            {"name": "panel", "port": 8765},
            {"name": "orchestrator", "port": 8770},
            {"name": "bothub", "port": 9131},
            {"name": "mcp", "port": None},
            {"name": "github-relay", "port": None},
            {"name": "gmail-watcher", "port": None},
        ]
        status = {item["name"]: item["status"] for item in self.services()["services"]}
        for item in known:
            item["status"] = status.get(item["name"], "down")
        items = self._connections()
        for item in items:
            item.pop("key", None)
        return {"connections": known + items}

    def create_connection(self, body):
        if not isinstance(body, dict):
            return 400, {"error": "invalid_request"}
        provider = body.get("provider")
        base_url = body.get("base_url")
        secret_name = body.get("secret_name")
        if not all(isinstance(item, str) and item for item in (provider, base_url, secret_name)):
            return 400, {"error": "invalid_request"}
        if not _ID.fullmatch(secret_name) or len(base_url) > 500 or len(provider) > 100:
            return 400, {"error": "invalid_request"}
        secrets = self._secrets()
        if secret_name not in secrets:
            return 400, {"error": "unknown_secret"}
        with self._lock:
            data = _read_json(self.connections_path)
            data = data if isinstance(data, dict) else {}
            items = data.get("connections")
            items = items if isinstance(items, list) else []
            items = [item for item in items if item.get("name") != secret_name]
            items.append({"name": secret_name, "provider": provider,
                          "base_url": base_url, "bot": body.get("bot")
                          if isinstance(body.get("bot"), str) else None,
                          "created": _utc_now_iso()})
            _write_json_private(self.connections_path, {"connections": items}, private_dir=True)
        return 201, {"connection": {"name": secret_name, "provider": provider,
                                    "base_url": base_url}}

    def _secrets(self):
        data = _read_json(self.secrets_path)
        if not isinstance(data, dict):
            return {}
        items = data.get("secrets")
        return items if isinstance(items, dict) else {}

    def secrets(self):
        items = self._secrets()
        return {"secrets": [{"name": name, "created": item.get("created")}
                            for name, item in sorted(items.items())]}

    def put_secret(self, body):
        if not isinstance(body, dict):
            return 400, {"error": "invalid_request"}
        name, value = body.get("name"), body.get("value")
        if not isinstance(name, str) or not _ID.fullmatch(name):
            return 400, {"error": "invalid_request"}
        if not isinstance(value, str) or not value or len(value) > 4096:
            return 400, {"error": "invalid_request"}
        with self._lock:
            items = self._secrets()
            existed = name in items
            items[name] = {"value": value, "created": _utc_now_iso()}
            _write_json_private(self.secrets_path, {"secrets": items}, private_dir=True)
        return (200 if existed else 201), {"name": name, "rotated": existed}

    def delete_secret(self, name):
        if not _ID.fullmatch(name or ""):
            return 400, {"error": "invalid_request"}
        with self._lock:
            items = self._secrets()
            if name not in items:
                return 404, {"error": "not_found"}
            del items[name]
            _write_json_private(self.secrets_path, {"secrets": items}, private_dir=True)
        return 200, {"name": name, "deleted": True}

    # -- health history ---------------------------------------------------

    def health_history(self):
        events = []
        if self.audit_path is not None:
            for item in _read_jsonl(self.audit_path, limit=_LAST_LEDGER):
                events.append({"at": item.get("at"), "bot": item.get("bot"),
                               "tool": item.get("tool"), "kind": "tool_use",
                               "detail": item.get("detail")})
        for item in _read_jsonl(self.ledger_path, limit=_LAST_LEDGER):
            events.append({"at": item.get("at"), "job": item.get("job"),
                           "kind": "ledger", "state": item.get("state"),
                           "detail": item.get("detail")})
        errors = []
        if self.errors_path is not None:
            for item in _read_jsonl(self.errors_path, limit=_LAST_LEDGER):
                errors.append({"id": item.get("id"), "at": item.get("at"),
                               "source": item.get("source"),
                               "message": item.get("message"),
                               "open": item.get("open") is True})
        return {"events": events, "errors": errors,
                "open_errors": sum(1 for item in errors if item["open"])}

    # -- factory ----------------------------------------------------------

    def factory_queue(self):
        data = _read_json(self.queue_state_path)
        if not isinstance(data, dict):
            return {"queue": [], "candidates": []}
        queue = data.get("queue")
        candidates = data.get("best_of_n", data.get("candidates"))
        return {"queue": queue if isinstance(queue, list) else [],
                "candidates": candidates if isinstance(candidates, list) else []}

    def factory_ledger(self, tail):
        return {"ledger": _read_jsonl(self.ledger_path, limit=tail)[:tail]}

    def send_job(self, body):
        if not isinstance(body, dict):
            return 400, {"error": "invalid_request"}
        text, target = body.get("text"), body.get("target", "generic")
        if not isinstance(text, str) or not text or len(text) > 8000:
            return 400, {"error": "invalid_request"}
        if not isinstance(target, str) or not _ID.fullmatch(target):
            return 400, {"error": "invalid_request"}
        job_id = body.get("id")
        if job_id is None:
            job_id = datetime.now(timezone.utc).strftime("job-%Y%m%dT%H%M%S%fZ")
        if not isinstance(job_id, str) or not _ID.fullmatch(job_id):
            return 400, {"error": "invalid_request"}
        try:
            self.inbox_dir.mkdir(parents=True, exist_ok=True)
            path = self.inbox_dir / f"{job_id}.json"
            if path.exists():
                return 409, {"error": "duplicate_job"}
            _write_json_private(path, {"id": job_id, "text": text, "target": target})
        except OSError:
            return 503, {"error": "factory_unavailable"}
        return 202, {"id": job_id, "queued": True, "target": target}

    # -- sandboxes --------------------------------------------------------

    def _sandbox_path(self, name):
        return self.sandbox_dir / f"{name}.json"

    def _sandbox_count(self):
        try:
            return len([item for item in self.sandbox_dir.glob("*.json")])
        except OSError:
            return 0

    def sandboxes(self):
        result = []
        try:
            paths = sorted(self.sandbox_dir.glob("*.json"))
        except OSError:
            paths = []
        for path in paths:
            data = _read_json(path)
            if isinstance(data, dict) and isinstance(data.get("name"), str):
                result.append(data)
        return {"sandboxes": result, "total": len(result)}

    def sandbox_action(self, name, action, body):
        if not _ID.fullmatch(name or ""):
            return 400, {"error": "invalid_sandbox"}
        if action not in ("clone", "rebuild", "snapshot", "rollback", "assign"):
            return 400, {"error": "invalid_action"}
        body = body if isinstance(body, dict) else {}
        target = name
        with self._lock:
            data = _read_json(self._sandbox_path(name))
            if action == "clone":
                destination = body.get("name")
                if not isinstance(destination, str) or not _ID.fullmatch(destination):
                    return 400, {"error": "invalid_sandbox"}
                if destination == name:
                    return 400, {"error": "invalid_sandbox"}
                origin = _read_json(self._sandbox_path(name))
                if not isinstance(origin, dict):
                    return 404, {"error": "unknown_sandbox"}
                if self._sandbox_path(destination).exists():
                    return 409, {"error": "sandbox_exists"}
                data = dict(origin)
                data["name"] = destination
                data["cloned_from"] = name
                data["created"] = _utc_now_iso()
                target = destination
            elif action in ("rebuild", "snapshot", "rollback", "assign"):
                if not isinstance(data, dict):
                    return 404, {"error": "unknown_sandbox"}
                if action == "assign":
                    agent = body.get("agent")
                    if not isinstance(agent, str) or not agent.strip():
                        return 400, {"error": "invalid_request"}
                    data["agent"] = agent.strip()
                    data["assigned_at"] = _utc_now_iso()
                elif action == "rebuild":
                    data["last_test"] = None
                    data["last_build"] = None
                    data["rebuilt_at"] = _utc_now_iso()
                elif action == "snapshot":
                    snapshot = body.get("snapshot")
                    if not isinstance(snapshot, str) or not _ID.fullmatch(snapshot):
                        return 400, {"error": "invalid_request"}
                    data["snapshot"] = snapshot
                    data["snapshot_at"] = _utc_now_iso()
                else:
                    if not data.get("snapshot"):
                        return 409, {"error": "no_snapshot"}
                    data["rolled_back_to"] = data["snapshot"]
                    data["rolled_back_at"] = _utc_now_iso()
            else:
                return 400, {"error": "invalid_action"}
            data["updated"] = _utc_now_iso()
            try:
                _write_json_private(self._sandbox_path(target), data)
            except OSError:
                return 503, {"error": "sandbox_store_unavailable"}
        return 200, {"sandbox": data}

    def delete_sandbox(self, name):
        if not _ID.fullmatch(name or ""):
            return 400, {"error": "invalid_sandbox"}
        with self._lock:
            path = self._sandbox_path(name)
            if not path.exists():
                return 404, {"error": "unknown_sandbox"}
            try:
                path.unlink()
            except OSError:
                return 503, {"error": "sandbox_store_unavailable"}
        return 200, {"deleted": name, "ok": True}

    def create_sandbox(self, body):
        if not isinstance(body, dict):
            return 400, {"error": "invalid_request"}
        name = body.get("name")
        if not isinstance(name, str) or not _ID.fullmatch(name):
            return 400, {"error": "invalid_sandbox"}
        with self._lock:
            if self._sandbox_path(name).exists():
                return 409, {"error": "sandbox_exists"}
            data = {
                "name": name,
                "purpose": body.get("purpose") if isinstance(body.get("purpose"), str) else None,
                "profile": body.get("profile") if isinstance(body.get("profile"), str) else None,
                "agent": body.get("agent") if isinstance(body.get("agent"), str) else None,
                "egress": body.get("egress") if isinstance(body.get("egress"), list) else [],
                "redaction": bool(body.get("redaction")),
                "snapshot": None,
                "last_test": None,
                "last_build": None,
                "cost": 0,
                "created": _utc_now_iso(),
            }
            try:
                _write_json_private(self._sandbox_path(name), data)
            except OSError:
                return 503, {"error": "sandbox_store_unavailable"}
        return 201, {"sandbox": data}

    # -- savings ----------------------------------------------------------

    def savings(self):
        per_job = {}
        per_bot = {}
        series = []
        for item in _read_jsonl(self.ledger_path):
            tokens = item.get("tokens")
            if isinstance(tokens, int) and tokens >= 0:
                job = item.get("job") if isinstance(item.get("job"), str) else "unknown"
                bot = item.get("bot") if isinstance(item.get("bot"), str) else "unknown"
                per_job[job] = per_job.get(job, 0) + tokens
                per_bot[bot] = per_bot.get(bot, 0) + tokens
                day = (item.get("at") or "")[:10]
                series.append({"at": item.get("at"), "job": job, "bot": bot,
                               "tokens": tokens})
                if day:
                    series[-1]["day"] = day
                continue
            # Metered factory entries: state "tokens", detail is a JSON blob
            # of byte/token counts written by the switchboard savings meter.
            if item.get("state") != "tokens":
                continue
            try:
                detail = json.loads(item.get("detail") or "")
            except ValueError:
                continue
            if not isinstance(detail, dict):
                continue
            sent = detail.get("out_tokens")
            raw = detail.get("in_tokens")
            if not isinstance(sent, int) or sent < 0:
                continue
            job = item.get("job") if isinstance(item.get("job"), str) else "unknown"
            per_job[job] = per_job.get(job, 0) + sent
            per_bot["factory"] = per_bot.get("factory", 0) + sent
            series.append({"at": item.get("at"), "job": job, "bot": "factory",
                           "tokens": sent, "raw_tokens": raw})
            if item.get("at"):
                series[-1]["day"] = item["at"][:10]
        return {"total_tokens": sum(per_job.values()),
                "per_job": per_job, "per_bot": per_bot, "series": series}


class ControlRouter:
    """Mixin for PanelRequestHandler: routes 0.9.10 control endpoints."""

    def _control_route(self, method, parsed):
        control = getattr(self.server, "control", None)
        if control is None:
            return False
        path = parsed.path
        if method == "GET":
            table = {
                "/v1/services": control.services,
                "/v1/bots": control.bots,
                "/v1/connections": control.connections,
                "/v1/secrets": control.secrets,
                "/v1/health-history": control.health_history,
                "/v1/factory/queue": control.factory_queue,
                "/v1/sandboxes": control.sandboxes,
                "/v1/savings": control.savings,
            }
            getter = table.get(path)
            if getter is not None:
                if parsed.query:
                    self._json(400, {"error": "invalid_request"})
                    return True
                try:
                    self._json(200, getter())
                except OSError:
                    self._json(503, {"error": "control_store_unavailable"})
                return True
            if path == "/v1/factory/ledger":
                if parsed.query:
                    query = _parse_qs(parsed)
                    if (set(query) - {"tail"} or len(query.get("tail", ["200"])) != 1
                            or not query["tail"][0].isdecimal()
                            or not 1 <= int(query["tail"][0]) <= 5000):
                        self._json(400, {"error": "invalid_tail"})
                        return True
                    tail = int(query["tail"][0])
                else:
                    tail = 200
                self._json(200, control.factory_ledger(tail))
                return True
            if path.startswith("/v1/bots/") and path.endswith("/preview"):
                if parsed.query:
                    self._json(400, {"error": "invalid_request"})
                    return True
                bot_id = path[len("/v1/bots/"):-len("/preview")]
                status, payload = control.preview(bot_id)
                self._json(status, payload)
                return True
            return False
        if method in ("POST", "DELETE") and parsed.query:
            handled = (path.startswith("/v1/services/") or path == "/v1/connections"
                       or path == "/v1/secrets" or path == "/v1/factory/job"
                       or path == "/v1/sandboxes"
                       or path.startswith("/v1/sandboxes/")
                       or path.startswith("/v1/secrets/"))
            if handled:
                self._json(400, {"error": "invalid_request"})
                return True
            return False
        if method == "POST":
            if not (path.startswith("/v1/services/") or path == "/v1/connections"
                    or path == "/v1/secrets" or path == "/v1/factory/job"
                    or path == "/v1/sandboxes" or path.startswith("/v1/sandboxes/")):
                return False
            if not self._flow_authorized():
                self._json(401, {"error": "unauthorized"})
                return True
            if path.startswith("/v1/services/"):
                parts = path[len("/v1/services/"):].split("/")
                if len(parts) != 2:
                    self._json(404, {"error": "not_found"})
                    return True
                status, payload = control.service_action(parts[0], parts[1])
                self._json(status, payload)
                return True
            body = self._control_body()
            if body is None:
                self._json(400, {"error": "invalid_request"})
                return True
            if path == "/v1/connections":
                status, payload = control.create_connection(body)
            elif path == "/v1/secrets":
                status, payload = control.put_secret(body)
            elif path == "/v1/factory/job":
                status, payload = control.send_job(body)
            elif path == "/v1/sandboxes":
                status, payload = control.create_sandbox(body)
            elif path.startswith("/v1/sandboxes/"):
                parts = path[len("/v1/sandboxes/"):].split("/")
                if len(parts) != 2:
                    self._json(404, {"error": "not_found"})
                    return True
                status, payload = control.sandbox_action(parts[0], parts[1], body)
            else:
                return False
            self._json(status, payload)
            return True
        if method == "DELETE":
            if path.startswith("/v1/sandboxes/"):
                if not self._flow_authorized():
                    self._json(401, {"error": "unauthorized"})
                    return True
                status, payload = control.delete_sandbox(
                    path[len("/v1/sandboxes/"):])
                self._json(status, payload)
                return True
            if not path.startswith("/v1/secrets/"):
                return False
            if not self._flow_authorized():
                self._json(401, {"error": "unauthorized"})
                return True
            status, payload = control.delete_secret(path[len("/v1/secrets/"):])
            self._json(status, payload)
            return True
        return False

    def _control_body(self):
        if self.headers.get("Transfer-Encoding"):
            raise ValueError
        raw = self.headers.get("Content-Length")
        if raw is None or not raw.isdecimal():
            return None
        length = int(raw)
        if length <= 0 or length > 8192:
            return None
        try:
            body = json.loads(self.rfile.read(length))
        except (ValueError, UnicodeDecodeError):
            return None
        return body if isinstance(body, dict) else None


def _parse_qs(parsed):
    from urllib.parse import parse_qs
    return parse_qs(parsed.query, keep_blank_values=True)
