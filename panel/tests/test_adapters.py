import json
import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from panel.adapters.folder_drop import FolderDropAdapter
from panel.adapters.factory import FactoryAdapter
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


class FactoryClient:
    def __init__(self):
        self.submissions = {}
        self.results = {}

    def submit(self, envelope):
        idempotency_key = envelope["idempotency_key"]
        payload = envelope["payload"]
        existing = self.submissions.get(idempotency_key)
        if existing is not None and existing != payload:
            raise ValueError("idempotency conflict")
        self.submissions.setdefault(idempotency_key, payload)
        return {"id": idempotency_key, "position": len(self.submissions)}

    def depth(self):
        return sum(
            key not in self.results
            or self.results[key].get("status") in {"queued", "waiting"}
            for key in self.submissions
        )

    def result(self, idempotency_key):
        return self.results.get(idempotency_key)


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
        client.pull = {"number": 2, "created_at": "2026-01-01T00:00:00Z"}
        answer = adapter.run(task)
        self.assertEqual(answer["output"]["pull_request"], client.pull)
        self.assertEqual(len(client.issues), 1)
        self.assertEqual(self.records()[-1]["event"], "pull_request_opened")
        self.assertEqual(self.records()[-1]["reference"], "2")
        self.assertEqual(self.records()[-1]["time"], "2026-01-01T00:00:00+00:00")
        self.assertEqual(adapter.run(job(privacy="micah", payload=task["payload"]))["status"], "failed")
        self.assertEqual(len(client.issues), 1)

    def test_issue_pull_request_ledger_retry_and_stall_alert(self):
        client = IssueClient()
        client.pull = {"number": 2, "created_at": "2026-01-01T00:00:00Z"}
        adapter = GitHubIssueAdapter("issue", self.ledger, client=client)
        task = job(payload={"title": "Task", "body": "Please make a change."})
        append = self.ledger.append
        with patch.object(self.ledger, "append", side_effect=[OSError(), None]) as mock:
            answer = adapter.run(task)
        self.assertEqual(answer["status"], "done")
        self.assertEqual(mock.call_count, 2)
        self.assertTrue(all(call.kwargs["event"] == "pull_request_opened"
                            for call in mock.call_args_list))

        def fail_pr_record(**record):
            if record["event"] == "pull_request_opened":
                raise OSError()
            return append(**record)

        with patch.object(self.ledger, "append", side_effect=fail_pr_record) as mock:
            answer = adapter.run(task)
        self.assertEqual(answer["status"], "done")
        self.assertEqual(answer["output"]["pull_request"], client.pull)
        self.assertEqual([call.kwargs["event"] for call in mock.call_args_list],
                         ["pull_request_opened", "pull_request_opened", "stall_alert"])
        self.assertEqual(self.records()[-1]["error"], "pull_request_record_failed")
        self.assertEqual(self.records()[-1]["reference"], "2")
        self.assertEqual(self.records()[-1]["next"], "reconcile")

    def test_issue_invalid_pull_request_timestamp_records_stall(self):
        client = IssueClient()
        client.pull = {"number": 2, "created_at": "invalid"}
        adapter = GitHubIssueAdapter("issue", self.ledger, client=client)
        task = job(payload={"title": "Task", "body": "Please make a change."})
        answer = adapter.run(task)
        self.assertEqual(answer["status"], "done")
        self.assertEqual(self.records()[-1]["event"], "stall_alert")
        self.assertEqual(self.records()[-1]["reference"], "2")

    def test_issue_pull_request_stall_alert_failure_is_not_silenced(self):
        client = IssueClient()
        client.pull = {"number": 2, "created_at": "2026-01-01T00:00:00Z"}
        adapter = GitHubIssueAdapter("issue", self.ledger, client=client)
        task = job(payload={"title": "Task", "body": "Please make a change."})
        with patch.object(self.ledger, "append", side_effect=OSError()):
            with self.assertRaises(OSError):
                adapter.run(task)

    def test_factory_queue_replay_result_and_public_only(self):
        client = FactoryClient()
        adapter = FactoryAdapter("factory", self.ledger, client=client)
        task = job(payload={"request": "Build the public change."})

        queued = adapter.run(task)
        self.assertEqual(queued["status"], "queued")
        self.assertEqual(queued["output"]["depth"], 1)
        self.assertEqual(list(client.submissions), [task["idempotency_key"]])
        replay = adapter.run(task)
        self.assertEqual(replay["status"], "queued")
        self.assertEqual(len(client.submissions), 1)

        client.results[task["idempotency_key"]] = {
            "status": "waiting",
            "phase": "handoff",
            "pull_request": None,
        }
        waiting = adapter.run(task)
        self.assertEqual(waiting["status"], "queued")
        self.assertEqual(waiting["output"]["depth"], 1)
        self.assertEqual(waiting["output"]["result"]["status"], "waiting")
        self.assertEqual(waiting["output"]["result"]["phase"], "handoff")
        self.assertNotIn("error", waiting["output"]["result"])

        client.results[task["idempotency_key"]] = {"status": "done", "pull_request": 42}
        done = adapter.run(task)
        self.assertEqual(done["status"], "done")
        self.assertEqual(done["output"]["result"]["pull_request"], 42)

        self.assertEqual(adapter.run(job(privacy="micah", payload={"request": "private"}))["status"], "failed")
        self.assertEqual(adapter.run(job(payload_ref="reference"))["status"], "failed")

    def test_factory_conflict_and_failed_result_are_not_replayed(self):
        client = FactoryClient()
        adapter = FactoryAdapter("factory", self.ledger, client=client)
        task = job(payload={"request": "one"})
        self.assertEqual(adapter.run(task)["status"], "queued")
        changed = dict(task, payload={"request": "two"})
        self.assertEqual(adapter.run(changed)["status"], "failed")

        client.results[task["idempotency_key"]] = {"status": "failed", "detail": "private"}
        self.assertEqual(adapter.run(task)["status"], "failed")

    def test_factory_routes_through_one_queue_and_reconciles_backup(self):
        client = FactoryClient()
        adapter = FactoryAdapter("factory", self.ledger, client=client)
        lanes = [
            lane("factory", backup="backup"),
            lane("backup"),
        ]
        task = job(payload={"request": "Use the existing factory queue."})
        router = Router(lanes, self.ledger)

        answer = router.route(
            task,
            allowance=available,
            execute=lambda item, value: adapter.run(value)
            if item["name"] == "factory" else {"status": "done"},
        )
        self.assertEqual(answer["status"], "queued")
        self.assertEqual(answer["lane"], "factory")
        self.assertEqual(answer["result"]["status"], "queued")
        self.assertEqual(client.depth(), 1)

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

    def test_folder_crlf_replay_compares_exact_utf8_bytes(self):
        adapter = FolderDropAdapter("folder", self.ledger, folder=self.path, character_limit=40)
        task = job(payload={"request": "Please\r\nchange café.\r\n"})
        answer = adapter.run(task)
        path = Path(answer["output"]["file"])
        self.assertEqual(path.read_bytes(), task["payload"]["request"].encode("utf-8"))
        self.assertEqual(adapter.run(task)["status"], "queued")
        changed = dict(task, payload={"request": "Please\nchange café.\n"})
        self.assertEqual(adapter.run(changed)["status"], "failed")
        self.assertEqual(path.read_bytes(), task["payload"]["request"].encode("utf-8"))

    def test_folder_concurrent_publication_is_complete_and_idempotent(self):
        adapter = FolderDropAdapter("folder", self.ledger, folder=self.path, character_limit=100)
        task = job(payload={"request": "Please make a change."})
        destination = self.path / (task["idempotency_key"] + ".txt")
        barrier = threading.Barrier(2)
        from panel.adapters import folder_drop
        publish = folder_drop._publish

        def simultaneous_link(source, target, content):
            self.assertEqual(Path(source).read_bytes(), task["payload"]["request"].encode("utf-8"))
            self.assertEqual(Path(source).stat().st_mode & 0o777, 0o600)
            self.assertFalse(destination.exists())
            barrier.wait(timeout=5)
            publish(source, target, content)

        with patch("panel.adapters.folder_drop._publish", side_effect=simultaneous_link):
            with ThreadPoolExecutor(max_workers=2) as pool:
                answers = list(pool.map(adapter.run, [task, task]))
        self.assertEqual([answer["status"] for answer in answers], ["queued", "queued"])
        self.assertEqual(destination.read_bytes(), task["payload"]["request"].encode("utf-8"))
        self.assertEqual(list(self.path.glob(".handoff-*")), [])

    def test_folder_failed_write_never_publishes_partial_handoff(self):
        adapter = FolderDropAdapter("folder", self.ledger, folder=self.path, character_limit=100)
        task = job(payload={"request": "Please make a change."})
        fdopen = os.fdopen

        class InterruptedWrite:
            def __init__(self, fd, mode):
                self.file = fdopen(fd, mode)

            def __enter__(self):
                return self

            def write(self, content):
                self.file.write(content[:3])
                raise OSError("interrupted write")

            def __exit__(self, *args):
                self.file.close()

        with patch("panel.adapters.folder_drop.os.fdopen", side_effect=InterruptedWrite):
            self.assertEqual(adapter.run(task)["status"], "failed")
        self.assertFalse((self.path / (task["idempotency_key"] + ".txt")).exists())
        self.assertEqual(list(self.path.glob(".handoff-*")), [])
        self.assertEqual(adapter.run(task)["status"], "queued")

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
