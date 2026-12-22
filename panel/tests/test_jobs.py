import json
import os
import threading
import unittest
from pathlib import Path
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "factory" / "core"))

from factory.queue import JobQueue
from factory.server import FactoryApp
from panel.api import PanelData, create_server
from panel.controller import Controller
from panel.jobs import CanonicalQueueView, JobStore, write_workspace_context
from panel.tests.test_panel import job


def call(server, path, body, token="write-example"):
    request = Request(
        f"http://localhost:{server.server_address[1]}{path}",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-Panel-Token": token},
        method="POST",
    )
    try:
        with urlopen(request, timeout=3) as response:
            return response.status, json.loads(response.read())
    except HTTPError as response:
        return response.code, json.loads(response.read())


class SharedJobTests(unittest.TestCase):
    def setUp(self):
        import tempfile

        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_controller_and_factory_write_the_same_canonical_records(self):
        from unittest.mock import patch

        shared = self.root / "shared.sqlite3"
        with patch.dict(os.environ, {"OPENCODE_JOBS_DB": str(shared)}):
            controller = Controller(
                self.root / "controller-shared", status_path=self.root / "status.md",
                lanes=[],
            )
            envelope = job()
            controller.submit(envelope)
            records = JobStore(shared)
            self.addCleanup(records.close)
            self.assertIsNotNone(records.get(envelope["id"]))
            factory_queue = CanonicalQueueView(JobQueue(), records)
            factory_job = {"id": "factory-job", "text": "public example",
                           "target": "generic"}
            factory_queue.enqueue(factory_job)
            claim = factory_queue.claim()
            self.assertEqual(claim["job"]["id"], "factory-job")
            self.assertEqual(records.get("factory-job")["status"], "running")
            self.assertTrue(factory_queue.complete(
                "factory-job", claim["lease_token"], {"status": "done"},
            ))
            self.assertTrue(factory_queue.complete(
                "factory-job", claim["lease_token"], {"status": "done"},
            ))
            self.assertEqual(factory_queue.get("factory-job")["state"], "completed")
            self.assertEqual(records.get(envelope["id"])["job"]["id"], envelope["id"])
            controller.close()

    def test_factory_imports_legacy_queue_then_uses_canonical_queue(self):
        from unittest.mock import patch

        shared = self.root / "shared.sqlite3"
        queue_path = self.root / "legacy-queue.json"
        legacy = JobQueue(path=queue_path, backend="file")
        legacy.enqueue({"id": "migrated-job", "text": "public example",
                        "target": "generic", "privacy": "public"})
        config = {
            "chatbot": {"adapter": "mock"},
            "storage": {
                "ledger": str(self.root / "ledger.jsonl"),
                "fingerprints": str(self.root / "fingerprints.json"),
                "queue": str(queue_path), "factory_cache": str(self.root / "cache"),
            },
            "publish": {"artifacts": str(self.root / "artifacts")},
        }
        with patch.dict(os.environ, {"OPENCODE_JOBS_DB": str(shared)}):
            app = FactoryApp(config)
        claim = app.queue.claim()
        self.assertEqual(claim["job"]["id"], "migrated-job")
        self.assertEqual(app.job_store.get("migrated-job")["status"], "running")
        self.assertTrue(app.queue.complete(
            "migrated-job", claim["lease_token"], {"status": "done"},
        ))
        self.assertEqual(app.queue.get("migrated-job")["state"], "completed")
        self.assertEqual(app.job_store.depth(), 0)
        app.job_store.close()

    def test_checkpoint_swap_keeps_completed_steps_and_context(self):
        store = JobStore(self.root / "jobs.sqlite3")
        self.addCleanup(store.close)
        store.create({
            "id": "swap-job", "text": "public example", "privacy": "public",
            "steps": [
                {"name": "plan", "lane": "codex"},
                {"name": "code", "lane": "codex"},
            ],
        })
        plan = store.claim("codex")
        self.assertEqual(plan["step"], "plan")
        self.assertTrue(store.result("swap-job", plan["lease_token"], {"status": "done"}))
        code = store.claim("codex")
        self.assertEqual(code["step_index"], 1)
        context = {
            "brief": "public example", "decisions": ["plan complete"],
            "files_touched": ["panel/jobs.py"], "last_test_result": True,
            "next_step": "code",
        }
        self.assertTrue(store.checkpoint(
            "swap-job", code["lease_token"], context, release=True, next_lane="factory",
            saved_tokens=120, saved_requests=1,
        ))
        resumed = store.claim("factory")
        self.assertEqual(resumed["step_index"], 1)
        self.assertEqual(resumed["context"], context)
        record = store.get("swap-job")
        self.assertEqual(len(record["results"]), 1)
        self.assertEqual(record["results"][0]["step"], 0)
        self.assertEqual(record["step_lanes"]["0"], "codex")
        self.assertEqual(record["step_lanes"]["1"], "factory")
        self.assertEqual(record["cost"], {"tokens_saved": 120, "requests_saved": 1})

    def test_step_issue_syntax_and_deepseek_legal_refusal(self):
        from unittest.mock import patch

        store = JobStore(self.root / "jobs.sqlite3")
        self.addCleanup(store.close)
        store.create({
            "id": "step-issue", "text": "Build it\nSTEP code: copilot",
            "privacy": "public",
        })
        record = store.get("step-issue")
        self.assertEqual(record["step_lanes"]["1"], "copilot")
        from panel.jobs import load_register

        lanes = load_register()
        deepseek = next(item for item in lanes if item["name"] == "deepseek-web")
        deepseek["on"] = True
        deepseek["capabilities"]["code"] = "strong"
        with patch("panel.jobs.load_register", return_value=lanes):
            with self.assertRaises(PermissionError):
                store._lane(record["job"], "code", "deepseek-web", True)
            self.assertEqual(
                store._lane(record["job"], "code", "deepseek-web", False),
                "deepseek-web",
            )

    def test_workspace_context_is_public_and_compact(self):
        tree = self.root / "worktree"
        tree.mkdir()
        context = {"brief": "public build", "decisions": ["approved"],
                   "files_touched": [], "last_test_result": True,
                   "next_step": "review"}
        path = write_workspace_context(
            tree, {"id": "safe-job", "privacy": "public"}, context,
        )
        self.assertEqual(json.loads(path.read_text()), {"id": "safe-job", **context})
        with self.assertRaises(PermissionError):
            write_workspace_context(
                tree, {"id": "private-job", "privacy": "kid"}, context,
            )

    def test_panel_lane_list_includes_factory_live_registry(self):
        from unittest.mock import patch

        shared = self.root / "jobs.sqlite3"
        store = JobStore(shared)
        store.record_live_lanes({
            "version": 1,
            "lanes": {"browser-worker": {
                "resources": ["browser"], "timeout": 60, "heartbeat": 100,
                "dead": False, "queue_lanes": ["local"],
            }},
        })
        store.close()
        with patch.dict(os.environ, {"OPENCODE_JOBS_DB": str(shared)}):
            data = PanelData()
        lanes = data.lanes()["lanes"]
        lane = next(item for item in lanes if item["name"] == "browser-worker")
        self.assertTrue(lane["on"])
        self.assertEqual(lane["resources"], ["browser"])

    def test_http_and_mcp_share_claim_checkpoint_result_protocol(self):
        from unittest.mock import patch

        shared = self.root / "jobs.sqlite3"
        store = JobStore(shared)
        store.create({
            "id": "http-job", "text": "public example", "privacy": "public",
            "steps": [{"name": "code", "lane": "codex"}],
        })
        store.create({
            "id": "mcp-job", "text": "public MCP example", "privacy": "public",
            "steps": [{"name": "code", "lane": "codex"}],
        })
        store.close()
        with patch.dict(os.environ, {"OPENCODE_JOBS_DB": str(shared)}):
            data = PanelData()
        server = create_server(port=0, data=data, write_token="write-example")
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def close_server():
            server.shutdown()
            thread.join(timeout=3)
            server.server_close()

        self.addCleanup(close_server)

        status, response = call(server, "/v1/jobs/claim", {"lane": "codex"})
        self.assertEqual(status, 200)
        claim = response["claim"]
        self.assertEqual(claim["job"]["id"], "http-job")
        status, response = call(server, "/v1/jobs/checkpoint", {
            "job_id": "http-job", "lease_token": claim["lease_token"],
            "context": {"brief": "public example", "next_step": "code"},
        })
        self.assertEqual((status, response["accepted"]), (200, True))
        status, response = call(server, "/v1/jobs/result", {
            "job_id": "http-job", "lease_token": claim["lease_token"],
            "result": {"status": "done"}, "test_result": True,
        })
        self.assertEqual((status, response["accepted"]), (200, True))
        status, response = call(server, "/mcp", {
            "jsonrpc": "2.0", "id": 0, "method": "initialize",
            "params": {"protocolVersion": "2024-11-05"},
        })
        self.assertEqual(response["result"]["serverInfo"]["name"], "opencode-jobs")
        status, response = call(server, "/mcp", {
            "jsonrpc": "2.0", "id": 1, "method": "tools/list",
        })
        self.assertEqual(
            {tool["name"] for tool in response["result"]["tools"]},
            {"jobs.claim", "jobs.checkpoint", "jobs.result"},
        )
        status, response = call(server, "/mcp", {
            "jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": "jobs.claim", "arguments": {"lane": "codex"}},
        })
        mcp_claim = response["result"]["structuredContent"]
        self.assertEqual(mcp_claim["job"]["id"], "mcp-job")
        status, response = call(server, "/mcp", {
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {"name": "jobs.checkpoint", "arguments": {
                "job_id": "mcp-job", "lease_token": mcp_claim["lease_token"],
                "context": {"brief": "public MCP example", "next_step": "code"},
            }},
        })
        self.assertFalse(response.get("error"))
        status, response = call(server, "/mcp", {
            "jsonrpc": "2.0", "id": 4, "method": "tools/call",
            "params": {"name": "jobs.result", "arguments": {
                "job_id": "mcp-job", "lease_token": mcp_claim["lease_token"],
                "result": {"status": "done"}, "test_result": True,
            }},
        })
        self.assertEqual(status, 200)
        self.assertFalse(response.get("error"))
        self.assertTrue(response["result"]["structuredContent"])
        self.assertEqual(data._job_store.get("http-job")["status"], "done")
        self.assertEqual(data._job_store.get("mcp-job")["status"], "done")


if __name__ == "__main__":
    unittest.main()
