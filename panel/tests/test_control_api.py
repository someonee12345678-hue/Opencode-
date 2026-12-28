"""Tests for the 0.9.10 control-panel endpoints (panel/control_api.py)."""

import json
import os
import stat
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from panel.api import PanelData, create_server
from panel.control_api import ControlStore

TOKEN = "paired-example"


def _now():
    return datetime.now(timezone.utc).isoformat()


def request(server, path, *, method="GET", body=None, token=None):
    headers = {}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    if token is not None:
        headers["X-Panel-Token"] = token
    req = Request(f"http://localhost:{server.server_address[1]}{path}",
                  data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=3) as response:
            return response.status, json.loads(response.read())
    except HTTPError as response:
        return response.code, json.loads(response.read())


class ControlAPITests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.state = root / "state"
        self.state.mkdir(mode=0o700)
        self.root = root
        self.actions = []
        self.control = ControlStore(
            state_dir=self.state,
            register={"lanes": [
                {"name": "qwen", "provider": "qwen", "target": "panel", "on": True,
                 "backup": "hermes-backup"},
                {"name": "codex", "provider": "openai", "target": "github", "on": True,
                 "backup": "claude"},
                {"name": "muse", "provider": "github", "target": "panel", "on": False,
                 "backup": "qwen"},
            ]},
            overrides_path=root / "overrides.json",
            ledger_path=root / "ledger.jsonl",
            queue_state_path=root / "queue_state.json",
            inbox_dir=root / "inbox",
            sandbox_dir=self.state / "sandboxes",
            actor=lambda name, action: self.actions.append((name, action)),
            preview_dir=self.state / "bots",
            audit_path=root / "audit.jsonl",
            errors_path=root / "errors.jsonl",
        )
        (root / "overrides.json").write_text(json.dumps({
            "paused": {"codex": {"source": "micah", "why": "Codex is full"}},
        }))
        self.data = PanelData(
            jobs=[{"job_id": "job-1", "lane": "qwen", "privacy": "public",
                   "status": "running"}],
        )
        self.server = create_server(port=0, data=self.data, write_token=TOKEN,
                                    control=self.control)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)

    def close_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    # -- services ---------------------------------------------------------

    def test_services_lists_status_and_heartbeat(self):
        hb = self.state / "heartbeats"
        hb.mkdir(parents=True)
        (hb / "panel.json").write_text(json.dumps({"at": _now()}))
        (hb / "door.json").write_text(json.dumps({"at": "2020-01-01T00:00:00Z"}))
        status, body = request(self.server, "/v1/services")
        self.assertEqual(status, 200)
        by_name = {item["name"]: item for item in body["services"]}
        self.assertEqual(by_name["panel"]["status"], "up")
        self.assertEqual(by_name["panel"]["port"], 8765)
        self.assertEqual(by_name["door"]["status"], "down")
        self.assertEqual(by_name["door"]["last_heartbeat"], "2020-01-01T00:00:00Z")
        self.assertIn("orchestrator", by_name)
        self.assertEqual(by_name["orchestrator"]["port"], 8770)
        self.assertIn("termux", by_name)

    def test_service_start_stop_restart_requires_token(self):
        status, body = request(self.server, "/v1/services/panel/restart", method="POST")
        self.assertEqual(status, 401)
        for action in ("start", "stop", "restart"):
            status, body = request(self.server, f"/v1/services/panel/{action}",
                                   method="POST", token=TOKEN)
            self.assertEqual(status, 202)
            self.assertTrue(body["accepted"])
        self.assertEqual(self.actions, [("panel", "start"), ("panel", "stop"),
                                        ("panel", "restart")])

    def test_service_unknown_and_bad_action(self):
        status, _ = request(self.server, "/v1/services/gopher/start", method="POST",
                            token=TOKEN)
        self.assertEqual(status, 404)
        status, _ = request(self.server, "/v1/services/panel/explode", method="POST",
                            token=TOKEN)
        self.assertEqual(status, 400)

    def test_services_works_when_actor_unavailable(self):
        def boom(name, action):
            raise OSError("termux down")
        self.control._actor = boom
        status, body = request(self.server, "/v1/services/panel/start", method="POST",
                               token=TOKEN)
        self.assertEqual(status, 503)
        self.assertEqual(body["error"], "service_action_unavailable")

    # -- bots -------------------------------------------------------------

    def test_bots_lists_lanes_with_status_and_why(self):
        status, body = request(self.server, "/v1/bots")
        self.assertEqual(status, 200)
        by_id = {item["id"]: item for item in body["bots"]}
        self.assertEqual(by_id["qwen"]["status"], "running")
        self.assertEqual(by_id["codex"]["status"], "paused")
        self.assertEqual(by_id["codex"]["why"], "Codex is full")
        self.assertEqual(by_id["muse"]["status"], "off")
        self.assertEqual(by_id["qwen"]["backup"], "hermes-backup")
        self.assertIn("containers_total", body)
        self.assertIn("connections_total", body)

    def test_bot_preview_returns_job_and_snippet(self):
        bots_dir = self.state / "bots"
        bots_dir.mkdir(parents=True)
        (bots_dir / "qwen.json").write_text(json.dumps({
            "last_reply": "x" * 1000,
            "notes_path": "/notes/qwen.md",
            "touched": "panel/api.py",
            "container": "sandbox-qwen",
            "permissions": [{"at": _now(), "by": "micah"}],
        }))
        status, body = request(self.server, "/v1/bots/qwen/preview")
        self.assertEqual(status, 200)
        self.assertEqual(body["notes_path"], "/notes/qwen.md")
        self.assertEqual(body["touched"], "panel/api.py")
        self.assertEqual(len(body["last_reply"]), 280)
        self.assertEqual(body["permissions"][0]["by"], "micah")
        self.assertIsNotNone(body["current_job"])

    def test_bot_preview_unknown_and_invalid(self):
        status, _ = request(self.server, "/v1/bots/nope/preview")
        self.assertEqual(status, 404)
        status, _ = request(self.server, "/v1/bots/..%2Fetc/preview")
        self.assertEqual(status, 400)

    # -- secrets & connections -------------------------------------------

    def test_secret_create_rotate_list_delete_never_returns_value(self):
        status, body = request(self.server, "/v1/secrets", method="POST",
                               body={"name": "qwen_key", "value": "sk-secret-value"},
                               token=TOKEN)
        self.assertEqual(status, 201)
        self.assertNotIn("sk-secret-value", json.dumps(body))
        status, body = request(self.server, "/v1/secrets")
        self.assertEqual(status, 200)
        self.assertEqual([item["name"] for item in body["secrets"]], ["qwen_key"])
        self.assertNotIn("sk-secret-value", json.dumps(body))
        # rotation
        status, body = request(self.server, "/v1/secrets", method="POST",
                               body={"name": "qwen_key", "value": "new-key"}, token=TOKEN)
        self.assertEqual(status, 200)
        self.assertTrue(body["rotated"])
        # file private, value stored
        info = (self.state / "secrets.json").stat()
        self.assertEqual(stat.S_IMODE(info.st_mode), 0o600)
        stored = json.loads((self.state / "secrets.json").read_text())
        self.assertEqual(stored["secrets"]["qwen_key"]["value"], "new-key")
        status, body = request(self.server, "/v1/secrets/qwen_key", method="DELETE",
                               token=TOKEN)
        self.assertEqual(status, 200)
        status, body = request(self.server, "/v1/secrets/qwen_key", method="DELETE",
                               token=TOKEN)
        self.assertEqual(status, 404)

    def test_secret_validation_and_auth(self):
        status, _ = request(self.server, "/v1/secrets", method="POST",
                            body={"name": "bad name", "value": "v"}, token=TOKEN)
        self.assertEqual(status, 400)
        status, _ = request(self.server, "/v1/secrets", method="POST",
                            body={"name": "ok", "value": ""}, token=TOKEN)
        self.assertEqual(status, 400)
        status, _ = request(self.server, "/v1/secrets", method="POST",
                            body={"name": "ok", "value": "v"})
        self.assertEqual(status, 401)
        status, _ = request(self.server, "/v1/secrets/ok", method="DELETE")
        self.assertEqual(status, 401)

    def test_connections_create_and_list(self):
        request(self.server, "/v1/secrets", method="POST",
                body={"name": "deepseek_key", "value": "sk-ds"}, token=TOKEN)
        status, body = request(self.server, "/v1/connections")
        self.assertEqual(status, 200)
        names = [item["name"] for item in body["connections"]]
        self.assertIn("door", names)
        self.assertIn("orchestrator", names)
        status, body = request(self.server, "/v1/connections", method="POST",
                               body={"provider": "deepseek",
                                     "base_url": "https://api.example.invalid",
                                     "secret_name": "deepseek_key",
                                     "bot": "qwen"}, token=TOKEN)
        self.assertEqual(status, 201)
        self.assertNotIn("sk-ds", json.dumps(body))
        status, body = request(self.server, "/v1/connections")
        added = [item for item in body["connections"]
                 if item["name"] == "deepseek_key"]
        self.assertEqual(len(added), 1)
        self.assertEqual(added[0]["provider"], "deepseek")
        self.assertNotIn("key", added[0])

    def test_connection_requires_existing_secret(self):
        status, body = request(self.server, "/v1/connections", method="POST",
                               body={"provider": "custom", "base_url": "https://x.invalid",
                                     "secret_name": "missing_key"}, token=TOKEN)
        self.assertEqual(status, 400)
        self.assertEqual(body["error"], "unknown_secret")

    def test_connection_auth_required(self):
        status, _ = request(self.server, "/v1/connections", method="POST",
                            body={"provider": "custom", "base_url": "https://x.invalid",
                                  "secret_name": "k"})
        self.assertEqual(status, 401)

    # -- health history ---------------------------------------------------

    def test_health_history_merges_audit_ledger_and_open_errors(self):
        (self.root / "audit.jsonl").write_text(json.dumps({
            "at": _now(), "bot": "qwen", "tool": "browser_exec", "detail": "ok"}) + "\n")
        (self.root / "ledger.jsonl").write_text(json.dumps({
            "at": _now(), "job": "demo-a", "state": "proof-green",
            "detail": "attempt 1", "tokens": 120}) + "\n")
        (self.root / "errors.jsonl").write_text(
            json.dumps({"id": "e1", "at": _now(), "source": "factory",
                        "message": "boom", "open": True}) + "\n" +
            json.dumps({"id": "e2", "at": _now(), "source": "bridge",
                        "message": "fixed", "open": False}) + "\n")
        status, body = request(self.server, "/v1/health-history")
        self.assertEqual(status, 200)
        kinds = [item["kind"] for item in body["events"]]
        self.assertIn("tool_use", kinds)
        self.assertIn("ledger", kinds)
        tool = next(item for item in body["events"] if item["kind"] == "tool_use")
        self.assertEqual(tool["tool"], "browser_exec")
        self.assertEqual(body["open_errors"], 1)
        self.assertEqual(len(body["errors"]), 2)

    def test_health_history_empty_is_ok(self):
        (self.root / "ledger.jsonl").unlink(missing_ok=True)
        status, body = request(self.server, "/v1/health-history")
        self.assertEqual(status, 200)
        self.assertEqual(body["errors"], [])

    # -- factory ----------------------------------------------------------

    def test_factory_queue_and_ledger_and_send_job(self):
        (self.root / "queue_state.json").write_text(json.dumps({
            "queue": [{"id": "j1", "position": 1, "eta_seconds": 30}],
            "best_of_n": [{"job": "j1", "candidates": [{"n": 1, "status": "failed"},
                                                       {"n": 2, "status": "green"}]}],
        }))
        (self.root / "ledger.jsonl").write_text("\n".join(json.dumps(
            {"at": _now(), "job": f"job-{i}", "state": "done",
             "tokens": 10, "bot": "qwen"}) for i in range(5)) + "\n")
        status, body = request(self.server, "/v1/factory/queue")
        self.assertEqual(status, 200)
        self.assertEqual(body["queue"][0]["position"], 1)
        self.assertEqual(body["candidates"][0]["candidates"][1]["status"], "green")
        status, body = request(self.server, "/v1/factory/ledger?tail=2")
        self.assertEqual(status, 200)
        self.assertEqual(len(body["ledger"]), 2)
        status, _ = request(self.server, "/v1/factory/ledger?tail=zero")
        self.assertEqual(status, 400)
        status, body = request(self.server, "/v1/factory/job", method="POST",
                               body={"text": "build it", "id": "job-42"}, token=TOKEN)
        self.assertEqual(status, 202)
        self.assertEqual(body["id"], "job-42")
        written = json.loads((self.root / "inbox" / "job-42.json").read_text())
        self.assertEqual(written["text"], "build it")
        self.assertEqual(written["target"], "generic")
        # duplicate refused
        status, _ = request(self.server, "/v1/factory/job", method="POST",
                            body={"text": "build it", "id": "job-42"}, token=TOKEN)
        self.assertEqual(status, 409)

    def test_factory_job_validation(self):
        status, _ = request(self.server, "/v1/factory/job", method="POST",
                            body={"text": ""}, token=TOKEN)
        self.assertEqual(status, 400)
        status, _ = request(self.server, "/v1/factory/job", method="POST",
                            body={"text": "x"}, token=TOKEN)
        self.assertEqual(status, 202)

    # -- sandboxes --------------------------------------------------------

    def test_sandbox_lifecycle(self):
        status, body = request(self.server, "/v1/sandboxes", method="POST",
                               body={"name": "sb1", "purpose": "build",
                                     "profile": "micah", "agent": "qwen",
                                     "egress": ["api.github.com"], "redaction": True},
                               token=TOKEN)
        self.assertEqual(status, 201)
        self.assertEqual(body["sandbox"]["agent"], "qwen")
        self.assertTrue(body["sandbox"]["redaction"])
        status, _ = request(self.server, "/v1/sandboxes", method="POST",
                            body={"name": "sb1"}, token=TOKEN)
        self.assertEqual(status, 409)
        status, body = request(self.server, "/v1/sandboxes/sb1/snapshot", method="POST",
                               body={"snapshot": "clean"}, token=TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual(body["sandbox"]["snapshot"], "clean")
        status, body = request(self.server, "/v1/sandboxes/sb1/clone", method="POST",
                               body={"name": "sb2"}, token=TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual(body["sandbox"]["cloned_from"], "sb1")
        self.assertEqual(body["sandbox"]["name"], "sb2")
        status, body = request(self.server, "/v1/sandboxes/sb1/rollback", method="POST",
                               body={}, token=TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual(body["sandbox"]["rolled_back_to"], "clean")
        status, body = request(self.server, "/v1/sandboxes/sb1/rebuild", method="POST",
                               body={}, token=TOKEN)
        self.assertEqual(status, 200)
        self.assertIsNone(body["sandbox"]["last_test"])
        self.assertEqual(body["sandbox"]["snapshot"], "clean")
        status, body = request(self.server, "/v1/sandboxes")
        self.assertEqual(status, 200)
        self.assertEqual(body["total"], 2)

    def test_sandbox_assign_and_delete(self):
        status, body = request(self.server, "/v1/sandboxes", method="POST",
                               body={"name": "sbx1"}, token=TOKEN)
        self.assertEqual(status, 201)
        status, body = request(self.server, "/v1/sandboxes/sbx1/assign",
                               method="POST", body={"agent": "muse"}, token=TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual(body["sandbox"]["agent"], "muse")
        status, _ = request(self.server, "/v1/sandboxes/sbx1/assign",
                            method="POST", body={}, token=TOKEN)
        self.assertEqual(status, 400)
        status, body = request(self.server, "/v1/sandboxes/sbx1", method="DELETE",
                               token=TOKEN)
        self.assertEqual(status, 200)
        self.assertTrue(body.get("ok"))
        status, _ = request(self.server, "/v1/sandboxes/sbx1", method="DELETE",
                            token=TOKEN)
        self.assertEqual(status, 404)
        status, _ = request(self.server, "/v1/sandboxes", method="DELETE",
                            token=TOKEN)
        self.assertIn(status, (400, 404))

    def test_sandbox_errors(self):
        status, _ = request(self.server, "/v1/sandboxes/ghost/rebuild", method="POST",
                            body={}, token=TOKEN)
        self.assertEqual(status, 404)
        status, body = request(self.server, "/v1/sandboxes/ghost/rollback",
                               method="POST", body={}, token=TOKEN)
        self.assertEqual(status, 404)
        status, _ = request(self.server, "/v1/sandboxes", method="POST",
                            body={"name": "sb1"}, token=TOKEN)
        self.assertEqual(status, 201)
        status, body = request(self.server, "/v1/sandboxes/sb1/rollback", method="POST",
                               body={}, token=TOKEN)
        self.assertEqual(status, 409)
        self.assertEqual(body["error"], "no_snapshot")
        status, _ = request(self.server, "/v1/sandboxes/bad%20name/rebuild",
                            method="POST", body={}, token=TOKEN)
        self.assertEqual(status, 400)

    # -- savings ----------------------------------------------------------

    def test_savings_totals_per_job_and_bot(self):
        (self.root / "ledger.jsonl").write_text("\n".join([
            json.dumps({"at": "2026-12-28T10:00:00Z", "job": "j1", "bot": "qwen",
                        "tokens": 100}),
            json.dumps({"at": "2026-12-28T11:00:00Z", "job": "j1", "bot": "qwen",
                        "tokens": 50}),
            json.dumps({"at": "2026-12-28T11:00:00Z", "job": "j2", "bot": "muse",
                        "tokens": 25}),
            json.dumps({"at": "2026-12-28T11:00:00Z", "job": "j3", "state": "queued"}),
        ]) + "\n")
        status, body = request(self.server, "/v1/savings")
        self.assertEqual(status, 200)
        self.assertEqual(body["total_tokens"], 175)
        self.assertEqual(body["per_job"], {"j1": 150, "j2": 25})
        self.assertEqual(body["per_bot"], {"qwen": 150, "muse": 25})
        self.assertEqual(len(body["series"]), 3)

    # -- isolation from the rest of the API -------------------------------

    def test_existing_routes_still_answer(self):
        status, body = request(self.server, "/v1/lanes")
        self.assertEqual(status, 200)
        status, _ = request(self.server, "/v1/nope")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
