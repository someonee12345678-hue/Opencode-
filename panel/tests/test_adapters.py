import json
import tempfile
import unittest
from pathlib import Path

from panel.adapters.folder_drop import FolderDropAdapter
from panel.adapters.github_issue import GitHubIssueAdapter
from panel.adapters.mcp_client import MCPClientAdapter
from panel.adapters.openai_http import OpenAIHTTPAdapter
from panel.ledger import Ledger
from panel.router import Router
from panel.tests.test_panel import available, job, lane


class IssueClient:
    def __init__(self):
        self.issues = {}
        self.pull = None

    def get_or_create_issue(self, key, title, body):
        self.issues.setdefault(key, {"number": 1, "title": title, "body": body})
        return self.issues[key]

    def find_pull_request(self, issue):
        return self.pull


class MCPClient:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        return self.response


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.ledger = Ledger(self.path / "ledger")

    def records(self):
        return [json.loads(line) for line in (self.path / "ledger").read_text().splitlines()]

    def test_openai_request_and_truthful_result(self):
        calls = []

        def post(*args):
            calls.append(args)
            return {"model": "actual-model", "choices": [{"message": {"content": "answer"}}],
                    "usage": {"total_tokens": 3}}

        adapter = OpenAIHTTPAdapter("brain", self.ledger, base_url="https://example.invalid/v1",
                                    model="requested-model", post=post)
        task = job(payload={"messages": [{"role": "user", "content": "hello"}]})
        answer = adapter.run(task)
        self.assertEqual(answer["model"], "actual-model")
        self.assertEqual(answer["output"], {"content": "answer"})
        self.assertEqual(answer["not_checked"], ["output_quality"])
        self.assertEqual(calls[0][0], "https://example.invalid/v1/chat/completions")
        self.assertEqual(calls[0][2]["Idempotency-Key"], task["idempotency_key"])
        self.assertEqual(answer["usage"], {"total_tokens": 3})

    def test_failure_logs_no_exception_or_payload_and_router_uses_backup(self):
        def fail(*_):
            raise RuntimeError("private content")

        bad = OpenAIHTTPAdapter("first", self.ledger, base_url="https://example.invalid/v1",
                                model="model", post=fail)
        router = Router([lane("first", backup="second"), lane("second")], self.ledger)
        task = job(payload={"messages": [{"role": "user", "content": "private content"}]})
        answer = router.route(task, allowance=available,
                              execute=lambda item, value: bad.run(value) if item["name"] == "first"
                              else {"status": "done"})
        self.assertEqual(answer["lane"], "second")
        self.assertTrue(any(r["event"] == "adapter_failed" for r in self.records()))
        self.assertNotIn("private content", (self.path / "ledger").read_text())

    def test_openai_rejects_bad_response_and_reference(self):
        adapter = OpenAIHTTPAdapter("brain", self.ledger, base_url="https://example.invalid/v1",
                                    model="model", post=lambda *_: {})
        self.assertEqual(adapter.run(job(payload={"messages": [{}]}))["status"], "failed")
        self.assertEqual(adapter.run(job(payload_ref="reference"))["status"], "failed")

    def test_openai_rejects_insecure_remote_or_embedded_credentials(self):
        for url in ("http://example.invalid/v1", "https://user@example.invalid/v1",
                    "https://example.invalid/v1?query=value"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                OpenAIHTTPAdapter("brain", self.ledger, base_url=url, model="model")
        OpenAIHTTPAdapter("brain", self.ledger, base_url="http://localhost:8000/v1", model="model")

    def test_issue_queue_replay_and_pull_request(self):
        client = IssueClient()
        adapter = GitHubIssueAdapter("issue", self.ledger, client=client)
        task = job(payload={"title": "Task", "body": "Please make a change."})
        self.assertEqual(adapter.run(task)["status"], "queued")
        client.pull = {"number": 2}
        answer = adapter.run(task)
        self.assertEqual(answer["output"]["pull_request"], {"number": 2})
        self.assertEqual(len(client.issues), 1)
        self.assertEqual(adapter.run(job(privacy="micah", payload=task["payload"]))["status"], "failed")
        self.assertEqual(len(client.issues), 1)

    def test_folder_limit_replay_and_conflict(self):
        adapter = FolderDropAdapter("folder", self.ledger, folder=self.path, character_limit=8)
        task = job(payload={"request": "Please!"})
        answer = adapter.run(task)
        path = Path(answer["output"]["file"])
        self.assertEqual(path.read_text(), "Please!")
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(adapter.run(task)["status"], "queued")
        changed = dict(task, payload={"request": "Another"})
        self.assertEqual(adapter.run(changed)["status"], "failed")
        self.assertEqual(path.read_text(), "Please!")
        self.assertEqual(adapter.run(job(payload={"request": "x" * 9}))["status"], "failed")

    def test_mcp_mapping_and_failure(self):
        client = MCPClient({"content": [{"type": "text", "text": "done"}]})
        adapter = MCPClientAdapter("mcp", self.ledger, client=client, tools={"code": "build"})
        task = job()
        self.assertEqual(adapter.run(task)["status"], "done")
        self.assertEqual(client.calls, [("build", {"envelope": task})])
        client.response = {"isError": True, "content": [{"text": "private content"}]}
        self.assertEqual(adapter.run(task)["status"], "failed")
        self.assertNotIn("private content", (self.path / "ledger").read_text())
        self.assertEqual(adapter.run(job(kind="chat"))["status"], "failed")

    def test_invalid_envelope_is_reported_without_untrusted_kind(self):
        adapter = MCPClientAdapter("mcp", self.ledger, client=MCPClient({}), tools={})
        self.assertEqual(adapter.run(job(kind="private content"))["status"], "failed")
        self.assertIsNone(self.records()[0]["kind"])


if __name__ == "__main__":
    unittest.main()
