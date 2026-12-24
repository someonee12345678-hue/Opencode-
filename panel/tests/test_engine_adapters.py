import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from panel.adapters.agent_framework import AgentFrameworkAdapter, CLIDriver, HTTPDriver
from panel.adapters.webhook import WebhookAdapter, _signature
from panel.api import PanelData, create_server
from panel.ledger import Ledger
from panel.register import load_register
from panel.router import Router
from panel.tests.test_panel import available, job, lane


class EngineAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "ledger"
        self.ledger = Ledger(self.path)
        env = patch.dict(os.environ, {
            "PANEL_TEST_WEBHOOK_KEY": "example-value",
            "PANEL_LANE_SCORE_PATH": str(self.path.parent / "lane-scores.sqlite"),
        })
        env.start()
        self.addCleanup(env.stop)

    def webhook(self, **kwargs):
        return WebhookAdapter("engine", self.ledger, url="https://engine.example.invalid/hook",
                              secret_env="PANEL_TEST_WEBHOOK_KEY", **kwargs)

    def test_webhook_retry_and_callback_endpoint(self):
        calls, delays = [], []

        def send(*args):
            calls.append(args)
            if len(calls) < 3:
                raise URLError("temporary")

        adapter = self.webhook(send=send, sleep=delays.append)
        task = job()
        self.assertEqual(adapter.run(task)["status"], "queued")
        self.assertEqual(delays, [0.5, 1.0])
        self.assertEqual(len({call[1] for call in calls}), 1)
        self.assertEqual(calls[0][2]["Idempotency-Key"], task["idempotency_key"])
        self.assertEqual(calls[0][2]["X-Adapter-Signature"], _signature(adapter.secret, calls[0][1]))
        self.assertEqual(adapter.run(task)["status"], "queued")
        self.assertEqual(adapter.run(dict(task, payload={"changed": True}))["status"], "failed")
        self.assertEqual(len(calls), 3)

        server = create_server(port=0, data=PanelData(), webhook_adapter=adapter)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 3)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        body = json.dumps({"id": task["id"], "idempotency_key": task["idempotency_key"],
                           "status": "done", "output": {"answer": "ok" * 1500}}).encode()

        def callback(signature, content=body):
            req = Request(f"http://localhost:{server.server_address[1]}/v1/adapters/webhook/callback",
                          data=content, headers={"X-Adapter-Signature": signature}, method="POST")
            try:
                with urlopen(req, timeout=3) as response:
                    return response.status
            except HTTPError as response:
                return response.code

        self.assertEqual(callback("invalid"), 401)
        signature = _signature(adapter.secret, body)
        self.assertEqual(callback(signature), 200)
        self.assertEqual(callback(signature), 200)
        changed = body.replace(b"ok", b"no")
        self.assertEqual(callback(_signature(adapter.secret, changed), changed), 400)
        self.assertEqual(adapter.run(task)["output"], {"answer": "ok" * 1500})

    def test_webhook_failure_callback_and_router_backup(self):
        adapter = self.webhook(send=lambda *_: None)
        task = job()
        self.assertEqual(adapter.run(task)["status"], "queued")
        body = json.dumps({"id": task["id"], "idempotency_key": task["idempotency_key"],
                           "status": "failed", "output": {"private": "do not log"}}).encode()
        adapter.callback(body, _signature(adapter.secret, body))
        router = Router([lane("engine", backup="backup"), lane("backup")], self.ledger)
        answer = router.route(task, allowance=available,
                              execute=lambda item, value: adapter.run(value)
                              if item["name"] == "engine" else {"status": "done"})
        self.assertEqual(answer["lane"], "backup")
        self.assertNotIn("do not log", self.path.read_text())

    def test_webhook_exhaustion_does_not_resend_on_replay(self):
        calls = []

        def send(*args):
            calls.append(args)
            raise URLError("uncertain")

        adapter = self.webhook(send=send, attempts=2, sleep=lambda _: None)
        task = job()
        self.assertEqual(adapter.run(task)["status"], "uncertain")
        self.assertEqual(adapter.run(task)["status"], "uncertain")
        self.assertEqual(len(calls), 2)
        router = Router([lane("engine", backup="backup"), lane("backup")], self.ledger)
        answer = router.route(task, allowance=available,
                              execute=lambda item, value: adapter.run(value)
                              if item["name"] == "engine" else self.fail("unsafe backup"))
        self.assertEqual(answer, {"status": "uncertain", "lane": "engine"})

    def test_http_driver_lifecycle_and_idempotency(self):
        calls = []
        status = {"value": "running"}

        def post(url, body, headers, timeout):
            operation = url.rsplit("/", 1)[-1]
            calls.append((operation, body, headers))
            return {"start": {"task_id": "job-1"}, "status": {"status": status["value"]},
                    "result": {"output": {"answer": "ok"}}, "stop": {}}[operation]

        driver = HTTPDriver("https://agent.example.invalid/api", post=post)
        adapter = AgentFrameworkAdapter("agent", self.ledger, driver=driver)
        task = job()
        self.assertEqual(adapter.run(task)["status"], "queued")
        self.assertEqual(next(adapter.stream_status(task["idempotency_key"]))["status"], "running")
        status["value"] = "done"
        self.assertEqual(adapter.run(task)["output"], {"answer": "ok"})
        self.assertEqual(adapter.run(dict(task, payload={"changed": 1}))["status"], "failed")
        adapter.stop(task["idempotency_key"])
        self.assertEqual([x[0] for x in calls].count("start"), 1)
        self.assertEqual(calls[0][2]["Idempotency-Key"], task["idempotency_key"])

    def test_cli_driver_streams_result_and_stop(self):
        command = [sys.executable, "-c",
                   "import sys,json; json.loads(sys.stdin.readline()); "
                   "print(json.dumps({'status':'done','output':{'answer':'ok'}}),flush=True)"]
        driver = CLIDriver(command)
        handle = driver.start(job())
        events = list(driver.stream_status(handle, interval=0.01))
        self.assertEqual(events[-1]["status"], "done")
        self.assertEqual(driver.collect(handle), {"answer": "ok"})
        driver.stop(handle)
        self.assertEqual(driver.status(handle)["status"], "failed")

    def test_cli_failure_after_done_and_running_stop(self):
        driver = CLIDriver([sys.executable, "-c",
                            "import sys; sys.stdin.readline(); "
                            "print('{\"status\":\"done\",\"output\":{}}',flush=True); sys.exit(1)"])
        handle = driver.start(job())
        self.assertEqual(list(driver.stream_status(handle, interval=0.01))[-1]["status"], "failed")
        driver = CLIDriver([sys.executable, "-c", "import sys,time; sys.stdin.readline(); time.sleep(30)"])
        handle = driver.start(job())
        driver.stop(handle)
        self.assertEqual(driver.status(handle)["status"], "failed")

    def test_agent_failure_logs_and_routes_to_backup(self):
        def post(url, *_):
            if url.endswith("/start"):
                return {"task_id": "job-1"}
            return {"status": "failed", "details": "private content"}

        adapter = AgentFrameworkAdapter("agent", self.ledger,
                                        driver=HTTPDriver("https://agent.example.invalid", post=post))
        router = Router([lane("agent", backup="backup"), lane("backup")], self.ledger)
        answer = router.route(job(), allowance=available,
                              execute=lambda item, value: adapter.run(value)
                              if item["name"] == "agent" else {"status": "done"})
        self.assertEqual(answer["lane"], "backup")
        self.assertNotIn("private content", self.path.read_text())

    def test_agent_result_failure_requires_reconciliation(self):
        def post(url, *_):
            if url.endswith("/start"):
                return {"task_id": "job-1"}
            if url.endswith("/status"):
                return {"status": "done"}
            raise RuntimeError("private content")

        adapter = AgentFrameworkAdapter("agent", self.ledger,
                                        driver=HTTPDriver("https://agent.example.invalid", post=post))
        router = Router([lane("agent", backup="backup"), lane("backup")], self.ledger)
        answer = router.route(job(), allowance=available,
                              execute=lambda item, value: adapter.run(value)
                              if item["name"] == "agent" else self.fail("unsafe backup"))
        self.assertEqual(answer, {"status": "uncertain", "lane": "agent"})
        self.assertNotIn("private content", self.path.read_text())

    def test_disabled_lanes_and_unsafe_endpoints(self):
        lanes = {item["name"]: item for item in load_register()}
        for name in ("webhook-engine", "agent-framework"):
            self.assertFalse(lanes[name]["on"])
            self.assertEqual(set(lanes[name]["capabilities"].values()), {"unknown"})
        for url in ("http://example.invalid", "https://user@example.invalid", "https://example.invalid?q=x"):
            with self.assertRaises(ValueError):
                WebhookAdapter("x", self.ledger, url=url, secret_env="PANEL_TEST_WEBHOOK_KEY")
            with self.assertRaises(ValueError):
                HTTPDriver(url)
