import json
import http.client
import shutil
import stat
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from panel.api import PanelData, create_server
from panel.flow_store import FlowStore


TOKEN = "unit-test-only"


def test_state_dir():
    root = Path.home() / ".local" / "state" / "opencode-panel-tests"
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if stat.S_IMODE(root.stat().st_mode) & 0o077:
        raise RuntimeError("test state directory must be private")
    directory = root / ("test-" + uuid4().hex)
    directory.mkdir(mode=0o700)
    return directory


def flow(name="sample"):
    return {
        "id": "flow-1",
        "name": name,
        "version": "flow/1",
        "nodes": [
            {"id": "start", "kind": "trigger_manual", "config": {},
             "position": {"x": 0, "y": 0}},
            {"id": "finish", "kind": "output", "config": {"kind": "chat"},
             "position": {"x": 1, "y": 1}},
        ],
        "connections": [{"source": "start", "target": "finish", "output": "triggered"}],
    }


def request(server, path, *, method="GET", body=None, token=None, extra_headers=None):
    headers = {}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    if token is not None:
        headers["X-Panel-Token"] = token
    if extra_headers:
        headers.update(extra_headers)
    req = Request(f"http://localhost:{server.server_address[1]}{path}",
                  data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=3) as response:
            content = response.read()
            return response.status, json.loads(content) if content else None
    except HTTPError as response:
        content = response.read()
        return response.code, json.loads(content) if content else None


