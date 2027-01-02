import json
import os
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from panel.api import PanelData, create_server
from panel.controller import Controller
from panel.jobs import JobStore, write_workspace_context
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
        from unittest.mock import patch
        from panel.tests.test_panel import fixture_register
        guard = patch("panel.jobs.load_register", side_effect=fixture_register)
        guard.start()
        self.addCleanup(guard.stop)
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
            factory_job = {"id": "factory-job", "text": "public example",
                           "target": "generic", "privacy": "public"}
            records.enqueue(factory_job)
            claim = records.factory_claim()
            self.assertEqual(claim["job"]["id"], "factory-job")
            self.assertEqual(records.get("factory-job")["status"], "running")
            proof_result = {
                "status": "done",
                "proof": {"ok": True, "steps": [{"step": 1, "checks": {"ok": True}}]},
            }
            self.assertTrue(records.factory_complete(
                "factory-job", claim["lease_token"], proof_result,
            ))
            self.assertTrue(records.factory_complete(
                "factory-job", claim["lease_token"], proof_result,
            ))
            self.assertEqual(records.get("factory-job")["status"], "done")
            self.assertEqual(records.get(envelope["id"])["job"]["id"], envelope["id"])
            controller.shared_job_store.update(envelope["id"], status="done")
            state_dir = self.root / "controller-shared"
            controller.close()
            controller = Controller(
                state_dir, status_path=self.root / "status.md", lanes=[],
            )
            self.assertEqual(controller.jobs()[0]["state"], "done")
            controller.close()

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
        self.assertEqual(record["decisions"], ["plan complete"])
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

    def test_folder_agent_handoff_cannot_be_reassigned_to_muse(self):
        from unittest.mock import patch
        from panel.jobs import load_register

        store = JobStore(self.root / "folder-agent-jobs.sqlite3")
        self.addCleanup(store.close)
        lanes = load_register()
        muse = next(item for item in lanes if item["name"] == "muse")
        muse["capabilities"]["code"] = "ok"
        with patch("panel.jobs.load_register", return_value=lanes):
            with self.assertRaises(PermissionError):
                store._lane(
                    {"id": "folder-agent-job", "kind": "code", "target": "any",
                     "privacy": "public"},
                    "code", "muse", True, source_lane="folder-agent",
                )
        store.create({
            "id": "folder-agent-job", "text": "public example", "privacy": "public",
            "steps": [
                {"name": "code", "lane": "codex"},
                {"name": "handoff", "lane": "folder-agent"},
            ],
        })
        claim = store.claim("codex")
        self.assertIsNotNone(claim)
        with self.assertRaises(PermissionError):
            store.checkpoint(
                "folder-agent-job", claim["lease_token"],
                {"brief": "public example", "next_step": "code"},
                release=True, next_lane="muse",
            )
        self.assertEqual(store.get("folder-agent-job")["checkpoints"], [])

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
            {"jobs.claim", "jobs.checkpoint", "jobs.result", "jobs.help"},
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

    def test_help_request_assigns_helper_and_answer_attaches(self):
        store = JobStore(self.root / "jobs.sqlite3")
        self.addCleanup(store.close)
        store.create({
            "id": "help-job", "text": "public example", "privacy": "public",
            "steps": [{"name": "code", "lane": "codex"}],
        })
        claim = store.claim("codex")
        self.assertFalse(store.request_help(
            "help-job", "wrong-token", stuck_on="stuck", kind="review",
        ))
        with self.assertRaises(ValueError):
            store.request_help(
                "help-job", claim["lease_token"], stuck_on="stuck", kind="other",
            )
        event = store.request_help(
            "help-job", claim["lease_token"],
            stuck_on="the new tests disagree with the plan", kind="review",
        )
        self.assertEqual(event["status"], "open")
        self.assertEqual(event["step_name"], "code")
        self.assertEqual(event["lane"], "codex")
        self.assertIn(event["helper"],
                      {"copilot-agent", "factory", "phone", "chatgpt"})
        record = store.get("help-job")
        self.assertEqual(record["lane"], "codex")
        self.assertEqual(record["lease_lane"], "codex")
        self.assertEqual(record["step_lanes"], {"0": "codex"})
        self.assertEqual(record["active_step"], 0)
        self.assertEqual([item["job_id"] for item in store.help_requests()],
                         ["help-job"])
        self.assertFalse(store.answer_help(
            "help-job", event["id"], "codex", {"status": "done"},
        ))
        self.assertTrue(store.answer_help(
            "help-job", event["id"], event["helper"],
            {"status": "done", "reason": "use the plan order"},
        ))
        self.assertEqual(store.help_requests(), [])
        answered = store.help_requests(open_only=False)
        self.assertEqual(len(answered), 1)
        self.assertEqual(answered[0]["status"], "answered")
        self.assertEqual(answered[0]["answer"]["reason"], "use the plan order")
        self.assertTrue(store.result(
            "help-job", claim["lease_token"], {"status": "done"},
        ))

    def test_help_cap_and_no_deepseek_helper_for_legal(self):
        store = JobStore(self.root / "jobs.sqlite3")
        self.addCleanup(store.close)
        store.create({
            "id": "cap-job", "text": "public example", "privacy": "public",
            "steps": [{"name": "code", "lane": "codex"}],
        })
        claim = store.claim("codex")
        events = [
            store.request_help(
                "cap-job", claim["lease_token"], stuck_on=f"stuck {index}",
                kind="second_attempt",
            )
            for index in range(3)
        ]
        self.assertEqual([event["status"] for event in events],
                         ["open", "open", "fallback"])
        self.assertIsNone(events[2]["helper"])
        for event in events[:2]:
            self.assertNotEqual(event["helper"], "codex")
            self.assertNotIn(event["helper"], {"zen-deepseek", "deepseek-web"})

    def test_http_and_mcp_help_calls(self):
        from unittest.mock import patch

        shared = self.root / "jobs.sqlite3"
        store = JobStore(shared)
        store.create({
            "id": "help-http-job", "text": "public example", "privacy": "public",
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
        status, response = call(server, "/v1/jobs/help", {
            "job_id": "help-http-job", "lease_token": claim["lease_token"],
            "stuck_on": "need a second pair of eyes", "kind": "review",
        })
        self.assertEqual(status, 200)
        event = response["help"]
        self.assertEqual(event["status"], "open")
        self.assertTrue(event["helper"])
        queue = data.queue()
        self.assertEqual(
            [(item["job_id"], item["helper"]) for item in queue["help_requests"]],
            [("help-http-job", event["helper"])],
        )
        status, response = call(server, "/mcp", {
            "jsonrpc": "2.0", "id": 1, "method": "tools/list",
        })
        self.assertIn("jobs.help",
                      {tool["name"] for tool in response["result"]["tools"]})
        status, response = call(server, "/v1/jobs/help", {
            "job_id": "help-http-job", "help_id": event["id"],
            "lane": event["helper"], "answer": {"status": "done"},
        })
        self.assertEqual((status, response["help"]), (200, True))
        self.assertEqual(data.queue()["help_requests"], [])
        self.assertEqual(
            data._job_store.help_requests(open_only=False)[0]["status"], "answered",
        )


if __name__ == "__main__":
    unittest.main()
