import http.client
import ipaddress
import json
import multiprocessing
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4
from urllib.error import HTTPError
from urllib.request import Request, urlopen

try:
    from factory.core.factory.control import JobControls, SQLiteJobControls
    from factory.core.factory.pipeline import Pipeline
except ModuleNotFoundError as exc:
    if exc.name != "factory.core":
        raise
    from factory.control import JobControls, SQLiteJobControls
    from factory.pipeline import Pipeline
from panel.api import PanelData, create_server
from panel.controller import Controller
from panel.ledger import Ledger
from panel.router import Router
from panel.tests.test_panel import job


def factory_control_worker(directory, entered, release, output):
    for name in list(sys.modules):
        if name == "factory" or name.startswith("factory."):
            del sys.modules[name]
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "factory" / "core"))
    from factory.server import FactoryApp

    root = Path(directory)
    config = {
        "chatbot": {"adapter": "mock"},
        "storage": {"ledger": str(root / "ledger"), "fingerprints": str(root / "fingerprints")},
        "publish": {"artifacts": str(root / "artifacts")},
        "pipeline": {"max_seconds": 5},
        "gates": {"auto_approve": True},
    }
    app = FactoryApp(config)
    prompts = []

    def complete(prompt):
        prompts.append(prompt)
        if "Step 1:" in prompt:
            entered.set()
            if not release.wait(3):
                raise RuntimeError("test timed out")
        if "Step 2:" in prompt:
            return "print('sample direction')"
        return "print('ok')"

    app.pipeline._chatbot.complete = complete
    app.pipeline._sandbox.run_checks = Mock(return_value={"ok": True, "error": ""})
    app.queue.enqueue({"id": "integration", "text": "example", "target": "generic",
                       "steps": ["first", "second"]})
    try:
        result = app.drain_once()
        output.send((result["status"], prompts))
    finally:
        output.close()


def timestamp(delta=timedelta()):
    return (datetime.now(timezone.utc) + delta).isoformat()


def request(server, path, *, method="GET", body=None, token=None, key=None):
    headers = {}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    if token is not None:
        headers["X-Panel-Token"] = token
    if key is not None:
        headers["Idempotency-Key"] = key
    req = Request(f"http://localhost:{server.server_address[1]}{path}",
                  data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=3) as response:
            return response.status, json.loads(response.read())
    except HTTPError as response:
        return response.code, json.loads(response.read())


