"""Tests for the 0.9.11 control-panel endpoints (panel/control_api_v11.py)."""

import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from panel.api import PanelData, create_server
from panel.control_api_v11 import ControlStoreV11

TOKEN = "paired-example"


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


class ControlV11Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.root = root
        self.state = root / "state"
        self.state.mkdir(mode=0o700)
        self.downloads = root / "downloads"
        self.downloads.mkdir()
        self.rules = root / "RULES.md"
        self.rules.write_text("1. Rule one.\n2. Rule two.\n")
        self.control = ControlStoreV11(
            state_dir=self.state,
            register={"lanes": []},
            overrides_path=root / "overrides.json",
            ledger_path=root / "ledger.jsonl",
            queue_state_path=root / "queue_state.json",
            inbox_dir=root / "inbox",
            sandbox_dir=self.state / "sandboxes",
            preview_dir=self.state / "bots",
            downloads_dir=self.downloads,
            rules_path=self.rules,
        )
        self.server = create_server(port=0, data=PanelData(), write_token=TOKEN,
                                    control=self.control)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)

    def close_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    # -- state ------------------------------------------------------------

    def test_state_starts_on_and_can_be_switched(self):
        status, body = request(self.server, "/v1/state")
        self.assertEqual(status, 200)
        self.assertEqual(body["master"], "on")
        self.assertTrue(body["auto_on"])
        status, body = request(self.server, "/v1/state", method="POST",
                               body={"master": "off"}, token=TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual(body["master"], "off")
        status, body = request(self.server, "/v1/state")
        self.assertEqual(body["master"], "off")

    def test_internet_url_changes_generated_base(self):
        status, body = request(self.server, "/v1/state", method="POST",
                               body={"internet_url": "https://example.test/"}, token=TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual(body["base_url"], "https://example.test")
        status, body = request(self.server, "/v1/state", method="POST",
                               body={"internet_url": "ftp://bad"}, token=TOKEN)
        self.assertEqual(status, 400)

    # -- API router -------------------------------------------------------

    def test_create_api_client_generates_url_and_key(self):
        status, body = request(self.server, "/v1/api/clients", method="POST",
                               body={"name": "Hermes", "model": "qwen"}, token=TOKEN)
        self.assertEqual(status, 201)
        client = body["client"]
        self.assertEqual(client["name"], "hermes")
        self.assertTrue(client["generated_url"].startswith("http://127.0.0.1:8765/v1/api/hermes"))
        self.assertEqual(len(client["api_key"]), 32)
        status, body = request(self.server, "/v1/api/clients", method="POST",
                               body={"name": "hermes"}, token=TOKEN)
        self.assertEqual(status, 409)

    def test_route_client_to_another_model_and_delete(self):
        request(self.server, "/v1/api/clients", method="POST",
                body={"name": "hermes", "model": "qwen"}, token=TOKEN)
        status, body = request(self.server, "/v1/api/clients/hermes/route", method="POST",
                               body={"model": "claude"}, token=TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual(body["client"]["model"], "claude")
        status, body = request(self.server, "/v1/api/clients/hermes/route", method="POST",
                               body={"model": "nope"}, token=TOKEN)
        self.assertEqual(status, 400)
        status, body = request(self.server, "/v1/api/clients/hermes", method="DELETE", token=TOKEN)
        self.assertEqual(status, 200)
        status, body = request(self.server, "/v1/api/clients")
        self.assertEqual(body["clients"], [])

    def test_models_list_has_custom_protocols(self):
        status, body = request(self.server, "/v1/api/models")
        self.assertEqual(status, 200)
        ids = [item["id"] for item in body["models"]]
        self.assertIn("qwen", ids)
        self.assertIn("deepseek", ids)

    # -- share clients ----------------------------------------------------

    def test_share_client_modes_and_instructions(self):
        status, body = request(self.server, "/v1/share/clients", method="POST",
                               body={"name": "hermes", "mode": "combined",
                                     "instructions": "reply short"}, token=TOKEN)
        self.assertEqual(status, 201)
        self.assertEqual(body["client"]["mode"], "combined")
        self.assertEqual(body["client"]["instructions"], "reply short")
        status, body = request(self.server, "/v1/share/clients", method="POST",
                               body={"name": "x", "mode": "bogus"}, token=TOKEN)
        self.assertEqual(status, 400)
        status, body = request(self.server, "/v1/share/clients")
        self.assertEqual(len(body["clients"]), 1)
        status, body = request(self.server, "/v1/share/clients/hermes", method="DELETE", token=TOKEN)
        self.assertEqual(status, 200)

    # -- alerts -----------------------------------------------------------

    def test_alert_emails_add_remove(self):
        status, body = request(self.server, "/v1/alerts/emails", method="POST",
                               body={"email": "a@b.co"}, token=TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual(body["emails"], ["a@b.co"])
        status, body = request(self.server, "/v1/alerts/emails", method="POST",
                               body={"email": "bad"}, token=TOKEN)
        self.assertEqual(status, 400)
        status, body = request(self.server, "/v1/alerts/emails/a@b.co", method="DELETE", token=TOKEN)
        self.assertEqual(body["emails"], [])

    def test_alert_rules_and_trigger(self):
        status, body = request(self.server, "/v1/alerts/rules", method="POST",
                               body={"kind": "email_bot_detect", "value": "new device"}, token=TOKEN)
        self.assertEqual(status, 201)
        rule_id = body["rule"]["id"]
        status, body = request(self.server, "/v1/alerts/trigger", method="POST",
                               body={"kind": "error_code", "value": "E401", "message": "key failed"},
                               token=TOKEN)
        self.assertEqual(status, 201)
        status, body = request(self.server, "/v1/alerts")
        self.assertEqual(len(body["rules"]), 1)
        self.assertEqual(len(body["recent"]), 1)
        status, body = request(self.server, f"/v1/alerts/rules/{rule_id}", method="DELETE", token=TOKEN)
        self.assertEqual(status, 200)

    # -- tray -------------------------------------------------------------

    def test_tray_job_lifecycle_and_assign(self):
        status, body = request(self.server, "/v1/tray/jobs", method="POST",
                               body={"text": "fix the bug", "bot": "muse",
                                     "attachments": ["photo.jpg"]}, token=TOKEN)
        self.assertEqual(status, 201)
        job = body["job"]
        self.assertEqual(job["state"], "waiting")
        self.assertEqual(job["attachments"], ["photo.jpg"])
        status, body = request(self.server, f"/v1/tray/jobs/{job['id']}/assign", method="POST",
                               body={"bot": "hermes"}, token=TOKEN)
        self.assertEqual(body["job"]["bot"], "hermes")
        status, body = request(self.server, "/v1/tray")
        self.assertEqual(body["waiting"], 1)
        status, body = request(self.server, f"/v1/tray/jobs/{job['id']}/archive", method="POST",
                               body={}, token=TOKEN)
        self.assertEqual(status, 200)
        status, body = request(self.server, "/v1/tray")
        self.assertEqual(body["jobs"], [])
        self.assertEqual(len(body["archive"]), 1)

    def test_tray_files_lists_downloads(self):
        (self.downloads / "result.txt").write_text("hi")
        status, body = request(self.server, "/v1/tray/files")
        self.assertEqual(status, 200)
        self.assertIn("result.txt", [item["name"] for item in body["downloads"]])
        status, body = request(self.server, "/v1/tray/files", method="POST",
                               body={"name": "result.txt", "bot": "muse"}, token=TOKEN)
        self.assertEqual(status, 201)

    # -- sandboxes --------------------------------------------------------

    def test_sandbox_detail_close_cleanup_delete(self):
        status, body = request(self.server, "/v1/sandboxes", method="POST",
                               body={"name": "box1", "custom": {"field": "value"},
                                     "alerts": ["at 50%"]}, token=TOKEN)
        self.assertEqual(status, 201)
        self.assertEqual(body["sandbox"]["custom"], {"field": "value"})
        status, body = request(self.server, "/v1/sandboxes/box1")
        self.assertEqual(status, 200)
        self.assertEqual(body["sandbox"]["progress"], None)
        status, body = request(self.server, "/v1/sandboxes/box1/close", method="POST",
                               body={}, token=TOKEN)
        self.assertEqual(body["sandbox"]["state"], "closed")
        status, body = request(self.server, "/v1/sandboxes/box1/cleanup", method="POST",
                               body={}, token=TOKEN)
        self.assertEqual(body["sandbox"]["state"], "cleaned")
        status, body = request(self.server, "/v1/sandboxes/box1", method="DELETE", token=TOKEN)
        self.assertEqual(status, 200)
        status, body = request(self.server, "/v1/sandboxes/box1")
        self.assertEqual(status, 404)

    def test_sandbox_detail_unknown(self):
        status, body = request(self.server, "/v1/sandboxes/nope")
        self.assertEqual(status, 404)

    # -- health / scorecard / docs ---------------------------------------

    def test_health_stats_shape(self):
        status, body = request(self.server, "/v1/health-stats")
        self.assertEqual(status, 200)
        sites = [item["site"] for item in body["sites"]]
        self.assertIn("qwen", sites)
        self.assertIn("timers", body)
        self.assertIn("total_errors", body)

    def test_scorecard_loads_rules_and_checks(self):
        status, body = request(self.server, "/v1/scorecard")
        self.assertEqual(status, 200)
        self.assertEqual(len(body["rules"]), 2)
        self.assertEqual(body["total"], len(body["checks"]))
        by_id = {c["id"]: c for c in body["checks"]}
        self.assertTrue(by_id["master_on"]["ok"])

    def test_service_doc_tree_levels(self):
        status, body = request(self.server, "/v1/services/panel/doc")
        self.assertEqual(status, 200)
        root = body["tree"][0]
        self.assertEqual(root["level"], 1)
        self.assertTrue(root["children"])
        self.assertEqual(root["children"][0]["level"], 2)
        leaves = [c for c in root["children"] if c["children"]]
        self.assertTrue(leaves)
        self.assertEqual(leaves[0]["children"][0]["level"], 3)
        status, body = request(self.server, "/v1/services/nope/doc")
        self.assertEqual(status, 404)

    def test_writes_need_token(self):
        status, body = request(self.server, "/v1/state", method="POST", body={"master": "off"})
        self.assertEqual(status, 401)


if __name__ == "__main__":
    unittest.main()
