import http.client
import ipaddress
import json
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from panel.api import PanelData, create_server
from panel.controller import Controller
from panel.ledger import Ledger
from panel.router import Router
from panel.tests.test_panel import job


def timestamp(delta=timedelta()):
    return (datetime.now(timezone.utc) + delta).isoformat()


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


class PanelAPITests(unittest.TestCase):
    def setUp(self):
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
            "/v1/usage": "lanes",
            "/v1/stalled": "items",
            "/v1/logs?tail=10": "logs",
        }
        for path, key in expected.items():
            with self.subTest(path=path):
                status, body = request(self.server, path)
                self.assertEqual(status, 200)
                self.assertEqual(set(body), {key})
                self.assertNotIn("must not appear", json.dumps(body))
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

    def test_action_requests_require_approval_and_record_outcomes(self):
        calls = []
        self.server.actions = lambda kind, target: calls.append((kind, target))
        lane = self.data.lanes()["lanes"][0]
        payload = {"kind": "lane_switch", "target": {"lane": lane["name"], "on": not lane["on"]}}
        self.assertEqual(request(self.server, "/v1/approvals", method="POST", body=payload)[0], 401)
        status, pending = request(self.server, "/v1/approvals", method="POST",
                                  body=payload, token="paired-example")
        self.assertEqual((status, pending["status"], calls), (201, "pending", []))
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
            self.assertEqual(json.loads(path.read_text().splitlines()[0])["reference"], "failed-example")
            payload["target"]["job_id"] = "missing"
            self.assertEqual(request(self.server, "/v1/approvals", method="POST",
                                     body=payload, token="paired-example")[0], 400)
            self.data._ledger_path = Path(directory) / "missing" / "routing.jsonl"
            payload["target"]["job_id"] = "failed-example"
            self.assertEqual(request(self.server, "/v1/approvals", method="POST",
                                     body=payload, token="paired-example")[0], 503)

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
            result = Router([lane], Ledger(path)).route(task)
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

    def test_ui_and_only_expected_fixtures_are_served(self):
        for path, content_type in [
            ("/", "text/html"), ("/app.js", "text/javascript"),
            ("/theme.css", "text/css"), ("/fixtures/nodes.json", "application/json"),
            ("/fixtures/morning-report.json", "application/json"),
        ]:
            with self.subTest(path=path):
                with urlopen(f"http://localhost:{self.server.server_address[1]}{path}") as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.headers.get_content_type(), content_type)
                    self.assertTrue(response.read())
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
