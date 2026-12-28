"""Control-panel backend for 0.9.11 (Micah's 28 Dec list).

Everything here extends the 0.9.10 ControlStore without changing it:

- auto-on master state (settings.json, master "on" by default)
- the API router: generated base URL + key per client, model/website choices
- remote-control / share clients: share, send, recv, combined + instructions
- service docs tree (general -> detail -> granular) per service
- alerts: triggers (email bot-detect, error code) + email addresses
- job tray: queued jobs with a chosen bot, attachments, history, archive,
  and the auto-download area (files bots send back)
- sandbox detail pane + lifecycle (close, cleanup, delete)
- health statistics (per-site clients, timers, error codes)
- the scorecard (global memory rules + optimisation checks)

No network calls, no secrets in logs; state stays 0600 under the state dir.
"""

import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from panel.control_api import ControlStore, _ID, _read_json, _read_jsonl, _write_json_private, _utc_now_iso

SHARE_MODES = ("share", "send", "recv", "combined")
ALERT_KINDS = ("email_bot_detect", "error_code")
TRAY_STATES = ("waiting", "running", "done", "cancelled")

# The websites a client can be routed to.  ``protocols`` lists what each can speak.
MODELS = (
    {"id": "qwen", "label": "Qwen", "site": "qwen.ai", "protocols": ["openai-chat", "sse"]},
    {"id": "deepseek", "label": "DeepSeek", "site": "chat.deepseek.com", "protocols": ["openai-chat", "sse"]},
    {"id": "hermes", "label": "Hermes", "site": "hermes-agent", "protocols": ["openai-chat", "sse"]},
    {"id": "muse", "label": "Muse", "site": "muse", "protocols": ["openai-chat", "sse"]},
    {"id": "chatgpt", "label": "ChatGPT", "site": "chatgpt.com", "protocols": ["openai-chat"]},
    {"id": "claude", "label": "Claude", "site": "claude.ai", "protocols": ["openai-chat", "sse"]},
    {"id": "gemini", "label": "Gemini", "site": "gemini.google.com", "protocols": ["openai-chat"]},
)


def _slug(value):
    return re.sub(r"[^a-z0-9_-]+", "-", str(value or "").strip().lower()).strip("-")[:40]


