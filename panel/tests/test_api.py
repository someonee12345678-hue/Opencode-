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
from panel.ledger import Ledger
from panel.router import Router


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

    def test_server_binds_to_loopback_by_default(self):
        self.assertTrue(ipaddress.ip_address(self.server.server_address[0]).is_loopback)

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


if __name__ == "__main__":
    unittest.main()