class FlowAPITests(unittest.TestCase):
    def setUp(self):
        self.test_dir = test_state_dir()
        self.state_dir = self.test_dir / "state"
        self.data = PanelData(lanes=[], controller_state_dir=self.state_dir)
        self.server = create_server(
            port=0, data=self.data, write_token=TOKEN, flow_state_dir=self.state_dir
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)

    def close_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def create_flow(self, document=None):
        return request(
            self.server, "/v1/flows", method="POST",
            body=document or flow(), token=TOKEN,
        )

    def test_all_flow_reads_and_writes_require_token(self):
        self.assertEqual(self.create_flow()[0], 201)
        for path in ("/v1/flows", "/v1/flows/flow-1", "/v1/flows/flow-1/history",
                     "/v1/flows/flow-1/runs"):
            with self.subTest(path=path):
                self.assertEqual(request(self.server, path)[0], 401)
                self.assertEqual(request(self.server, path, token="incorrect")[0], 401)
        self.assertEqual(request(
            self.server, "/v1/flows/flow-1", method="PUT", body=flow("private"),
        )[0], 401)
        self.assertEqual(request(
            self.server, "/v1/flows/flow-1", method="DELETE",
        )[0], 401)

    def test_list_is_metadata_only_and_full_data_is_authenticated(self):
        expected = flow()
        self.assertEqual(self.create_flow(expected)[0], 201)
        status, listing = request(self.server, "/v1/flows", token=TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual(listing, {"flows": [{
            "id": expected["id"], "name": expected["name"], "version": "flow/1",
            "updated_at": listing["flows"][0]["updated_at"],
        }]})
        self.assertNotIn("nodes", json.dumps(listing))
        status, response = request(self.server, "/v1/flows/flow-1", token=TOKEN)
        self.assertEqual((status, response["flow"]), (200, expected))

    def test_versions_update_restore_and_delete(self):
        self.assertEqual(self.create_flow()[0], 201)
        changed = flow("renamed")
        status, result = request(
            self.server, "/v1/flows/flow-1", method="PUT", body=changed, token=TOKEN,
        )
        self.assertEqual((status, result["flow"]["name"]), (200, "renamed"))
        status, history = request(self.server, "/v1/flows/flow-1/history", token=TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual([item["version"] for item in history["versions"]], [2, 1])
        with patch("panel.api.PanelRequestHandler._validate_flow",
                   side_effect=ValueError("must not be returned")):
            status, invalid = request(
                self.server, "/v1/flows/flow-1/restore/1", method="POST", token=TOKEN,
            )
        self.assertEqual((status, invalid["error"]), (422, "invalid_flow_version"))
        status, restored = request(
            self.server, "/v1/flows/flow-1/restore/1", method="POST", token=TOKEN,
        )
        self.assertEqual((status, restored["flow"]["name"]), (200, "sample"))
        status, history = request(self.server, "/v1/flows/flow-1/history", token=TOKEN)
        self.assertEqual([item["version"] for item in history["versions"]], [3, 2, 1])
        status, deleted = request(
            self.server, "/v1/flows/flow-1", method="DELETE", token=TOKEN,
        )
        self.assertEqual((status, deleted), (200, {"id": "flow-1", "deleted": True}))
        self.assertEqual(request(self.server, "/v1/flows/flow-1", token=TOKEN)[0], 404)
        self.assertEqual(request(self.server, "/v1/flows/flow-1/history", token=TOKEN)[0], 404)

    def test_unknown_versions_and_untrusted_legal_override_are_rejected(self):
        unsupported = flow()
        unsupported["version"] = "flow/99"
        self.assertEqual(self.create_flow(unsupported)[0], 400)
        untrusted = flow()
        untrusted["nodes"][1] = {
            "id": "task", "kind": "task",
            "config": {"kind": "chat", "payload": {"prompt": "example"},
                       "legal": False},
            "position": {"x": 1, "y": 1},
        }
        self.assertEqual(self.create_flow(untrusted)[1]["error"],
                         "legal_classification_requires_trusted_source")

    def test_potentially_eligible_lane_selections_are_saved_without_classification(self):
        from panel.register import load_register
        lanes = load_register()
        next(lane for lane in lanes if lane["name"] == "zen-deepseek")["on"] = True
        for lane_name in ("zen-deepseek", "qwen-paste"):
            document = flow()
            document["id"] = "flow-" + lane_name
            document["nodes"] = [
                {"id": "start", "kind": "trigger_manual", "config": {},
                 "position": {"x": 0, "y": 0}},
                {"id": "select", "kind": "lane_select",
                 "config": {"lane": lane_name, "kind": "code"},
                 "position": {"x": 1, "y": 0}},
                {"id": "task", "kind": "task",
                 "config": {"kind": "code", "payload": {"prompt": "sample"}},
                 "position": {"x": 2, "y": 0}},
                {"id": "finish", "kind": "output", "config": {"kind": "chat"},
                 "position": {"x": 3, "y": 0}},
            ]
            document["connections"] = [
                {"source": "start", "target": "select", "output": "triggered"},
                {"source": "select", "target": "task", "output": "selected"},
                {"source": "select", "target": "finish", "output": "manual"},
                {"source": "select", "target": "finish", "output": "stalled"},
                *[
                    {"source": "task", "target": "finish", "output": output}
                    for output in ("success", "failed", "needs_approval", "stalled")
                ],
            ]
            with patch("panel.api.load_register", return_value=lanes):
                status, result = self.create_flow(document)
            with self.subTest(lane=lane_name):
                self.assertEqual(status, 201)
                self.assertEqual(result["flow"], document)
            for field, value in (("engine", "legal-engine"), ("job", "legal")):
                declared = json.loads(json.dumps(document))
                declared["id"] += "-" + field
                declared[field] = value
                with patch("panel.api.load_register", return_value=lanes):
                    declared_status, _ = self.create_flow(declared)
                with self.subTest(lane=lane_name, declaration=field):
                    self.assertEqual(
                        declared_status,
                        201 if lane_name == "qwen-paste" and field == "engine" else 400,
                    )

    def test_bad_ids_and_oversized_documents_are_rejected_without_echoing_input(self):
        self.assertEqual(request(
            self.server, "/v1/flows/%2e%2e", token=TOKEN,
        )[0], 400)
        self.assertEqual(request(
            self.server, "/v1/flows/%2Fetc", token=TOKEN,
        )[0], 400)
        conn = http.client.HTTPConnection("localhost", self.server.server_address[1], timeout=3)
        conn.putrequest("POST", "/v1/flows")
        conn.putheader("X-Panel-Token", TOKEN)
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Content-Length", str(512 * 1024 + 1))
        conn.endheaders()
        response = conn.getresponse()
        status, body = response.status, response.read()
        conn.close()
        response = json.loads(body)
        self.assertEqual(status, 400)
        self.assertNotIn("x" * 64, json.dumps(response))

    def test_runner_is_explicit_and_responses_do_not_expose_results(self):
        self.create_flow()
        self.assertEqual(request(
            self.server, "/v1/flows/flow-1/run", method="POST", token=TOKEN,
        )[0], 503)
        class Runner:
            def start(self, document, *, run_id, trigger):
                self.called = (document, trigger)
                return {"run_id": run_id, "flow_id": document["id"], "status": "running",
                        "private_result": "must-not-leak"}

            def list_runs(self, *, flow_id=None):
                return [{"run_id": "run-1", "flow_id": flow_id, "status": "waiting",
                         "private_result": "must-not-leak"}]

        self.server.flow_runner = Runner()
        self.assertEqual(request(
            self.server, "/v1/flows/flow-1/run", method="POST", token=TOKEN,
        )[1]["error"], "flow_dispatcher_unavailable")
        self.server.flow_dispatcher = lambda call: call()
        listener = self.data.subscribe()
        status, started = request(
            self.server, "/v1/flows/flow-1/run", method="POST", token=TOKEN,
        )
        event = listener.get(timeout=1)
        self.data.unsubscribe(listener)
        self.assertEqual(set(event), {"type", "revision"})
        self.assertEqual(event["type"], "flow_run_changed")
        self.assertEqual((status, started["run"]["status"]), (202, "running"))
        self.assertNotIn("private_result", json.dumps(started))
        status, runs = request(self.server, "/v1/flows/flow-1/runs", token=TOKEN)
        self.assertEqual((status, runs["runs"][0]["status"]), (200, "waiting"))
        self.assertNotIn("private_result", json.dumps(runs))

    def test_run_idempotency_reuses_reserved_run_and_rejects_stale_flow(self):
        self.create_flow()

        class Runner:
            def __init__(self):
                self.calls = []

            def start(self, document, *, run_id, trigger):
                self.calls.append((document["name"], run_id, trigger))
                return {"run_id": run_id, "flow_id": document["id"], "status": "running"}

        runner = Runner()
        self.server.flow_runner = runner
        self.server.flow_dispatcher = lambda call: call()
        key = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        path = "/v1/flows/flow-1/run"
        extra = {"Idempotency-Key": key}
        with ThreadPoolExecutor(max_workers=2) as pool:
            a, b = list(pool.map(
                lambda _index: request(
                    self.server, path, method="POST", body={}, token=TOKEN,
                    extra_headers=extra,
                ),
                range(2),
            ))
        self.assertEqual((a[0], b[0]), (202, 202))
        self.assertEqual(a[1]["run"]["run_id"], b[1]["run"]["run_id"])
        self.assertEqual(runner.calls[-2][1], runner.calls[-1][1])

        changed = flow("changed")
        self.assertEqual(request(
            self.server, "/v1/flows/flow-1", method="PUT", body=changed, token=TOKEN,
        )[0], 200)
        status, result = request(self.server, path, method="POST", body={}, token=TOKEN,
                                 extra_headers=extra)
        self.assertEqual(status, 409)
        self.assertEqual(result["error"], "flow_conflict")

    def test_runtime_run_change_callback_emits_revision_only_event(self):
        self.create_flow()

        class Runner:
            run_changed = None

            def start(self, document, *, run_id, trigger):
                self.run_changed()
                return {"run_id": run_id, "flow_id": document["id"], "status": "running"}

        self.server.flow_runner = Runner()
        self.server.flow_dispatcher = lambda call: call()
        listener = self.data.subscribe()
        status, _ = request(
            self.server, "/v1/flows/flow-1/run", method="POST", token=TOKEN,
        )
        event = listener.get(timeout=1)
        self.data.unsubscribe(listener)
        self.assertEqual(status, 202)
        self.assertEqual(event, {"type": "flow_run_changed", "revision": event["revision"]})

    def test_flow_events_publish_only_revision(self):
        listener = self.data.subscribe()
        self.create_flow()
        event = listener.get(timeout=1)
        self.data.unsubscribe(listener)
        self.assertEqual(set(event), {"type", "revision"})
        self.assertEqual(event["type"], "flow_changed")
        self.assertNotIn("flow-1", json.dumps(event))
        self.assertNotIn("nodes", json.dumps(event))

    def test_openapi_schema_accepts_flow_fixtures(self):
        try:
            import jsonschema
            import yaml
        except ImportError:
            self.skipTest("OpenAPI validation requires PyYAML and jsonschema")
        root = Path(__file__).resolve().parents[1]
        contract = yaml.safe_load((root / "api/openapi.yaml").read_text(encoding="utf-8"))
        validator = jsonschema.Draft202012Validator(
            contract["components"]["schemas"]["Flow"],
            resolver=jsonschema.RefResolver.from_schema(contract),
        )
        validator.validate(flow())
        declared = flow()
        declared["engine"] = "legal-engine"
        validator.validate(declared)
        declared["engine"] = "other"
        self.assertFalse(validator.is_valid(declared))
        for fixture in (root / "fixtures" / "flows").glob("starter-*.json"):
            with self.subTest(fixture=fixture.name):
                validator.validate(json.loads(fixture.read_text(encoding="utf-8")))

    def test_invalid_n8n_conversion_returns_unpersisted_draft_and_safe_unmapped(self):
        import sys
        from types import ModuleType
        fake_flows = ModuleType("panel.flows")
        fake_flows.import_n8n = lambda _body: (
            flow(), [{"id": "n8n-node", "type": "n8n-nodes-base.unsupported",
                      "parameters": {"credential": "not returned"}}]
        )
        fake_flows.validate_flow = lambda *_args, **_kwargs: (_ for _ in ()).throw(
            ValueError("must not be returned")
        )
        previous = sys.modules.get("panel.flows")
        sys.modules["panel.flows"] = fake_flows
        try:
            status, response = request(
                self.server, "/v1/flows/import-n8n", method="POST",
                body={"nodes": []}, token=TOKEN,
            )
        finally:
            if previous is None:
                del sys.modules["panel.flows"]
            else:
                sys.modules["panel.flows"] = previous
        self.assertEqual(status, 422)
        self.assertFalse(response["saved"])
        self.assertEqual(response["unmapped"], [{
            "id": "n8n-node", "type": "n8n-nodes-base.unsupported",
        }])
        self.assertNotIn("credential", json.dumps(response))
        self.assertEqual(request(self.server, "/v1/flows", token=TOKEN)[1]["flows"], [])


class FlowStoreTests(unittest.TestCase):
    def test_reserved_run_key_survives_restart_before_dispatch(self):
        directory = test_state_dir()
        try:
            state = directory / "private"
            first = FlowStore(state)
            first.create(flow())
            request_key = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
            run_id, reused = first.reserve_run("flow-1", request_key, flow())
            self.assertFalse(reused)

            restarted = FlowStore(state)
            resumed_id, reused = restarted.reserve_run("flow-1", request_key, flow())
            self.assertTrue(reused)
            self.assertEqual(resumed_id, run_id)
        finally:
            shutil.rmtree(directory, ignore_errors=True)

    def test_private_persistent_storage_and_version_restore(self):
        directory = test_state_dir()
        try:
            state = directory / "private"
            store = FlowStore(state)
            self.assertEqual(stat.S_IMODE(state.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(store.database.stat().st_mode), 0o600)
            store.create(flow())
            changed = flow("changed")
            store.update("flow-1", changed)
            reopened = FlowStore(state)
            self.assertEqual(reopened.get_flow("flow-1")["name"], "changed")
            self.assertEqual(reopened.restore("flow-1", 1)["name"], "sample")
        finally:
            shutil.rmtree(directory, ignore_errors=True)

    def test_concurrent_updates_are_transactional_and_history_is_complete(self):
        directory = test_state_dir()
        try:
            store = FlowStore(directory / "private")
            store.create(flow())

            def update(index):
                store.update("flow-1", flow(f"name-{index}"))

            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(update, range(24)))
            self.assertEqual(len(store.history("flow-1")), 25)
        finally:
            shutil.rmtree(directory, ignore_errors=True)

    def test_insecure_existing_directory_is_rejected_without_chmod(self):
        directory = test_state_dir()
        try:
            state = directory / "public"
            state.mkdir(mode=0o700)
            state.chmod(0o755)
            with self.assertRaises(ValueError):
                FlowStore(state)
            self.assertEqual(stat.S_IMODE(state.stat().st_mode), 0o755)
        finally:
            shutil.rmtree(directory, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