class ControlStoreV11(ControlStore):
    """0.9.10 store plus the 0.9.11 screens' state."""

    def __init__(self, *, downloads_dir=None, rules_path=None, **kwargs):
        super().__init__(**kwargs)
        self.settings_path = self.state_dir / "settings.json"
        self.api_clients_path = self.state_dir / "api-clients.json"
        self.share_clients_path = self.state_dir / "share-clients.json"
        self.alerts_path = self.state_dir / "alerts.json"
        self.tray_dir = self.state_dir / "tray"
        self.tray_jobs_path = self.tray_dir / "jobs.json"
        self.tray_archive_path = self.tray_dir / "archive.json"
        self.tray_files_path = self.tray_dir / "files.json"
        self.downloads_dir = Path(downloads_dir or os.environ.get(
            "PANEL_DOWNLOADS_DIR", Path.home() / "storage" / "downloads"))
        self.rules_path = Path(rules_path or os.environ.get(
            "PANEL_RULES_PATH", Path(__file__).resolve().parent.parent / "memory" / "RULES.md"))

    # -- small helpers ----------------------------------------------------

    def _list(self, path, key):
        data = _read_json(path)
        if not isinstance(data, dict):
            return []
        items = data.get(key)
        return [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []

    def _save_list(self, path, key, items):
        _write_json_private(path, {key: items}, private_dir=True)

    # -- master state (auto-on) ------------------------------------------

    def app_state(self):
        data = _read_json(self.settings_path)
        data = data if isinstance(data, dict) else {}
        return {
            "master": "on" if data.get("master", "on") != "off" else "off",
            "auto_on": True,
            "internet_url": data.get("internet_url") if isinstance(data.get("internet_url"), str) else None,
            "base_url": self._base_url(),
        }

    def _base_url(self):
        data = _read_json(self.settings_path)
        if isinstance(data, dict) and isinstance(data.get("internet_url"), str) and data["internet_url"].strip():
            return data["internet_url"].strip().rstrip("/")
        return "http://127.0.0.1:8765"

    def set_state(self, body):
        if not isinstance(body, dict):
            return 400, {"error": "invalid_request"}
        data = _read_json(self.settings_path)
        data = data if isinstance(data, dict) else {}
        if "master" in body:
            if body["master"] not in ("on", "off"):
                return 400, {"error": "invalid_request"}
            data["master"] = body["master"]
        if "internet_url" in body:
            url = body["internet_url"]
            if url is None or url == "":
                data.pop("internet_url", None)
            elif isinstance(url, str) and len(url) <= 300 and re.match(r"^https?://", url):
                data["internet_url"] = url.rstrip("/")
            else:
                return 400, {"error": "invalid_request"}
        _write_json_private(self.settings_path, data, private_dir=True)
        return 200, self.app_state()

    # -- API router: clients, generated base URL, model choice -----------

    def api_models(self):
        return {"models": [dict(item) for item in MODELS]}

    def api_clients(self):
        items = self._list(self.api_clients_path, "clients")
        return {"clients": items, "base_url": self._base_url()}

    def create_api_client(self, body):
        if not isinstance(body, dict):
            return 400, {"error": "invalid_request"}
        name = _slug(body.get("name"))
        if not name or not _ID.fullmatch(name):
            return 400, {"error": "invalid_client"}
        model = body.get("model")
        if model is not None and model not in [item["id"] for item in MODELS]:
            return 400, {"error": "unknown_model"}
        with self._lock:
            items = self._list(self.api_clients_path, "clients")
            if any(item.get("name") == name for item in items):
                return 409, {"error": "client_exists"}
            token = os.urandom(16).hex()
            client = {
                "name": name,
                "api_key": token,
                "model": model,
                "protocol": body.get("protocol") if isinstance(body.get("protocol"), str) else "openai-chat",
                "custom": body.get("custom") if isinstance(body.get("custom"), dict) else {},
                "generated_url": f"{self._base_url()}/v1/api/{name}",
                "created": _utc_now_iso(),
            }
            items.append(client)
            self._save_list(self.api_clients_path, "clients", items)
        return 201, {"client": client}

    def route_api_client(self, name, body):
        if not isinstance(body, dict) or body.get("model") not in [item["id"] for item in MODELS]:
            return 400, {"error": "unknown_model"}
        with self._lock:
            items = self._list(self.api_clients_path, "clients")
            for item in items:
                if item.get("name") == name:
                    item["model"] = body["model"]
                    if isinstance(body.get("custom"), dict):
                        item["custom"] = body["custom"]
                    item["routed_at"] = _utc_now_iso()
                    self._save_list(self.api_clients_path, "clients", items)
                    return 200, {"client": item}
        return 404, {"error": "not_found"}

    def delete_api_client(self, name):
        with self._lock:
            items = self._list(self.api_clients_path, "clients")
            kept = [item for item in items if item.get("name") != name]
            if len(kept) == len(items):
                return 404, {"error": "not_found"}
            self._save_list(self.api_clients_path, "clients", kept)
        return 200, {"name": name, "deleted": True}

    # -- remote control / share clients ----------------------------------

    def share_clients(self):
        return {"clients": self._list(self.share_clients_path, "clients"), "modes": list(SHARE_MODES)}

    def add_share_client(self, body):
        if not isinstance(body, dict):
            return 400, {"error": "invalid_request"}
        name = _slug(body.get("name"))
        mode = body.get("mode", "share")
        if not name or mode not in SHARE_MODES:
            return 400, {"error": "invalid_request"}
        instructions = body.get("instructions")
        if instructions is not None and (not isinstance(instructions, str) or len(instructions) > 4000):
            return 400, {"error": "invalid_request"}
        with self._lock:
            items = self._list(self.share_clients_path, "clients")
            items = [item for item in items if item.get("name") != name]
            items.append({"name": name, "mode": mode, "instructions": instructions or "",
                          "created": _utc_now_iso()})
            self._save_list(self.share_clients_path, "clients", items)
        return 201, {"client": items[-1], "modes": list(SHARE_MODES)}

    def delete_share_client(self, name):
        with self._lock:
            items = self._list(self.share_clients_path, "clients")
            kept = [item for item in items if item.get("name") != name]
            if len(kept) == len(items):
                return 404, {"error": "not_found"}
            self._save_list(self.share_clients_path, "clients", kept)
        return 200, {"name": name, "deleted": True}

    # -- alerts: emails + triggers ---------------------------------------

    def _alerts(self):
        data = _read_json(self.alerts_path)
        data = data if isinstance(data, dict) else {}
        emails = data.get("emails") if isinstance(data.get("emails"), list) else []
        rules = data.get("rules") if isinstance(data.get("rules"), list) else []
        recent = data.get("recent") if isinstance(data.get("recent"), list) else []
        return {"emails": emails, "rules": rules, "recent": recent}

    def alerts(self):
        data = self._alerts()
        # Error codes already recorded (adopted from the factory ledger).
        codes = [item for item in _read_jsonl(self.ledger_path, limit=200)
                 if item.get("state") in ("error", "failed") or item.get("error")]
        data["error_codes"] = [{"at": item.get("at"), "job": item.get("job"),
                                "code": item.get("error") or item.get("detail")}
                               for item in codes[-20:]]
        data["kinds"] = list(ALERT_KINDS)
        return data

    def add_alert_email(self, body):
        if not isinstance(body, dict):
            return 400, {"error": "invalid_request"}
        email = str(body.get("email") or "").strip()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(email) > 200:
            return 400, {"error": "invalid_email"}
        with self._lock:
            data = self._alerts()
            if email not in data["emails"]:
                data["emails"].append(email)
            _write_json_private(self.alerts_path, data, private_dir=True)
        return 200, {"emails": data["emails"]}

    def delete_alert_email(self, email):
        with self._lock:
            data = self._alerts()
            if email not in data["emails"]:
                return 404, {"error": "not_found"}
            data["emails"] = [item for item in data["emails"] if item != email]
            _write_json_private(self.alerts_path, data, private_dir=True)
        return 200, {"emails": data["emails"]}

    def add_alert_rule(self, body):
        if not isinstance(body, dict) or body.get("kind") not in ALERT_KINDS:
            return 400, {"error": "invalid_request"}
        value = body.get("value")
        if not isinstance(value, str) or not value or len(value) > 200:
            return 400, {"error": "invalid_request"}
        with self._lock:
            data = self._alerts()
            rule = {"id": f"rule-{int(time.time() * 1000)}", "kind": body["kind"],
                    "value": value, "enabled": body.get("enabled", True) is not False,
                    "created": _utc_now_iso()}
            data["rules"].append(rule)
            _write_json_private(self.alerts_path, data, private_dir=True)
        return 201, {"rule": rule}

    def delete_alert_rule(self, rule_id):
        with self._lock:
            data = self._alerts()
            kept = [item for item in data["rules"] if item.get("id") != rule_id]
            if len(kept) == len(data["rules"]):
                return 404, {"error": "not_found"}
            data["rules"] = kept
            _write_json_private(self.alerts_path, data, private_dir=True)
        return 200, {"id": rule_id, "deleted": True}

    def trigger_alert(self, body):
        if not isinstance(body, dict) or body.get("kind") not in ALERT_KINDS:
            return 400, {"error": "invalid_request"}
        message = body.get("message") if isinstance(body.get("message"), str) else body.get("value", "")
        with self._lock:
            data = self._alerts()
            entry = {"at": _utc_now_iso(), "kind": body["kind"],
                     "value": body.get("value") if isinstance(body.get("value"), str) else None,
                     "message": message[:400]}
            data["recent"].append(entry)
            data["recent"] = data["recent"][-100:]
            _write_json_private(self.alerts_path, data, private_dir=True)
        return 201, {"alert": entry, "emails": data["emails"]}

    # -- job tray ---------------------------------------------------------

    def _tray_jobs(self):
        return self._list(self.tray_jobs_path, "jobs")

    def _tray_save(self, jobs):
        self._save_list(self.tray_jobs_path, "jobs", jobs)

    def tray(self):
        jobs = self._tray_jobs()
        return {"jobs": jobs,
                "waiting": sum(1 for j in jobs if j.get("state") == "waiting"),
                "running": sum(1 for j in jobs if j.get("state") == "running"),
                "archive": self._list(self.tray_archive_path, "archive"),
                "files": self._list(self.tray_files_path, "files")}

    def add_tray_job(self, body):
        if not isinstance(body, dict):
            return 400, {"error": "invalid_request"}
        text = body.get("text")
        if not isinstance(text, str) or not text.strip() or len(text) > 8000:
            return 400, {"error": "invalid_request"}
        bot = _slug(body.get("bot")) or None
        attachments = body.get("attachments")
        if attachments is not None and (not isinstance(attachments, list)
                                        or not all(isinstance(a, str) and len(a) <= 500 for a in attachments)):
            return 400, {"error": "invalid_request"}
        with self._lock:
            jobs = self._tray_jobs()
            job = {"id": body.get("id") if isinstance(body.get("id"), str) and _ID.fullmatch(body["id"])
                   else f"tray-{int(time.time() * 1000)}",
                   "text": text.strip(), "bot": bot, "attachments": attachments or [],
                   "state": "waiting", "created": _utc_now_iso()}
            jobs.append(job)
            self._tray_save(jobs)
        return 201, {"job": job}

    def tray_assign(self, job_id, body):
        if not isinstance(body, dict) or not isinstance(body.get("bot"), str) or not body["bot"].strip():
            return 400, {"error": "invalid_request"}
        with self._lock:
            jobs = self._tray_jobs()
            for job in jobs:
                if job.get("id") == job_id:
                    job["bot"] = _slug(body["bot"])
                    job["assigned_at"] = _utc_now_iso()
                    self._tray_save(jobs)
                    return 200, {"job": job}
        return 404, {"error": "not_found"}

    def tray_action(self, job_id, action):
        if action not in ("cancel", "done", "archive"):
            return 400, {"error": "invalid_action"}
        with self._lock:
            jobs = self._tray_jobs()
            found = None
            for job in jobs:
                if job.get("id") == job_id:
                    found = job
                    break
            if found is None:
                return 404, {"error": "not_found"}
            if action == "cancel":
                found["state"] = "cancelled"
            elif action == "done":
                found["state"] = "done"
                found["done_at"] = _utc_now_iso()
            else:
                jobs.remove(found)
                archive = self._list(self.tray_archive_path, "archive")
                found["archived_at"] = _utc_now_iso()
                archive.append(found)
                self._save_list(self.tray_archive_path, "archive", archive)
            self._tray_save(jobs)
        return 200, {"job": found}

    def tray_files(self):
        """Auto-download area: tray receipts + what is in the default Download folder."""
        receipts = self._list(self.tray_files_path, "files")
        on_disk = []
        try:
            for path in sorted(self.downloads_dir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)[:50]:
                if path.is_file():
                    info = path.stat()
                    on_disk.append({"name": path.name, "path": str(path), "size": info.st_size,
                                    "mtime": int(info.st_mtime)})
        except OSError:
            pass
        return {"files": receipts, "downloads": on_disk}

    def record_tray_file(self, body):
        if not isinstance(body, dict) or not isinstance(body.get("name"), str) or not body["name"]:
            return 400, {"error": "invalid_request"}
        with self._lock:
            files = self._list(self.tray_files_path, "files")
            entry = {"name": body["name"][:300], "bot": body.get("bot") if isinstance(body.get("bot"), str) else None,
                     "from_job": body.get("job") if isinstance(body.get("job"), str) else None,
                     "at": _utc_now_iso()}
            files.append(entry)
            self._save_list(self.tray_files_path, "files", files)
        return 201, {"file": entry}

    # -- sandboxes: detail + lifecycle -----------------------------------

    def sandbox_detail(self, name):
        if not _ID.fullmatch(name or ""):
            return 400, {"error": "invalid_sandbox"}
        data = _read_json(self._sandbox_path(name))
        if not isinstance(data, dict):
            return 404, {"error": "unknown_sandbox"}
        data.setdefault("connected", [])
        data.setdefault("alerts", [])
        data.setdefault("custom", {})
        data.setdefault("progress", None)
        return 200, {"sandbox": data}

    def sandbox_lifecycle(self, name, action):
        if not _ID.fullmatch(name or ""):
            return 400, {"error": "invalid_sandbox"}
        if action not in ("close", "cleanup"):
            return 400, {"error": "invalid_action"}
        with self._lock:
            data = _read_json(self._sandbox_path(name))
            if not isinstance(data, dict):
                return 404, {"error": "unknown_sandbox"}
            data["state"] = "closed" if action == "close" else "cleaned"
            data[action + "d_at"] = _utc_now_iso()
            data["updated"] = _utc_now_iso()
            _write_json_private(self._sandbox_path(name), data)
        return 200, {"sandbox": data}

    def delete_sandbox(self, name):
        if not _ID.fullmatch(name or ""):
            return 400, {"error": "invalid_sandbox"}
        with self._lock:
            path = self._sandbox_path(name)
            if not path.exists():
                return 404, {"error": "unknown_sandbox"}
            path.unlink()
        return 200, {"name": name, "deleted": True}

    def create_sandbox(self, body):
        status, payload = super().create_sandbox(body)
        if status != 201 or not isinstance(body, dict):
            return status, payload
        data = payload.get("sandbox") or {}
        with self._lock:
            stored = _read_json(self._sandbox_path(data["name"])) or data
            stored["custom"] = body.get("custom") if isinstance(body.get("custom"), dict) else {}
            stored["alerts"] = body.get("alerts") if isinstance(body.get("alerts"), list) else []
            stored["connected"] = body.get("connected") if isinstance(body.get("connected"), list) else []
            try:
                stored["progress"] = int(body.get("progress")) if isinstance(body.get("progress"), (int, float)) else None
            except (TypeError, ValueError):
                stored["progress"] = None
            _write_json_private(self._sandbox_path(data["name"]), stored)
        return 201, {"sandbox": stored}

    # -- health statistics ------------------------------------------------

    def health_stats(self):
        history = self.health_history()
        errors = history.get("errors", [])
        sites = []
        for model in MODELS:
            site_id = model["id"]
            sites.append({"site": site_id, "label": model["label"],
                          "clients": sum(1 for c in self._list(self.api_clients_path, "clients")
                                         if c.get("model") == site_id),
                          "busy": False, "wait_seconds": None})
        ledger = _read_jsonl(self.ledger_path, limit=200)
        timers = []
        for item in ledger[-30:]:
            if isinstance(item.get("seconds"), (int, float)):
                timers.append({"at": item.get("at"), "job": item.get("job"),
                               "seconds": item["seconds"]})
        return {"sites": sites, "timers": timers,
                "total_errors": len(errors),
                "open_errors": history.get("open_errors", 0),
                "events": len(history.get("events", [])),
                "savings_tokens": self.savings().get("total_tokens", 0),
                "generated_at": _utc_now_iso()}

    # -- scorecard: rules + optimisation checks --------------------------

    def scorecard(self):
        rules = []
        try:
            for line in self.rules_path.read_text(encoding="utf-8").splitlines():
                m = re.match(r"^(\d+)\.\s+(.*)$", line.strip())
                if m:
                    rules.append({"n": int(m.group(1)), "text": m.group(2)[:400]})
        except OSError:
            pass
        state = self.app_state()
        checks = [
            {"id": "master_on", "name": "System starts on (master switch)", "ok": state["master"] == "on"},
            {"id": "api_base", "name": "API base address generated", "ok": bool(state.get("base_url"))},
            {"id": "rules_loaded", "name": "Global memory rules loaded", "ok": len(rules) > 0},
            {"id": "alerts", "name": "Alert emails configured",
             "ok": len(self._alerts()["emails"]) > 0},
        ]
        return {"rules": rules, "checks": checks,
                "ok": sum(1 for c in checks if c["ok"]), "total": len(checks)}

    # -- service docs tree (general -> detail -> granular) ----------------

    def service_doc(self, name):
        from panel.service_docs import service_tree
        tree = service_tree(name)
        if tree is None:
            return 404, {"error": "not_found"}
        return 200, {"service": name, "tree": tree}


def _parse_qs(parsed):
    from urllib.parse import parse_qs
    return parse_qs(parsed.query, keep_blank_values=True)


class ControlRouterV11:
    """Mixin for PanelRequestHandler: routes the 0.9.11 endpoints."""

    GET_TABLE = (
        "/v1/state", "/v1/api/models", "/v1/api/clients", "/v1/share/clients",
        "/v1/alerts", "/v1/tray", "/v1/tray/files", "/v1/health-stats", "/v1/scorecard",
    )

    def _control_v11_store(self):
        control = getattr(self.server, "control", None)
        if control is not None and hasattr(control, "scorecard"):
            return control
        return None

    def _control_v11_route(self, method, parsed):
        control = self._control_v11_store()
        if control is None:
            return False
        path = parsed.path
        if method == "GET":
            if path in self.GET_TABLE:
                if parsed.query:
                    self._json(400, {"error": "invalid_request"})
                    return True
                getter = {
                    "/v1/state": control.app_state,
                    "/v1/api/models": control.api_models,
                    "/v1/api/clients": control.api_clients,
                    "/v1/share/clients": control.share_clients,
                    "/v1/alerts": control.alerts,
                    "/v1/tray": control.tray,
                    "/v1/tray/files": control.tray_files,
                    "/v1/health-stats": control.health_stats,
                    "/v1/scorecard": control.scorecard,
                }[path]
                try:
                    self._json(200, getter())
                except OSError:
                    self._json(503, {"error": "control_store_unavailable"})
                return True
            if path.startswith("/v1/services/") and path.endswith("/doc"):
                name = path[len("/v1/services/"):-len("/doc")]
                status, payload = control.service_doc(name)
                self._json(status, payload)
                return True
            if path.startswith("/v1/sandboxes/"):
                name = path[len("/v1/sandboxes/"):]
                status, payload = control.sandbox_detail(name)
                self._json(status, payload)
                return True
            return False
        if method == "POST":
            if parsed.query:
                if (path.startswith("/v1/api/") or path.startswith("/v1/share/")
                        or path.startswith("/v1/alerts") or path.startswith("/v1/tray")
                        or path.startswith("/v1/sandboxes/") or path == "/v1/state"):
                    self._json(400, {"error": "invalid_request"})
                    return True
                return False
            handled = (path == "/v1/state" or path.startswith("/v1/api/clients")
                       or path.startswith("/v1/share/clients") or path.startswith("/v1/alerts")
                       or path.startswith("/v1/tray") or path.startswith("/v1/sandboxes/"))
            if not handled:
                return False
            if not self._flow_authorized():
                self._json(401, {"error": "unauthorized"})
                return True
            body = self._control_body()
            if body is None:
                self._json(400, {"error": "invalid_request"})
                return True
            if path == "/v1/state":
                status, payload = control.set_state(body)
            elif path == "/v1/api/clients":
                status, payload = control.create_api_client(body)
            elif path.startswith("/v1/api/clients/") and path.endswith("/route"):
                name = path[len("/v1/api/clients/"):-len("/route")]
                status, payload = control.route_api_client(name, body)
            elif path == "/v1/share/clients":
                status, payload = control.add_share_client(body)
            elif path == "/v1/alerts/emails":
                status, payload = control.add_alert_email(body)
            elif path == "/v1/alerts/rules":
                status, payload = control.add_alert_rule(body)
            elif path == "/v1/alerts/trigger":
                status, payload = control.trigger_alert(body)
            elif path == "/v1/tray/jobs":
                status, payload = control.add_tray_job(body)
            elif path.startswith("/v1/tray/jobs/") and path.endswith("/assign"):
                job_id = path[len("/v1/tray/jobs/"):-len("/assign")]
                status, payload = control.tray_assign(job_id, body)
            elif path == "/v1/tray/files":
                status, payload = control.record_tray_file(body)
            elif path.startswith("/v1/tray/jobs/") and path.endswith("/cancel"):
                job_id = path[len("/v1/tray/jobs/"):-len("/cancel")]
                status, payload = control.tray_action(job_id, "cancel")
            elif path.startswith("/v1/tray/jobs/") and path.endswith("/done"):
                job_id = path[len("/v1/tray/jobs/"):-len("/done")]
                status, payload = control.tray_action(job_id, "done")
            elif path.startswith("/v1/tray/jobs/") and path.endswith("/archive"):
                job_id = path[len("/v1/tray/jobs/"):-len("/archive")]
                status, payload = control.tray_action(job_id, "archive")
            elif path.startswith("/v1/sandboxes/") and (path.endswith("/close") or path.endswith("/cleanup")):
                action = "close" if path.endswith("/close") else "cleanup"
                name = path[len("/v1/sandboxes/"):-len("/" + action)]
                status, payload = control.sandbox_lifecycle(name, action)
            else:
                return False
            self._json(status, payload)
            return True
        if method == "DELETE":
            if not (path.startswith("/v1/api/clients/") or path.startswith("/v1/share/clients/")
                    or path.startswith("/v1/alerts/emails/") or path.startswith("/v1/alerts/rules/")
                    or path.startswith("/v1/sandboxes/")):
                return False
            if not self._flow_authorized():
                self._json(401, {"error": "unauthorized"})
                return True
            if path.startswith("/v1/api/clients/"):
                status, payload = control.delete_api_client(path[len("/v1/api/clients/"):])
            elif path.startswith("/v1/share/clients/"):
                status, payload = control.delete_share_client(path[len("/v1/share/clients/"):])
            elif path.startswith("/v1/alerts/emails/"):
                status, payload = control.delete_alert_email(path[len("/v1/alerts/emails/"):])
            elif path.startswith("/v1/alerts/rules/"):
                status, payload = control.delete_alert_rule(path[len("/v1/alerts/rules/"):])
            else:
                status, payload = control.delete_sandbox(path[len("/v1/sandboxes/"):])
            self._json(status, payload)
            return True
        return False
