import json
import shutil
import stat
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from panel.api import PanelData, create_server
from panel.controller import Controller, ControllerService
from panel.flow_runner import FlowRunner
from panel.flow_store import FlowStore
from panel.tests.test_panel import certified_fixture


_TOKEN = "flow-service-test-token"


def _private_test_dir():
    root = Path.home() / ".local" / "state" / "opencode-panel-tests"
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if stat.S_IMODE(root.stat().st_mode) & 0o077:
        raise RuntimeError("test state directory must be private")
    path = root / ("service-" + uuid4().hex)
    path.mkdir(mode=0o700)
    return path


def _request(server, path, *, method="GET", body=None, token=None):
    headers = {}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    if token is not None:
        headers["X-Panel-Token"] = token
    request = Request(
        f"http://localhost:{server.server_address[1]}{path}",
        data=data,
        headers=headers,
        method=method,
    )
    try:
        with urlopen(request, timeout=5) as response:
            content = response.read()
            return response.status, json.loads(content) if content else None
    except HTTPError as response:
        content = response.read()
        return response.code, json.loads(content) if content else None


def _node(node_id, kind, config):
    return {
        "id": node_id,
        "kind": kind,
        "config": config,
        "position": {"x": 0, "y": 0},
    }


def _envelope(prompt, *, job_id=None, payload_ref=None):
    identifier = job_id or str(uuid4())
    return {
        "version": "adapter/1",
        "id": identifier,
        "kind": "code",
        "target": "panel",
        "privacy": "public",
        "payload": {"prompt": prompt},
        "payload_ref": payload_ref,
        "priority": 0,
        "idempotency_key": str(uuid4()),
        "deadline": None,
        "approval": "none",
        "reply_to": "queue",
        "created": "2026-01-01T00:00:00Z",
    }


class FlowServiceIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.root = _private_test_dir()
        self.lane = certified_fixture({
            "name": "cloud",
            "on": True,
            "owner_only": False,
            "capabilities": {
                "chat": "ok", "code": "ok", "scrape": "ok",
                "health": "ok", "control": "unknown", "report": "ok",
            },
            "target": "panel",
            "kid_safe": False,
            "provider": "openai",
            "automatic": True,
            "tier": "standard",
            "backup": None,
            "limits": {},
        })
        data = PanelData(lanes=[self.lane])
        service = ControllerService(
            self.root / "controller",
            flow_state_dir=self.root / "flows",
            approval_verifier=lambda _job_id, proof: proof == _TOKEN,
            stall_alert=data.flow_stall_alert,
            maintenance_interval=600,
            routing={
                "controller_options": {"lanes": [self.lane]},
                "execute": lambda _lane, _job: {"status": "done"},
                "allowance": lambda _lane: {
                    "daily_token_budget": 1000,
                    "daily_request_budget": 10,
                    "used_tokens": 0,
                    "used_requests": 0,
                    "projected_tokens": 1,
                    "reserve_tokens": 0,
                },
            },
        )
        self.server = create_server(
            port=0,
            data=data,
            write_token=_TOKEN,
            flow_state_dir=self.root / "flows",
            flow_service=service,
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        shutil.rmtree(self.root, ignore_errors=True)

    def test_api_approval_uses_controller_verifier_and_resumes_bound_flow(self):
        owner_thread = self.server.flow_service.dispatch(lambda: threading.get_ident())
        self.assertNotEqual(owner_thread, threading.get_ident())
        document = {
            "id": "approval-service",
            "name": "Approval service",
            "version": "flow/1",
            "nodes": [
                _node("manual", "trigger_manual", {}),
                _node("task", "task", {
                    "kind": "chat",
                    "payload": {"prompt": "Synthetic integration test task."},
                    "approval": "micah",
                }),
                _node("approval", "approval", {"approval": "micah"}),
                _node("output", "output", {"kind": "chat"}),
            ],
            "connections": [
                {"source": "manual", "target": "task", "output": "triggered"},
                *[
                    {"source": "task", "target": "approval", "output": output}
                    for output in ("success", "failed", "needs_approval", "stalled")
                ],
                {"source": "approval", "target": "output", "output": "approved"},
                {"source": "approval", "target": "output", "output": "rejected"},
                {"source": "approval", "target": "output", "output": "stalled"},
            ],
        }
        status, _ = _request(
            self.server, "/v1/flows", method="POST", body=document, token=_TOKEN,
        )
        self.assertEqual(status, 201)
        status, started = _request(
            self.server, "/v1/flows/approval-service/run", method="POST", body={},
            token=_TOKEN,
        )
        self.assertEqual((status, started["run"]["status"]), (202, "needs_approval"))
        status, inbox = _request(self.server, "/v1/approvals")
        self.assertEqual(status, 200)
        approval_id = inbox["approvals"][0]["id"]

        status, denied = _request(
            self.server, f"/v1/approvals/{approval_id}", method="POST",
            body={"action": "approve"}, token="incorrect",
        )
        self.assertEqual((status, denied["error"]), (401, "unauthorized"))
        status, decision = _request(
            self.server, f"/v1/approvals/{approval_id}", method="POST",
            body={"action": "approve"}, token=_TOKEN,
        )
        self.assertEqual((status, decision["status"]), (200, "approved"))

        status, runs = _request(
            self.server, "/v1/flows/approval-service/runs", token=_TOKEN,
        )
        self.assertEqual(status, 200)
        self.assertEqual(runs["runs"][0]["status"], "completed")

    def test_api_rejects_non_list_nodes_without_internal_error(self):
        status, response = _request(
            self.server, "/v1/flows", method="POST",
            body={
                "id": "bad-nodes",
                "name": "Bad nodes",
                "version": "flow/1",
                "nodes": 7,
                "connections": [],
            },
            token=_TOKEN,
        )
        self.assertEqual((status, response["error"]), (400, "invalid_flow"))

    def test_stalled_flow_is_published_without_flow_content(self):
        document = {
            "id": "http-stall",
            "name": "HTTP stall",
            "version": "flow/1",
            "nodes": [
                _node("manual", "trigger_manual", {}),
                _node("request", "http_request", {
                    "method": "GET", "url": "https://example.com/status",
                }),
                _node("output", "output", {"kind": "chat"}),
            ],
            "connections": [
                {"source": "manual", "target": "request", "output": "triggered"},
                {"source": "request", "target": "output", "output": "success"},
                {"source": "request", "target": "output", "output": "failed"},
                {"source": "request", "target": "output", "output": "stalled"},
            ],
        }
        _request(self.server, "/v1/flows", method="POST", body=document, token=_TOKEN)
        status, started = _request(
            self.server, "/v1/flows/http-stall/run", method="POST", body={},
            token=_TOKEN,
        )
        self.assertEqual((status, started["run"]["status"]), (202, "stalled"))
        status, stalled = _request(self.server, "/v1/stalled")
        self.assertEqual(status, 200)
        self.assertEqual(stalled["items"][0]["type"], "flow")
        self.assertNotIn("Synthetic", json.dumps(stalled))

    def test_reserved_run_is_recovered_once_and_changed_flow_is_uncertain(self):
        state = self.root / "recovery"
        flow_dir = self.root / "recovery-flows"
        store = FlowStore(flow_dir)
        document = {
            "id": "reserved-flow",
            "name": "Reserved flow",
            "version": "flow/1",
            "nodes": [
                _node("manual", "trigger_manual", {}),
                _node("output", "output", {"kind": "chat"}),
            ],
            "connections": [
                {"source": "manual", "target": "output", "output": "triggered"},
            ],
        }
        store.create(document)
        run_id, _ = store.reserve_run(
            document["id"], str(uuid4()), document,
        )
        service = ControllerService(
            state, flow_state_dir=flow_dir, maintenance_interval=600,
        )
        try:
            recovered = service.dispatch(lambda: service.flow_runner.get_run(run_id))
            self.assertEqual(recovered["status"], "completed")
            service.dispatch(lambda: service.flow_runner.recover_reserved(
                run_id, document, store.reserved_runs()[0]["flow_digest"],
            ))
            self.assertEqual(len(service.dispatch(lambda: service.flow_runner.list_runs())), 1)
        finally:
            service.close()

        changed = dict(document, name="Changed after reservation")
        store.create(dict(document, id="changed-flow"))
        changed_run, _ = store.reserve_run(
            "changed-flow", str(uuid4()), store.get_flow("changed-flow"),
        )
        store.update("changed-flow", dict(store.get_flow("changed-flow"), name=changed["name"]))
        service = ControllerService(
            state / "changed-controller",
            flow_state_dir=flow_dir,
            maintenance_interval=600,
        )
        try:
            uncertain = service.dispatch(
                lambda: service.flow_runner.get_run(changed_run),
            )
            self.assertEqual(uncertain["status"], "uncertain")
            self.assertEqual(uncertain["reason"], "flow_changed")
            self.assertEqual(service.dispatch(lambda: service.controller.jobs()), [])
        finally:
            service.close()

    def test_engine_build_qwen_is_manual_and_case_text_is_blocked(self):
        lanes = [
            dict(self.lane, name="codex", provider="openai"),
            dict(self.lane, name="qwen-paste", provider="qwen", automatic=False),
            dict(self.lane, name="zen-deepseek", provider="deepseek"),
        ]
        service_dir = self.root / "classification"
        controller = Controller(
            service_dir,
            lanes=lanes,
            status_path=service_dir / "status.md",
            flow_job_classifier=lambda _job: "legal_engine_build",
        )
        try:
            build = _envelope("Implement generic software scaffolding.")
            controller.submit_flow_job(
                build, declared_engine=True, requested_lane="qwen-paste",
            )
            controller.run_once()
            routed = next(job for job in controller.jobs() if job["id"] == build["id"])
            self.assertEqual((routed["state"], routed["lane"]), ("manual", "qwen-paste"))

            case_text = _envelope(
                "Summarize this synthetic contract and identify its legal obligations.",
            )
            controller.submit_flow_job(
                case_text, declared_engine=True, requested_lane="qwen-paste",
            )
            controller.run_once()
            blocked = next(job for job in controller.jobs() if job["id"] == case_text["id"])
            self.assertEqual(blocked["state"], "blocked")
            self.assertIsNone(blocked["lane"])

            unresolved = _envelope(
                "Use the unresolved reference.", payload_ref="private-reference",
            )
            with self.assertRaisesRegex(ValueError, "payload references cannot be resolved"):
                controller.submit_flow_job(
                    unresolved, declared_engine=True, requested_lane="qwen-paste",
                )
        finally:
            controller.close()

    def test_unmeasured_flow_lane_does_not_execute(self):
        lane = dict(self.lane, tested="untested", capability_profile={})
        directory = self.root / "unmeasured-controller"
        controller = Controller(directory, lanes=[lane],
                                status_path=directory / "status.md")
        try:
            envelope = _envelope("Build fictional example.")
            controller.submit_flow_job(envelope)
            controller.run_once(execute=lambda *_: self.fail("uncertified execution"))
            record = next(item for item in controller.jobs() if item["id"] == envelope["id"])
            self.assertEqual(record["state"], "blocked")
            self.assertIsNone(record["lane"])
            records = [json.loads(line) for line in
                       (directory / "routing.jsonl").read_text().splitlines()]
            self.assertTrue(any(item.get("error") == "measure_first"
                                for item in records))
        finally:
            controller.close()

    def test_default_browser_scan_allows_clean_nonlegal_work_but_blocks_match(self):
        deepseek = dict(self.lane, name="zen-deepseek", provider="deepseek")
        controller = Controller(
            self.root / "default-classifier",
            lanes=[deepseek],
            status_path=self.root / "default-classifier" / "status.md",
        )
        try:
            clean = _envelope("Build generic software scaffolding.")
            controller.submit_flow_job(clean)
            calls = []

            def execute(lane, _job):
                calls.append(lane["name"])
                return {"status": "done"}

            allowance = lambda _lane: {
                "daily_token_budget": 1000,
                "daily_request_budget": 10,
                "used_tokens": 0,
                "used_requests": 0,
                "projected_tokens": 1,
                "reserve_tokens": 0,
            }
            controller.run_once(execute=execute, allowance=allowance)
            self.assertEqual(calls, ["zen-deepseek"])
            self.assertEqual(controller.jobs()[0]["state"], "done")

            matched = _envelope("Summarize this synthetic contract.")
            controller.submit_flow_job(matched)
            controller.run_once(execute=execute, allowance=allowance)
            self.assertEqual(calls, ["zen-deepseek"])
            self.assertEqual(controller.jobs()[1]["state"], "blocked")
        finally:
            controller.close()

    def test_safe_failure_follows_qwen_fallback_without_automated_paste(self):
        codex = dict(self.lane, name="codex", provider="openai", automatic=True)
        qwen = dict(self.lane, name="qwen-paste", provider="qwen", automatic=False)
        controller = Controller(
            self.root / "fallback-controller",
            lanes=[codex, qwen],
            status_path=self.root / "fallback-controller" / "status.md",
            flow_job_classifier=lambda _job: "legal_engine_build",
        )
        runner = FlowRunner(None, controller)
        try:
            flow = {
                "id": "safe-fallback",
                "name": "Safe fallback",
                "version": "flow/1",
                "engine": "legal-engine",
                "nodes": [
                    _node("manual", "trigger_manual", {}),
                    _node("codex-route", "lane_select", {
                        "lane": "codex", "kind": "code", "privacy": "public",
                        "target": "panel",
                    }),
                    _node("primary", "task", {
                        "kind": "code", "payload": {"prompt": "Build generic software scaffolding."},
                        "privacy": "public", "target": "panel",
                    }),
                    _node("fallback", "fallback", {}),
                    _node("qwen-route", "lane_select", {
                        "lane": "qwen-paste", "kind": "code", "privacy": "public",
                        "target": "panel",
                    }),
                    _node("backup", "task", {
                        "kind": "code", "payload": {"prompt": "Continue generic software scaffolding."},
                        "privacy": "public", "target": "panel",
                    }),
                    _node("output", "output", {"kind": "code"}),
                ],
                "connections": [
                    {"source": "manual", "target": "codex-route", "output": "triggered"},
                    {"source": "codex-route", "target": "primary", "output": "selected"},
                    {"source": "codex-route", "target": "output", "output": "manual"},
                    {"source": "codex-route", "target": "output", "output": "stalled"},
                    *[
                        {"source": "primary", "target": "fallback", "output": output}
                        for output in ("success", "failed", "needs_approval", "stalled")
                    ],
                    {"source": "fallback", "target": "qwen-route", "output": "fallback"},
                    {"source": "fallback", "target": "output", "output": "primary"},
                    {"source": "fallback", "target": "output", "output": "stalled"},
                    {"source": "qwen-route", "target": "backup", "output": "selected"},
                    {"source": "qwen-route", "target": "output", "output": "manual"},
                    {"source": "qwen-route", "target": "output", "output": "stalled"},
                    *[
                        {"source": "backup", "target": "output", "output": output}
                        for output in ("success", "failed", "needs_approval", "stalled")
                    ],
                ],
            }
            started = runner.start(flow)
            self.assertEqual(started["status"], "waiting")
            controller.run_once(
                execute=lambda lane, _job: (
                    {"status": "failed", "retry_safe": True}
                    if lane["name"] == "codex" else self.fail("paste must stay manual")
                ),
                allowance=lambda _lane: {
                    "daily_token_budget": 1000,
                    "daily_request_budget": 10,
                    "used_tokens": 0,
                    "used_requests": 0,
                    "projected_tokens": 1,
                    "reserve_tokens": 0,
                },
            )
            result = runner.resume(started["run_id"], flow)
            self.assertEqual(result["status"], "waiting")
            states = {item["node_id"]: item for item in result["nodes"]}
            self.assertEqual(states["fallback"]["output"], "fallback")
            self.assertEqual(states["qwen-route"]["output"], "selected")
            self.assertEqual(states["backup"]["state"], "waiting")
            controller.run_once()
            self.assertEqual(controller.jobs()[0]["state"], "failed")
            self.assertEqual(
                (controller.jobs()[1]["state"], controller.jobs()[1]["lane"]),
                ("manual", "qwen-paste"),
            )
        finally:
            runner.close()
            controller.close()

    def test_retry_safe_failure_without_fallback_stalls_and_alerts(self):
        lane = dict(self.lane, name="codex", provider="openai")
        controller = Controller(
            self.root / "no-fallback-controller",
            lanes=[lane],
            status_path=self.root / "no-fallback-controller" / "status.md",
            flow_job_classifier=lambda _job: "non_legal",
        )
        alerts = []
        runner = FlowRunner(None, controller, stall_alert=alerts.append)
        try:
            flow = {
                "id": "missing-fallback",
                "name": "Missing fallback",
                "version": "flow/1",
                "nodes": [
                    _node("manual", "trigger_manual", {}),
                    _node("task", "task", {
                        "kind": "code", "payload": {"prompt": "Build generic scaffolding."},
                    }),
                    _node("output", "output", {"kind": "code"}),
                ],
                "connections": [
                    {"source": "manual", "target": "task", "output": "triggered"},
                    *[
                        {"source": "task", "target": "output", "output": output}
                        for output in ("success", "failed", "needs_approval", "stalled")
                    ],
                ],
            }
            started = runner.start(flow)
            controller.run_once(
                execute=lambda _lane, _job: {"status": "failed", "retry_safe": True},
                allowance=lambda _lane: {
                    "daily_token_budget": 1000,
                    "daily_request_budget": 10,
                    "used_tokens": 0,
                    "used_requests": 0,
                    "projected_tokens": 1,
                    "reserve_tokens": 0,
                },
            )
            result = runner.resume(started["run_id"], flow)
            self.assertEqual(result["status"], "stalled")
            self.assertEqual(result["reason"], "fallback_unavailable")
            self.assertEqual(alerts[0]["error"], "fallback_unavailable")
        finally:
            runner.close()
            controller.close()


if __name__ == "__main__":
    unittest.main()