class PanelAPITests(unittest.TestCase):
    def setUp(self):
        self.score_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.score_dir.cleanup)
        score_env = patch.dict(
            os.environ,
            {"PANEL_LANE_SCORE_PATH": str(Path(self.score_dir.name) / "lane-scores.sqlite")},
        )
        score_env.start()
        self.addCleanup(score_env.stop)
        self.data = PanelData(
            nodes=[{
                "node_id": "node-example",
                "model_id": "model-example",
                "last_seen": timestamp(),
                "queue_depth": 1,
                "current_job": "job-example",
                "payload": "must not appear",
            }],
            jobs=[
                {"job_id": "job-example", "lane": "sample", "privacy": "public",
                 "status": "running", "payload": "must not appear"},
                {"job_id": "kid-example", "lane": "sample", "privacy": "kid",
                 "status": "queued", "payload": "must not appear"},
            ],
            approvals=[{
                "id": "approval-example",
                "kind": "outbound_send",
                "privacy": "public",
                "requested_at": timestamp(),
                "status": "pending",
                "details": "must not appear",
            }],
            logs=[
                {"time": timestamp(), "privacy": "public", "event": "decision",
                 "lane": "sample", "kind": "code", "error": None, "next": "selected",
                 "payload": "must not appear"},
                {"time": timestamp(), "privacy": "kid", "event": "decision",
                 "lane": "private-lane", "kind": "code", "error": "private",
                 "next": "selected"},
            ],
        )
        self.server = create_server(port=0, data=self.data, write_token="paired-example")
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)

    def close_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def test_usage_endpoint_exposes_live_meter_and_unknowns(self):
        from panel.usage import GitHubUsage

        def fetch(path, params=None):
            if path == "/user":
                return {"login": "example"}
            return {"usageItems": [{"product": "Copilot", "sku": "Copilot Premium Request",
                                    "unitType": "requests", "grossQuantity": 80}]}

        source = GitHubUsage(fetch=fetch, premium_limit=100)
        self.data._meters = {"copilot-agent": source.copilot}
        status, body = request(self.server, "/v1/usage")
        reading = next(item for item in body["lanes"] if item["lane"] == "copilot-agent")
        self.assertEqual(status, 200)
        self.assertEqual(reading["warning"], "80 percent")
        self.assertEqual(reading["sessions_used"], "unknown")
        self.assertEqual(reading["premium_requests_left"], 20)
        self.assertIn("measurements", body)
        self.assertEqual(body["ledger_available"], "unknown")

    def test_usage_and_morning_report_expose_sanitized_measurements(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "routing.jsonl"
            ledger = Ledger(path)
            ledger.append(
                event="lane_measurement", lane="phone", kind="code", privacy="public",
                error="passed", next_action="done", reference="job-example",
                occurred_at=timestamp(timedelta(minutes=-5)),
                measurement={"duration_seconds": 2.5, "reported_tokens": 24,
                             "reported_requests": "unknown", "retries": 1},
            )
            ledger.append(
                event="lane_measurement", lane="phone", kind="code", privacy="kid",
                error="passed", next_action="done", reference="kid-example",
                occurred_at=timestamp(timedelta(minutes=-4)),
                measurement={"duration_seconds": 1, "reported_tokens": 100,
                             "reported_requests": 1, "retries": 0},
            )
            data = PanelData(ledger_path=path, score_store=self.data._score_store, meters={})

            usage = data.usage()
            self.assertTrue(usage["ledger_available"])
            summary = next(
                item for item in usage["measurements"]
                if item["lane"] == "phone" and item["kind"] == "code"
            )
            self.assertEqual(summary["reported_tokens"], 24)
            self.assertEqual(summary["reported_requests"], "unknown")
            report = data.morning_report(datetime.now(timezone.utc) - timedelta(hours=1))
            self.assertTrue(report["lane_measurements"]["available"])
            events = report["lane_measurements"]["measurements"]
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["duration_seconds"], 2.5)
            self.assertEqual(events[0]["retries"], 1)
            self.assertNotIn("kid-example", json.dumps(report))

    def test_api_remains_available_when_score_store_is_unavailable(self):
        with patch("panel.api.LaneScoreStore", side_effect=sqlite3.OperationalError):
            data = PanelData(meters={})
        self.assertEqual(data.usage()["measurements"], "unknown")
        self.assertEqual(data.usage()["ledger_available"], "unknown")
        self.assertEqual(data.morning_report(datetime.now(timezone.utc))["lane_measurements"], {
            "available": "unknown", "measurements": None,
        })

    def test_server_binds_to_loopback_by_default(self):
        self.assertTrue(ipaddress.ip_address(self.server.server_address[0]).is_loopback)

    def test_phone_node_telemetry_is_optional_and_validated(self):
        node = {"node_id": "phone", "model_id": None, "last_seen": timestamp(),
                "queue_depth": 0, "current_job": None}
        self.data.set_nodes([node])
        self.assertNotIn("battery", request(self.server, "/v1/nodes")[1]["nodes"][0])
        self.data.set_nodes([{**node, "battery": 0, "charging": True, "wifi": False}])
        result = request(self.server, "/v1/nodes")[1]["nodes"][0]
        self.assertEqual((result["battery"], result["charging"], result["wifi"]),
                         (0, True, False))
        for field, value in (("battery", 101), ("battery", False),
                             ("charging", "yes"), ("wifi", None)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.data.set_nodes([{**node, field: value}])

    def test_get_endpoints_return_expected_contracts_without_job_content(self):
        expected = {
            "/v1/nodes": "nodes",
            "/v1/queue": "lanes",
            "/v1/lanes": "lanes",
            "/v1/approvals": "approvals",
            "/v1/stalled": "items",
            "/v1/logs?tail=10": "logs",
        }
        for path, key in expected.items():
            with self.subTest(path=path):
                status, body = request(self.server, path)
                self.assertEqual(status, 200)
                self.assertEqual(set(body), {key})
                self.assertNotIn("must not appear", json.dumps(body))
        status, body = request(self.server, "/v1/usage")
        self.assertEqual(status, 200)
        self.assertEqual(
            set(body),
            {"lanes", "measurements", "ledger_available", "merge_readiness",
             "calibration", "honesty"},
        )
        self.assertEqual(body["measurements"], [])
        self.assertEqual(body["ledger_available"], "unknown")
        queue_body = request(self.server, "/v1/queue")[1]
        sample_lane = next(lane for lane in queue_body["lanes"] if lane["lane"] == "sample")
        self.assertEqual(sample_lane["jobs"][0]["privacy"], "public")
        logs = request(self.server, "/v1/logs")[1]["logs"]
        self.assertEqual(logs[1]["event"], "redacted")
        self.assertIsNone(logs[1]["lane"])

    def test_log_tail_is_bounded_and_validated(self):
        self.assertEqual(request(self.server, "/v1/logs?tail=0")[0], 400)
        self.assertEqual(request(self.server, "/v1/logs?tail=1001")[0], 400)
        self.assertEqual(request(self.server, "/v1/logs?tail=1&other=2")[0], 400)

    def test_approval_writes_require_token_and_only_allow_pending_actions(self):
        path = "/v1/approvals/approval-example"
        self.assertEqual(request(self.server, path, method="POST",
                                 body={"action": "approve"})[0], 401)
        self.assertEqual(request(self.server, path, method="POST",
                                 body={"action": "approve"}, token="wrong")[0], 401)
        status, result = request(self.server, path, method="POST",
                                 body={"action": "approve"}, token="paired-example")
        self.assertEqual((status, result["status"]), (200, "approved"))
        self.assertEqual(request(self.server, path, method="POST",
                                 body={"action": "decline"}, token="paired-example")[0], 409)

    def test_approval_rejects_malformed_requests_and_unknown_ids(self):
        path = "/v1/approvals/approval-example"
        status, _ = request(self.server, path, method="POST", body={"action": "other"},
                            token="paired-example")
        self.assertEqual(status, 400)
        status, _ = request(self.server, "/v1/approvals/missing", method="POST",
                            body={"action": "decline"}, token="paired-example")
        self.assertEqual(status, 404)

    def test_approval_id_is_decoded_from_its_path_segment(self):
        self.data.set_approvals([{
            "id": "sample/group",
            "kind": "outbound_send",
            "privacy": "public",
            "requested_at": timestamp(),
        }])
        status, result = request(
            self.server, "/v1/approvals/sample%2Fgroup", method="POST",
            body={"action": "decline"}, token="paired-example",
        )
        self.assertEqual((status, result["status"]), (200, "declined"))

    def test_takeover_requires_token_approval_and_trusted_handoff(self):
        destination = next(lane["name"] for lane in self.data._lanes
                           if lane["on"] and not lane.get("owner_only"))
        path = "/v1/queue/job-example/takeover"
        self.assertEqual(request(self.server, path, method="POST",
                                 body={"lane": destination})[0], 401)
        self.assertEqual(request(self.server, path, method="POST",
                                 body={"lane": destination}, token="paired-example")[0], 503)
        handoff = Mock(return_value=False)
        self.server.takeover = handoff
        status, pending = request(self.server, path, method="POST",
                                  body={"lane": destination}, token="paired-example")
        self.assertEqual((status, pending["status"]), (201, "pending"))
        handoff.assert_not_called()
        status, decision = request(self.server, "/v1/approvals/" + pending["id"],
                                   method="POST", body={"action": "approve"},
                                   token="paired-example")
        self.assertEqual((status, decision["action_status"]), (200, "refused"))
        handoff.assert_not_called()
        self.assertEqual(request(self.server, "/v1/approvals/" + pending["id"],
                                 method="POST", body={"action": "approve"},
                                 token="paired-example")[0], 409)

    def test_takeover_decline_and_private_refusal(self):
        destination = next(lane["name"] for lane in self.data._lanes
                           if lane["on"] and not lane.get("owner_only"))
        self.server.takeover = Mock(return_value=True)
        self.assertEqual(request(self.server, "/v1/queue/kid-example/takeover",
                                 method="POST", body={"lane": destination},
                                 token="paired-example")[0], 400)
        status, pending = request(self.server, "/v1/queue/job-example/takeover",
                                  method="POST", body={"lane": destination},
                                  token="paired-example")
        self.assertEqual(status, 201)
        status, result = request(self.server, "/v1/approvals/" + pending["id"],
                                 method="POST", body={"action": "decline"},
                                 token="paired-example")
        self.assertEqual((status, result["action_status"]), (200, "declined"))
        self.server.takeover.assert_not_called()

    def test_takeover_binds_destination_and_rejects_duplicate_requests(self):
        destination = next(lane["name"] for lane in self.data._lanes
                           if lane["on"] and not lane.get("owner_only"))
        self.server.takeover = Mock(return_value=True)
        path = "/v1/queue/job-example/takeover"
        args = {"method": "POST", "token": "paired-example"}
        self.assertEqual(request(self.server, path, body={"lane": "unknown"}, **args)[0], 400)
        status, pending = request(self.server, path, body={"lane": destination}, **args)
        self.assertEqual(status, 201)
        self.assertEqual(request(self.server, path, body={"lane": destination}, **args)[0], 400)
        status, result = request(self.server, "/v1/approvals/" + pending["id"],
                                 body={"action": "approve"}, **args)
        self.assertEqual((status, result["action_status"]), (200, "refused"))
        self.server.takeover.assert_not_called()

    def test_takeover_refuses_unverified_deepseek_and_capability(self):
        self.data._lanes = [
            {"name": "deepseek-test", "provider": "deepseek", "on": True,
             "capabilities": {"code": "strong"}},
            {"name": "unknown-test", "provider": "other", "on": True,
             "capabilities": {"code": "unknown"}},
        ]
        self.server.takeover = Mock(return_value=True)
        path = "/v1/queue/job-example/takeover"
        for lane in ("deepseek-test", "unknown-test"):
            status, pending = request(self.server, path, method="POST",
                                      body={"lane": lane}, token="paired-example")
            self.assertEqual(status, 201)
            status, decision = request(self.server, "/v1/approvals/" + pending["id"],
                                       method="POST", body={"action": "approve"},
                                       token="paired-example")
            self.assertEqual((status, decision["action_status"]), (200, "refused"))
        self.server.takeover.assert_not_called()

    def test_parent_id_is_bounded_metadata(self):
        self.data.set_queue([{"job_id": "child", "parent_id": "parent", "lane": "sample",
                              "privacy": "public", "status": "queued", "payload": "hidden"}])
        body = request(self.server, "/v1/queue")[1]
        child = next(lane for lane in body["lanes"] if lane["lane"] == "sample")["jobs"][0]
        self.assertEqual(child["parent_id"], "parent")
        self.assertNotIn("hidden", json.dumps(body))
        with self.assertRaises(ValueError):
            self.data.set_queue([{"job_id": "child", "parent_id": "not a label", "lane": "sample"}])

    def test_parent_envelope_is_optional_and_validated(self):
        from panel.envelope import validate
        envelope = job()
        validate(envelope)
        validate({**envelope, "parent_id": str(uuid4())})
        for parent in ("bad", envelope["id"]):
            with self.assertRaises(ValueError):
                validate({**envelope, "parent_id": parent})

    def test_offline_assets_are_served(self):
        for path in ("/offline.js", "/service-worker.js"):
            with self.subTest(path=path):
                with urlopen(f"http://localhost:{self.server.server_address[1]}{path}") as response:
                    self.assertEqual(response.status, 200)
                    self.assertIn("javascript", response.headers["Content-Type"])
                    self.assertTrue(response.read())

    def test_idempotency_reservation_replay_conflict_and_uncertainty(self):
        from panel.api import PanelRequestHandler
        uri = "file:panel-test-" + uuid4().hex + "?mode=memory&cache=shared"
        keeper = sqlite3.connect(uri, uri=True)
        keeper.execute("""CREATE TABLE actions (
            key TEXT PRIMARY KEY, digest TEXT NOT NULL, instance TEXT NOT NULL,
            status INTEGER, response TEXT
        )""")
        keeper.commit()
        self.addCleanup(keeper.close)
        with patch.object(PanelRequestHandler, "_idempotency_connect",
                          side_effect=lambda: sqlite3.connect(uri, uri=True)):
            path = "/v1/approvals/approval-example"
            args = dict(method="POST", body={"action": "approve"}, token="paired-example",
                        key="action-1")
            first = request(self.server, path, **args)
            self.assertEqual(first[0], 200)
            self.assertEqual(request(self.server, path, **args), first)
            self.assertEqual(request(self.server, path, **{**args, "body": {"action": "decline"}}),
                             (409, {"error": "idempotency_conflict"}))
            self.data._instance_id = "restarted"
            self.assertEqual(request(self.server, path, **args),
                             (409, {"error": "idempotency_uncertain"}))
            with keeper:
                keeper.execute("UPDATE actions SET status=NULL WHERE key='action-1'")
            self.assertEqual(request(self.server, path, **args),
                             (409, {"error": "idempotency_uncertain"}))

    def test_keyed_write_without_persistent_store_fails_closed(self):
        self.data._idempotency_db = None
        status, result = request(self.server, "/v1/approvals/approval-example",
                                 method="POST", body={"action": "approve"},
                                 token="paired-example", key="offline-1")
        self.assertEqual((status, result), (503, {"error": "idempotency_unavailable"}))
        self.assertEqual(self.data.approvals()["approvals"][0]["status"], "pending")

    def test_default_action_store_preserves_keyed_controls_across_restart(self):
        home = Path.cwd() / (".panel-action-check-" + uuid4().hex)
        home.mkdir(mode=0o700)
        self.addCleanup(shutil.rmtree, home)
        self.data._idempotency_db = home / ".local/state/opencode-panel/panel-actions.sqlite3"
        self.data._default_action_store = True
        controls = JobControls()
        controls.start("job-example")
        self.data._controls = controls
        path = "/v1/queue/job-example/control"
        args = dict(method="POST", body={"action": "pause"}, token="paired-example",
                    key="default-store")
        with patch.object(Path, "home", return_value=home), \
             patch.object(Path, "is_relative_to", return_value=False):
            first = request(self.server, path, **args)
            self.assertEqual(first[0], 200)
            self.data._instance_id = "restarted"
            self.assertEqual(request(self.server, path, **args), first)
            database = self.data._idempotency_db
            self.assertEqual(database.parent.stat().st_mode & 0o777, 0o700)
            self.assertEqual(database.stat().st_mode & 0o777, 0o600)

    def test_default_action_store_rejects_symlinked_state_path(self):
        home = Path.cwd() / (".panel-action-check-" + uuid4().hex)
        home.mkdir(mode=0o700)
        self.addCleanup(shutil.rmtree, home)
        (home / ".local").symlink_to(home, target_is_directory=True)
        self.data._idempotency_db = home / ".local/state/opencode-panel/panel-actions.sqlite3"
        self.data._default_action_store = True
        with patch.object(Path, "home", return_value=home), \
             patch.object(Path, "is_relative_to", return_value=False):
            status, body = request(self.server, "/v1/approvals/approval-example",
                                   method="POST", body={"action": "approve"},
                                   token="paired-example", key="unsafe-home")
        self.assertEqual((status, body), (503, {"error": "idempotency_unavailable"}))
        self.assertEqual(self.data.approvals()["approvals"][0]["status"], "pending")

    def test_concurrent_idempotent_action_executes_at_most_once(self):
        from panel.api import PanelRequestHandler
        uri = "file:panel-test-" + uuid4().hex + "?mode=memory&cache=shared"
        keeper = sqlite3.connect(uri, uri=True)
        keeper.execute("""CREATE TABLE actions (
            key TEXT PRIMARY KEY, digest TEXT NOT NULL, instance TEXT NOT NULL,
            status INTEGER, response TEXT
        )""")
        keeper.commit()
        self.addCleanup(keeper.close)
        entered, release = threading.Event(), threading.Event()
        calls = []

        def action(kind, target):
            calls.append((kind, target))
            entered.set()
            release.wait(2)

        self.server.actions = action
        lane = self.data._lanes[0]["name"]
        approval = self.data.request_action("lane_switch", {"lane": lane, "on": True})
        args = dict(method="POST", body={"action": "approve"}, token="paired-example",
                    key="concurrent-action")
        path = "/v1/approvals/" + approval["id"]
        with patch.object(PanelRequestHandler, "_idempotency_connect",
                          side_effect=lambda: sqlite3.connect(uri, uri=True)):
            try:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    first = pool.submit(request, self.server, path, **args)
                    self.assertTrue(entered.wait(2))
                    second = request(self.server, path, **args)
                    self.assertEqual(second, (409, {"error": "idempotency_uncertain"}))
                    release.set()
                    self.assertEqual(first.result()[0], 200)
            finally:
                release.set()
        self.assertEqual(len(calls), 1)

    def test_running_job_controls_reach_worker_checkpoint(self):
        controls = JobControls()
        controls.start("job/example")
        self.data._controls = controls
        self.data.set_queue([{"job_id": "job/example", "lane": "sample",
                              "privacy": "public", "status": "running"}])
        path = "/v1/queue/job%2Fexample/control"
        self.assertEqual(request(self.server, path, method="POST",
                                 body={"action": "pause"})[0], 401)
        self.assertEqual(request(self.server, path, method="POST", token="wrong",
                                 body={"action": "pause"})[0], 401)
        for body in ({"action": "steer"}, {"action": "steer", "note": " "},
                     {"action": "steer", "note": "a" * 501},
                     {"action": "pause", "note": "not allowed"}, {"action": []}):
            self.assertEqual(request(self.server, path, method="POST",
                                     token="paired-example", body=body)[0], 400)
        status, result = request(self.server, path, method="POST",
                                 token="paired-example", body={"action": "pause"})
        self.assertEqual((status, result["paused"]), (200, True))
        self.assertEqual(request(self.server, path, method="POST", token="paired-example",
                                 body={"action": "pause"})[0], 409)
        self.assertEqual(request(self.server, path, method="POST", token="paired-example",
                                 body={"action": "steer", "note": "example note"})[0], 200)
        queue = request(self.server, "/v1/queue")[1]
        self.assertNotIn("example note", json.dumps(queue))
        lane = next(lane for lane in queue["lanes"] if lane["lane"] == "sample")
        self.assertTrue(lane["jobs"][0]["control"]["paused"])
        entered = threading.Event()
        completed = threading.Event()
        notes = []

        def checkpoint():
            entered.set()
            notes.append(controls.checkpoint("job/example", 2))
            completed.set()

        thread = threading.Thread(target=checkpoint)
        thread.start()
        self.assertTrue(entered.wait(1))
        self.assertFalse(completed.wait(0.05))
        self.assertEqual(request(self.server, path, method="POST", token="paired-example",
                                 body={"action": "resume"})[0], 200)
        self.assertTrue(completed.wait(1))
        thread.join()
        self.assertEqual(notes, ["example note"])
        self.assertEqual(controls.checkpoint("job/example", 1), "")
        controls.finish("job/example")
        self.assertEqual(request(self.server, path, method="POST", token="paired-example",
                                 body={"action": "pause"})[0], 404)

    def test_control_unavailable_and_pause_timeout(self):
        path = "/v1/queue/missing/control"
        self.assertEqual(request(self.server, path, method="POST", token="paired-example",
                                 body={"action": "pause"})[0], 503)
        controls = JobControls()
        controls.start("missing")
        self.data._controls = controls
        self.assertEqual(request(self.server, path, method="POST", token="paired-example",
                                 body={"action": "pause"})[0], 200)
        with self.assertRaises(TimeoutError):
            controls.checkpoint("missing", 0.01)
        controls.finish("missing")

    def test_control_note_limit_and_lifecycle(self):
        controls = JobControls()
        controls.start("running")
        for _ in range(20):
            self.assertIsNone(controls.control("running", "steer", "note")[1])
        self.assertEqual(controls.control("running", "steer", "note")[1], "conflict")
        self.assertEqual(controls.checkpoint("running", 1), "\n".join(["note"] * 20))
        self.assertIsNone(controls.control("running", "steer", "next")[1])
        controls.finish("running")
        controls.start("running")
        self.assertEqual(controls.checkpoint("running", 1), "")
        self.assertEqual(controls.control("running", "resume")[1], "conflict")

    def test_sqlite_control_lifecycle_and_private_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "control.db"
            first = SQLiteJobControls(path)
            second = SQLiteJobControls(path)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            first.start("job")
            with self.assertRaises(ValueError):
                second.start("job")
            self.assertEqual(second.control("job", "resume")[1], "conflict")
            self.assertIsNone(second.control("job", "pause")[1])
            self.assertIsNone(second.control("job", "steer", "one")[1])
            with self.assertRaises(TimeoutError):
                first.checkpoint("job", 0.02)
            self.assertIsNone(second.control("job", "resume")[1])
            self.assertEqual(first.checkpoint("job", 1), "one")
            self.assertEqual(first.checkpoint("job", 1), "")
            second.control("job", "steer", "discarded")
            first.finish("job")
            first.start("job")
            self.assertEqual(second.checkpoint("job", 1), "")
            first.finish("job")
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                SQLiteJobControls(path)

    def test_sqlite_control_updates_are_atomic_across_clients(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "control.db"
            first = SQLiteJobControls(path)
            second = SQLiteJobControls(path)
            first.start("job")
            with ThreadPoolExecutor(max_workers=8) as pool:
                errors = list(pool.map(
                    lambda i: (first if i % 2 else second).control("job", "steer", str(i))[1],
                    range(25),
                ))
            self.assertEqual(errors.count(None), 20)
            self.assertEqual(errors.count("conflict"), 5)
            self.assertEqual(len(first.checkpoint("job", 1).splitlines()), 20)
            first.finish("job")

    def test_http_controls_reach_pipeline_next_step(self):
        controls = JobControls()
        controls.start("integration")
        self.data._controls = controls
        entered = threading.Event()
        release = threading.Event()
        prompts = []

        def complete(prompt):
            prompts.append(prompt)
            if "Step 1:" in prompt:
                entered.set()
                if not release.wait(2):
                    raise RuntimeError("test timed out")
            return "print('ok')"

        chatbot = Mock()
        chatbot.complete.side_effect = complete
        ledger = Mock()
        gate = Mock()
        gate.decide.return_value = {"action": "auto_approve", "reason": "ok"}
        pipeline = Pipeline({"pipeline": {"max_seconds": 5}}, chatbot, ledger, Mock(),
                            gate=gate, checkpoint=controls.checkpoint)
        pipeline._sandbox.run_checks = Mock(return_value={"ok": True, "error": ""})
        results = []
        worker = threading.Thread(target=lambda: results.append(pipeline.run({
            "id": "integration", "text": "example", "steps": ["first", "second"],
        })))
        worker.start()
        try:
            self.assertTrue(entered.wait(2))
            path = "/v1/queue/integration/control"
            for body in ({"action": "pause"}, {"action": "steer", "note": "sample direction"}):
                self.assertEqual(request(self.server, path, method="POST",
                                         token="paired-example", body=body)[0], 200)
            release.set()
            worker.join(0.1)
            self.assertTrue(worker.is_alive())
            self.assertFalse(any("Step 2:" in prompt for prompt in prompts))
            self.assertEqual(request(self.server, path, method="POST", token="paired-example",
                                     body={"action": "resume"})[0], 200)
            worker.join(2)
            self.assertFalse(worker.is_alive())
            self.assertEqual(results[0]["status"], "packaged")
            self.assertIn("sample direction", next(p for p in prompts if "Step 2:" in p))
            self.assertNotIn("sample direction", str(ledger.record.call_args_list))
        finally:
            release.set()
            controls.control("integration", "resume")
            worker.join(6)
            controls.finish("integration")

    def test_separate_factory_process_uses_configured_control_state(self):
        with tempfile.TemporaryDirectory() as directory:
            db = str(Path(directory) / "controls.sqlite3")
            with patch.dict(os.environ, {"FACTORY_CONTROL_DB": db}):
                self.server.data = PanelData(lanes=[], jobs=[{
                    "job_id": "integration", "lane": "local", "privacy": "public",
                    "status": "running",
                }])
                ctx = multiprocessing.get_context("spawn")
                entered, release = ctx.Event(), ctx.Event()
                receiver, sender = ctx.Pipe(duplex=False)
                worker = ctx.Process(target=factory_control_worker,
                                     args=(directory, entered, release, sender))
                worker.start()
                sender.close()
                try:
                    self.assertTrue(entered.wait(3))
                    path = "/v1/queue/integration/control"
                    self.assertEqual(request(self.server, path, method="POST",
                                             body={"action": "pause"})[0], 401)
                    for body in ({"action": "pause"},
                                 {"action": "steer", "note": "sample direction"}):
                        self.assertEqual(request(self.server, path, method="POST",
                                                 token="paired-example", body=body)[0], 200)
                    self.assertTrue(request(self.server, "/v1/queue")[1]["lanes"][0]
                                    ["jobs"][0]["control"]["paused"])
                    release.set()
                    self.assertFalse(receiver.poll(0.15))
                    self.assertEqual(request(self.server, path, method="POST",
                                             token="paired-example", body={"action": "resume"})[0], 200)
                    self.assertTrue(receiver.poll(4))
                    status, prompts = receiver.recv()
                    self.assertEqual(status, "packaged")
                    self.assertIn("sample direction", next(p for p in prompts if "Step 2:" in p))
                    worker.join(3)
                    self.assertEqual(worker.exitcode, 0)
                    self.assertNotIn("sample direction", (Path(directory) / "ledger").read_text())
                    self.assertEqual(request(self.server, path, method="POST",
                                             token="paired-example", body={"action": "pause"})[0], 404)
                finally:
                    release.set()
                    if worker.is_alive():
                        worker.terminate()
                    worker.join(3)
                    receiver.close()

    def test_control_fixtures_match_openapi(self):
        try:
            import jsonschema
            import yaml
        except ImportError:
            self.skipTest("schema validation requires PyYAML and jsonschema")
        root = Path(__file__).resolve().parents[1]
        contract = yaml.safe_load((root / "api/openapi.yaml").read_text())
        resolver = jsonschema.RefResolver.from_schema(contract)
        for fixture, schema in (("control-pause", "JobControlAction"),
                                ("control-resume", "JobControlAction"),
                                ("control-steer", "JobControlAction"),
                                ("control-paused", "JobControlResult")):
            validator = jsonschema.Draft202012Validator(
                contract["components"]["schemas"][schema], resolver=resolver)
            validator.validate(json.loads((root / "api/fixtures" / (fixture + ".json")).read_text()))
    def test_action_requests_require_approval_and_record_outcomes(self):
        calls = []
        self.server.actions = lambda kind, target: calls.append((kind, target))
        lane = self.data.lanes()["lanes"][0]
        payload = {"kind": "lane_switch", "target": {"lane": lane["name"], "on": not lane["on"]}}
        self.assertEqual(request(self.server, "/v1/approvals", method="POST", body=payload)[0], 401)
        status, pending = request(self.server, "/v1/approvals", method="POST",
                                  body=payload, token="paired-example")
        self.assertEqual((status, pending["status"], calls), (201, "pending", []))
        self.assertEqual(pending["requested_by"], "Panel API")
        self.assertEqual(pending["approval_effect"],
                         "Enable the selected lane." if payload["target"]["on"]
                         else "Disable the selected lane.")
        path = "/v1/approvals/" + pending["id"]
        status, decision = request(self.server, path, method="POST",
                                   body={"action": "approve"}, token="paired-example")
        self.assertEqual((status, decision["action_status"]), (200, "completed"))
        self.assertEqual(calls, [(payload["kind"], payload["target"])])
        self.assertEqual(request(self.server, path, method="POST",
                                 body={"action": "approve"}, token="paired-example")[0], 409)
        _, pending = request(self.server, "/v1/approvals", method="POST",
                             body=payload, token="paired-example")
        request(self.server, "/v1/approvals/" + pending["id"], method="POST",
                body={"action": "decline"}, token="paired-example")
        self.assertEqual(len(calls), 1)
        self.server.actions = None
        _, pending = request(self.server, "/v1/approvals", method="POST",
                             body=payload, token="paired-example")
        _, decision = request(self.server, "/v1/approvals/" + pending["id"], method="POST",
                              body={"action": "approve"}, token="paired-example")
        self.assertEqual(decision["action_status"], "not_connected")
        self.assertEqual(self.data.approvals()["approvals"][-1]["action_status"], "not_connected")
        self.assertEqual(self.data.logs(100)["logs"][-1]["next"], "not_connected")

    def test_api_serves_persisted_controller_approvals_as_read_only_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            controller = Controller(Path(directory) / "state", lanes=[])
            self.addCleanup(controller.close)
            public = job(approval="micah")
            private = job(
                privacy="kid", target="laptop", payload={}, payload_ref="private-reference",
                approval="micah",
            )
            controller.submit(public, requested_by="Flow flow-example")
            controller.submit(private, requested_by="Flow child-flow")
            self.data = PanelData(controller_state_dir=controller.state_dir)
            self.server.data = self.data

            status, body = request(self.server, "/v1/approvals")
            self.assertEqual(status, 200)
            by_id = {item["id"]: item for item in body["approvals"]}
            self.assertEqual(by_id[public["id"]]["requested_by"], "Flow flow-example")
            self.assertEqual(by_id[public["id"]]["approval_effect"], "Run the approved flow task.")
            self.assertEqual(by_id[public["id"]]["approval_source"], "controller")
            self.assertEqual(by_id[private["id"]]["requested_by"], "unknown — not recorded")
            self.assertEqual(by_id[private["id"]]["approval_effect"], "Run the approved job.")
            self.assertNotIn("private-reference", json.dumps(body))

            self.assertEqual(
                request(self.server, f"/v1/approvals/{public['id']}", method="POST",
                        body={"action": "approve"}, token="paired-example")[0],
                403,
            )

    def test_api_displays_legacy_controller_approval_without_attribution(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "legacy-state"
            state.mkdir(mode=0o700)
            task = job(approval="micah")
            with sqlite3.connect(state / "controller.sqlite3") as db:
                db.execute(
                    "CREATE TABLE jobs (id TEXT, idempotency_key TEXT, envelope TEXT, "
                    "state TEXT, lane TEXT, created TEXT, progress TEXT, approved INTEGER, result TEXT)",
                )
                db.execute(
                    "INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?)",
                    (task["id"], task["idempotency_key"], json.dumps(task), "approval",
                     None, timestamp(), timestamp(), 0, None),
                )
            self.server.data = PanelData(controller_state_dir=state)
            items = request(self.server, "/v1/approvals")[1]["approvals"]
            item = next(value for value in items if value["id"] == task["id"])
            self.assertEqual(item["requested_by"], "unknown — not recorded")
            self.assertEqual(item["approval_effect"], "unknown — not recorded")

    def test_requeue_only_accepts_failed_jobs_and_records_ledger(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "routing.jsonl"
            self.data._ledger_path = path
            self.data.set_queue([{"job_id": "failed-example", "lane": "sample",
                                  "privacy": "public", "status": "failed"}])
            payload = {"kind": "requeue", "target": {"job_id": "failed-example"}}
            status, approval = request(self.server, "/v1/approvals", method="POST",
                                       body=payload, token="paired-example")
            self.assertEqual(status, 201)
            self.assertEqual(approval["requested_by"], "Panel API")
            self.assertEqual(approval["approval_effect"], "Re-queue the failed job.")
            self.assertEqual(json.loads(path.read_text().splitlines()[0])["reference"], "failed-example")
            payload["target"]["job_id"] = "missing"
            self.assertEqual(request(self.server, "/v1/approvals", method="POST",
                                     body=payload, token="paired-example")[0], 400)
            self.data._ledger_path = Path(directory) / "missing" / "routing.jsonl"
            payload["target"]["job_id"] = "failed-example"
            self.assertEqual(request(self.server, "/v1/approvals", method="POST",
                                     body=payload, token="paired-example")[0], 503)

    def test_takeover_approval_records_who_asked_and_what_it_does(self):
        self.server.takeover = Mock(return_value=True)
        target_lane = next(lane["name"] for lane in self.data._lanes
                           if lane["on"] and not lane.get("owner_only"))
        self.data.set_queue([{"job_id": "running-example", "lane": "sample",
                              "privacy": "public", "status": "running"}])
        path = "/v1/queue/running-example/takeover"
        status, approval = request(self.server, path, method="POST",
                                   body={"lane": target_lane}, token="paired-example")
        self.assertEqual(status, 201)
        self.assertEqual(approval["requested_by"], "Panel API")
        self.assertEqual(approval["approval_effect"],
                         f"Move the job to the {target_lane} lane.")
        # A second pending takeover for the same job is refused.
        self.assertEqual(request(self.server, path, method="POST",
                                 body={"lane": target_lane}, token="paired-example")[0], 400)
        listed = request(self.server, "/v1/approvals")[1]["approvals"]
        item = next(value for value in listed if value["id"] == approval["id"])
        self.assertEqual(item["requested_by"], "Panel API")
        self.assertEqual(item["approval_effect"], f"Move the job to the {target_lane} lane.")
        status, decision = request(
            self.server, "/v1/approvals/" + approval["id"], method="POST",
            body={"action": "approve"}, token="paired-example")
        # Queue snapshots carry no trusted job kind, so the handoff is refused, not run.
        self.assertEqual((status, decision["action_status"]), (200, "refused"))
        self.server.takeover.assert_not_called()
        # Private jobs cannot be taken over.
        self.data.set_queue([{"job_id": "kid-example", "lane": "sample",
                              "privacy": "kid", "status": "running"}])
        self.assertEqual(request(self.server, "/v1/queue/kid-example/takeover",
                                 method="POST", body={"lane": target_lane},
                                 token="paired-example")[0], 400)

    def test_malformed_ledger_line_does_not_hide_valid_records(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ledger.jsonl"
            valid = json.dumps({
                "time": timestamp(), "event": "decision", "lane": "sample",
                "kind": "code", "privacy": "public", "error": None, "next": "selected",
            }).encode()
            path.write_bytes(valid + b"\n\xff\n" + valid + b"\n")
            logs = PanelData(ledger_path=path).logs(10)["logs"]
            self.assertEqual(len(logs), 2)
            self.assertEqual([item["event"] for item in logs], ["decision", "decision"])

    def test_missing_log_privacy_is_redacted_by_default(self):
        self.data.set_logs([{
            "time": timestamp(),
            "event": "decision",
            "lane": "unknown-lane",
            "kind": "code",
            "next": "selected",
        }])
        status, response = request(self.server, "/v1/logs")
        self.assertEqual(status, 200)
        self.assertEqual(response["logs"][0]["privacy"], "kid")
        self.assertEqual(response["logs"][0]["event"], "redacted")
        self.assertIsNone(response["logs"][0]["lane"])

    def test_project_metadata_is_safe_and_child_logs_are_redacted(self):
        self.data.set_queue([
            {"job_id": "job-example", "lane": "sample", "privacy": "public",
             "status": "queued", "target_repo": "example/project"},
            {"job_id": "kid-example", "lane": "sample", "privacy": "kid",
             "status": "queued", "target_repo": "example/private"},
        ])
        self.data.set_logs([
            {"time": timestamp(), "privacy": "public", "event": "decision",
             "reference": "job-example", "target_repo": "example/project"},
            {"time": timestamp(), "privacy": "kid", "event": "decision",
             "reference": "kid-example", "target_repo": "example/private"},
        ])
        queue = next(lane for lane in self.data.queue()["lanes"] if lane["lane"] == "sample")
        self.assertEqual(queue["jobs"][0]["target_repo"], "example/project")
        self.assertNotIn("target_repo", queue["jobs"][1])
        logs = self.data.logs(10)["logs"]
        self.assertEqual(logs[0]["target_repo"], "example/project")
        self.assertNotIn("example/private", json.dumps(logs))

    def test_routed_kid_job_is_redacted_by_logs_endpoint(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "decisions.jsonl"
            lane = {
                "name": "local-kid-lane",
                "on": True,
                "kid_safe": True,
                "automatic": True,
                "target": "laptop",
                "provider": "local",
                "backup": None,
                "capabilities": {"code": "ok"},
            }
            task = {
                "version": "adapter/1",
                "id": str(uuid4()),
                "kind": "code",
                "target": "laptop",
                "privacy": "kid",
                "payload": {"text": "fictional child content"},
                "payload_ref": None,
                "priority": 1,
                "idempotency_key": str(uuid4()),
                "deadline": None,
                "approval": "none",
                "reply_to": "queue",
                "created": timestamp(),
            }
            from panel.tests.test_panel import certified_fixture
            result = Router([certified_fixture(lane)], Ledger(path)).route(task)
            self.assertEqual(result["status"], "selected")
            stored = json.loads(path.read_text().splitlines()[0])
            self.assertEqual(stored["privacy"], "kid")

            server = create_server(port=0, data=PanelData(ledger_path=path))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                status, response = request(server, "/v1/logs")
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)
            self.assertEqual(status, 200)
            self.assertEqual(response["logs"][0]["privacy"], "kid")
            self.assertEqual(response["logs"][0]["event"], "redacted")
            self.assertIsNone(response["logs"][0]["lane"])
            self.assertNotIn("fictional child content", json.dumps(response))

    def test_stalled_identifies_nodes_and_lanes_without_daily_progress(self):
        self.data.set_nodes([{
            "node_id": "old-node",
            "model_id": None,
            "last_seen": timestamp(timedelta(days=-2)),
            "queue_depth": 0,
            "current_job": None,
        }])
        self.data.set_lane_progress("old-lane", timestamp(timedelta(days=-2)))
        items = request(self.server, "/v1/stalled")[1]["items"]
        self.assertEqual({(item["type"], item["id"]) for item in items},
                         {("node", "old-node"), ("lane", "old-lane")})

    def test_events_stream_emits_after_queue_change(self):
        connection = http.client.HTTPConnection("localhost", self.server.server_address[1],
                                                timeout=3)
        self.addCleanup(connection.close)
        connection.request("GET", "/v1/events")
        response = connection.getresponse()
        self.assertEqual(response.status, 200)
        self.assertEqual(response.getheader("Content-Type").split(";")[0], "text/event-stream")
        self.data.set_queue([{
            "job_id": "changed-job", "lane": "sample", "privacy": "public",
            "status": "queued",
        }])
        lines = [response.readline().decode().strip() for _ in range(2)]
        self.assertEqual(lines[0], "event: queue_changed")
        self.assertEqual(json.loads(lines[1][6:])["type"], "queue_changed")
        connection.close()

    def test_work_queue_read_metadata_is_optional_and_bounded(self):
        job = {"job_id": "sample-job", "lane": "sample-lane", "privacy": "public",
               "status": "running", "work_category": "training", "batch_id": "sample-batch",
               "auto_run": True, "finish_at": "2027-01-03T00:00:00Z"}
        cleaned = PanelData._clean_job(job)
        for key in ("work_category", "batch_id", "auto_run", "finish_at"):
            self.assertEqual(cleaned[key], job[key])
        missing = PanelData._clean_job({key: value for key, value in job.items()
                                       if key not in ("work_category", "batch_id", "auto_run", "finish_at")})
        for key in ("work_category", "batch_id", "auto_run", "finish_at"):
            self.assertNotIn(key, missing)
        bad = PanelData._clean_job({**job, "work_category": "invented",
            "batch_id": "../unsafe", "auto_run": "yes", "finish_at": "tomorrow"})
        for key in ("work_category", "batch_id", "auto_run", "finish_at"):
            self.assertNotIn(key, bad)
        private = PanelData._clean_job({**job, "privacy": "kid"})
        for key in ("work_category", "batch_id", "auto_run", "finish_at"):
            self.assertNotIn(key, private)

    def test_ui_and_only_expected_fixtures_are_served(self):
        for path, content_type in [
            ("/", "text/html"), ("/app.js", "text/javascript"),
            ("/theme.css", "text/css"), ("/fixtures/nodes.json", "application/json"),
            ("/fixtures/morning-report.json", "application/json"),
            ("/fixtures/decisions.json", "application/json"),
            ("/manifest.webmanifest", "application/manifest+json"),
            ("/icon.svg", "image/svg+xml"),
            ("/icon-192.png", "image/png"),
            ("/icon-512.png", "image/png"),
        ]:
            with self.subTest(path=path):
                with urlopen(f"http://localhost:{self.server.server_address[1]}{path}") as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.headers.get_content_type(), content_type)
                    body = response.read()
                    self.assertTrue(body)
                    self.assertEqual(response.getheader("X-Content-Type-Options"), "nosniff")
                    if path == "/manifest.webmanifest":
                        manifest = json.loads(body)
                        self.assertEqual(manifest["start_url"], "/")
                        icons = {icon["sizes"]: icon for icon in manifest["icons"]}
                        self.assertEqual(icons["192x192"]["src"], "/icon-192.png")
                        self.assertEqual(icons["512x512"]["src"], "/icon-512.png")
                        self.assertEqual(icons["any"]["src"], "/icon.svg")
                    if path == "/icon.svg":
                        self.assertIn(b"<svg", body)
                    if path in {"/icon-192.png", "/icon-512.png"}:
                        expected_size = 192 if "192" in path else 512
                        self.assertEqual(body[:8], b"\x89PNG\r\n\x1a\n")
                        self.assertEqual(int.from_bytes(body[16:20], "big"), expected_size)
                        self.assertEqual(int.from_bytes(body[20:24], "big"), expected_size)
        self.assertEqual(request(self.server, "/fixtures/../api.py")[0], 404)

    def test_morning_report_uses_controller_and_redacts_child_records(self):
        with tempfile.TemporaryDirectory() as directory:
            controller = Controller(Path(directory) / "state", lanes=[])
            self.addCleanup(controller.close)
            public = job(privacy="public")
            child = job(privacy="kid", target="laptop", payload_ref="local-reference")
            controller.submit(public)
            controller.submit(child)
            with controller.db:
                controller.db.execute("UPDATE jobs SET state='done'")
                controller.db.execute(
                    "UPDATE jobs SET state='failed' WHERE id=?", (public["id"],))
            ledger = Ledger(controller.state_dir / "routing.jsonl")
            for privacy in ("public", "kid"):
                ledger.append(event="decision", lane="private-lane" if privacy == "kid" else "sample",
                              kind="code", privacy=privacy, error=None, next_action="selected")
            data = PanelData(controller_state_dir=controller.state_dir)
            report = data.morning_report(datetime.now(timezone.utc) - timedelta(hours=1))
            self.assertEqual([item["id"] for item in report["jobs_run"]], [public["id"]])
            self.assertEqual([item["id"] for item in report["failures"]], [public["id"]])
            self.assertNotIn(child["id"], json.dumps(report))
            self.assertNotIn("private-lane", json.dumps(report))
            self.assertEqual(report["logs"][1]["event"], "redacted")
            self.assertEqual(report["pull_requests_opened"], [])
            self.assertEqual(report["scrape_results"], [])
            later = data.morning_report(datetime.now(timezone.utc) + timedelta(seconds=1))
            self.assertEqual(later["jobs_run"], [])
            self.assertEqual(later["logs"], [])

    def test_nodes_reads_verified_controller_heartbeats(self):
        with tempfile.TemporaryDirectory() as directory:
            controller = Controller(Path(directory) / "state", lanes=[],
                                    heartbeat_verifier=lambda _: True)
            self.addCleanup(controller.close)
            controller.heartbeat({
                "node_id": "phone", "model_id": "local-model", "tier": None,
                "queue_depth": 2, "current_job": None, "power": None, "disk": None,
                "ram": None, "last_error": None, "allowance_state": None,
                "sequence": 1, "progress_version": 0, "signature": "example",
                "battery": 75, "charging": True, "wifi": True,
            })
            data = PanelData(controller_state_dir=controller.state_dir)
            node = data.nodes()["nodes"][0]
            self.assertEqual(node["node_id"], "phone")
            self.assertEqual((node["battery"], node["charging"], node["wifi"]), (75, True, True))
            self.assertEqual(node["queue_depth"], 2)
            self.assertEqual(node["health"], "green")
            self.assertNotIn("signature", node)

    def test_morning_report_lists_public_prs_and_scrapes_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ledger.jsonl"
            ledger = Ledger(path)
            for event, privacy, reference in (
                ("pull_request_opened", "public", "42"),
                ("scrape_result", "public", "scrape-example"),
                ("scrape_result", "kid", "child-example"),
            ):
                ledger.append(event=event, lane="sample", kind="scrape",
                              privacy=privacy, error=None, next_action="recorded",
                              reference=reference, occurred_at=timestamp(timedelta(hours=-1)))
            report = PanelData(ledger_path=path).morning_report(
                datetime.now(timezone.utc) - timedelta(hours=2))
            self.assertEqual([item["id"] for item in report["pull_requests_opened"]], ["42"])
            self.assertEqual([item["id"] for item in report["scrape_results"]], ["scrape-example"])
            self.assertNotIn("child-example", json.dumps(report))

    def test_morning_report_includes_windowed_stall_alerts_beyond_log_tail(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ledger.jsonl"
            ledger = Ledger(path)
            now = timestamp()
            ledger.append(
                event="stall_alert", lane="factory", kind="code", privacy="public",
                error="pull_request_record_failed", next_action="reconcile",
                reference="42", occurred_at=now,
            )
            ledger.append(
                event="stall_alert", lane="factory", kind="code", privacy="kid",
                error="pull_request_record_failed", next_action="reconcile",
                reference="private-43", occurred_at=now,
            )
            ledger.append(
                event="stall_alert", lane="factory", kind="code", privacy="public",
                error="pull_request_record_failed", next_action="reconcile",
                reference="old-44", occurred_at=timestamp(timedelta(days=-2)),
            )
            ledger.append(
                event="stall_alert", lane="factory", kind="code", privacy="public",
                error="other_stall", next_action="reconcile",
                reference="other-45", occurred_at=now,
            )
            for _ in range(1001):
                ledger.append(
                    event="decision", lane="factory", kind="code", privacy="public",
                    error=None, next_action="selected", occurred_at=now,
                )

            data = PanelData(
                ledger_path=path,
                controller_state_dir=Path(directory) / "missing-controller",
            )
            report = data.morning_report(datetime.now(timezone.utc) - timedelta(hours=1))
            self.assertIsNone(report["jobs_run"])
            self.assertEqual(report["stalls"], [{
                "id": "42", "privacy": "public",
                "state": "pull_request_record_failed",
                "last_progress": now,
            }])
            self.assertNotIn("private-43", json.dumps(report))
            self.assertNotIn("old-44", json.dumps(report))

    def test_morning_report_only_includes_new_public_stalls(self):
        with tempfile.TemporaryDirectory() as directory:
            controller = Controller(Path(directory) / "state", lanes=[])
            self.addCleanup(controller.close)
            public = job(privacy="public")
            child = job(privacy="kid", target="laptop", payload_ref="local-reference")
            controller.submit(public)
            controller.submit(child)
            with controller.db:
                controller.db.execute("UPDATE jobs SET progress=?",
                                      (timestamp(timedelta(hours=-25)),))
            report = PanelData(controller_state_dir=controller.state_dir).morning_report(
                datetime.now(timezone.utc) - timedelta(hours=2))
            self.assertEqual([item["id"] for item in report["stalls"]], [public["id"]])
            self.assertNotIn(child["id"], json.dumps(report))

    def test_all_snapshot_changes_notify_subscribers(self):
        listener = self.data.subscribe()
        self.addCleanup(self.data.unsubscribe, listener)
        for update in (
            lambda: self.data.set_nodes([]),
            lambda: self.data.set_approvals([]),
            lambda: self.data.set_usage("sample", 1, 2),
            lambda: self.data.set_logs([]),
            lambda: self.data.set_lane_progress("sample", timestamp()),
        ):
            update()
            self.assertEqual(listener.get_nowait()["type"], "queue_changed")

    def test_morning_report_window_validation_and_unknown_controller(self):
        status, report = request(self.server, "/v1/morning-report")
        self.assertEqual(status, 200)
        self.assertIsNone(report["jobs_run"])
        for query in ("?since=invalid", "?since=2020-01-01", "?other=1",
                      "?since=2020-01-01T00:00:00Z&since=2020-01-01T00:00:00Z"):
            self.assertEqual(request(self.server, "/v1/morning-report" + query)[0], 400)

    def test_screen_endpoints_and_fixtures_match_openapi(self):
        try:
            import jsonschema
            import yaml
        except ImportError:
            self.skipTest("schema validation requires PyYAML and jsonschema")
        root = Path(__file__).resolve().parents[1]
        contract = yaml.safe_load((root / "api/openapi.yaml").read_text())
        resolver = jsonschema.RefResolver.from_schema(contract)
        for name in ("nodes", "queue", "approvals", "usage", "logs", "morning-report"):
            with self.subTest(name=name):
                schema = contract["paths"]["/v1/" + name]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
                validator = jsonschema.Draft202012Validator(
                    schema, resolver=resolver, format_checker=jsonschema.FormatChecker())
                status, body = request(self.server, "/v1/" + name)
                self.assertEqual(status, 200)
                validator.validate(body)
                validator.validate(json.loads((root / "api/fixtures" / (name + ".json")).read_text()))
        action = contract["paths"]["/v1/approvals"]["post"]
        for schema, fixture in (
            (action["requestBody"]["content"]["application/json"]["schema"], "action-request.json"),
            (action["responses"]["201"]["content"]["application/json"]["schema"], "action-pending.json"),
        ):
            jsonschema.Draft202012Validator(schema, resolver=resolver).validate(
                json.loads((root / "api/fixtures" / fixture).read_text()))


if __name__ == "__main__":
    unittest.main()
