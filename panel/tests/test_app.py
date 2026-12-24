import json
import shutil
import stat
import threading
import time
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from panel.api import create_server
from panel.app import PanelApplication, default_config


_TEST_ROOT = Path.home() / ".local" / "state" / "opencode-panel-tests"
_TEST_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
if stat.S_IMODE(_TEST_ROOT.stat().st_mode) & 0o077:
    raise RuntimeError("panel test state root must be private")


def new_state_dir():
    path = _TEST_ROOT / ("app-" + uuid4().hex)
    path.mkdir(mode=0o700)
    return path


def get_json(url):
    with urlopen(url, timeout=3) as response:
        return response.status, json.loads(response.read())


def post_json(url, body, token):
    request = Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "X-Panel-Token": token},
        method="POST",
    )
    with urlopen(request, timeout=5) as response:
        return response.status, json.loads(response.read())


def wait_until(predicate, timeout=8):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return False


def job():
    return {
        "version": "adapter/1",
        "id": str(uuid4()),
        "kind": "code",
        "target": "any",
        "privacy": "public",
        "payload": {},
        "payload_ref": None,
        "priority": 5,
        "idempotency_key": str(uuid4()),
        "deadline": None,
        "approval": "none",
        "reply_to": "queue",
        "created": "2026-01-01T00:00:00Z",
    }


def wait_for_health(app, predicate, timeout=8):
    return wait_until(
        lambda: predicate(get_json(
            f"http://127.0.0.1:{app.panel_port}/v1/health")[1]),
        timeout,
    )


def test_unified_launcher_starts_live_parts_and_joins_every_thread():
    state_dir = new_state_dir()
    config = default_config(state_dir)
    config["panel"]["port"] = 0
    config["factory"]["server"]["port"] = 0
    app = PanelApplication(state_dir, config=config, environ={"PANEL_WRITE_TOKEN": "local-test"})
    try:
        app.start()
        healthy = wait_for_health(app, lambda value: all(
            value["components"][name]["state"] in {"running", "disabled"}
            for name in ("controller", "flow_runner", "factory", "phone_service")
        ))
        assert healthy, app.data.health()

        with urlopen(f"http://127.0.0.1:{app.panel_port}/", timeout=3) as response:
            status, page = response.status, response.read()
        assert status == 200 and b"<html" in page.lower()
        flow = {
            "id": "live-flow",
            "name": "Live flow",
            "version": "flow/1",
            "nodes": [
                {"id": "start", "kind": "trigger_manual", "config": {},
                 "position": {"x": 0, "y": 0}},
                {"id": "finish", "kind": "output", "config": {"kind": "chat"},
                 "position": {"x": 1, "y": 1}},
            ],
            "connections": [{
                "source": "start", "target": "finish", "output": "triggered",
            }],
        }
        api_root = f"http://127.0.0.1:{app.panel_port}"
        assert post_json(api_root + "/v1/flows", flow, "local-test")[0] == 201
        run_status, run = post_json(
            api_root + "/v1/flows/live-flow/run", {}, "local-test",
        )
        assert run_status == 202
        assert run["run"]["status"] == "completed"
        assert get_json(f"http://127.0.0.1:{app.factory_server.server_address[1]}/health") == (
            200, {"ok": True},
        )
        request = Request(
            f"http://127.0.0.1:{app.factory_server.server_address[1]}/webhook",
            data=b'{"text":"must not be accepted by default"}',
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urlopen(request, timeout=3)
            raise AssertionError("disabled webhook unexpectedly accepted a request")
        except HTTPError as response:
            assert response.code == 404

        before = threading.get_ident()
        flow_owner = app.dispatch(
            lambda: (threading.get_ident(), app.flow_runner._owner_thread))
        assert flow_owner[0] == flow_owner[1] and flow_owner[0] != before
        item = job()
        app.dispatch(lambda: app._controller.submit(item))
        factory_job_id = str(uuid4())
        app.factory_app.queue.enqueue({
            "id": factory_job_id, "target": "generic", "privacy": "public",
            "text": "payload must stay out of panel snapshots",
        })
        assert wait_until(lambda: any(
            job_row["job_id"] == item["id"]
            for group in app.data.queue()["lanes"] for job_row in group["jobs"]
        ))
        serialized = json.dumps(app.data.queue())
        assert item["id"] in serialized
        assert factory_job_id not in serialized
        assert "factory-" in serialized
        assert "payload must stay out of panel snapshots" not in serialized

        blocked = threading.Event()
        release = threading.Event()
        dispatcher_thread = threading.Thread(target=lambda: app.dispatch(
            lambda: (blocked.set(), release.wait(2))))
        dispatcher_thread.start()
        assert blocked.wait(2)
        delayed = []
        try:
            app.dispatch(lambda: delayed.append(True), timeout=0.01)
            raise AssertionError("blocked dispatch did not time out")
        except RuntimeError as error:
            assert "timed out" in str(error)
        release.set()
        dispatcher_thread.join(3)
        assert not delayed
    finally:
        factory = app.factory_app
        joined = app.stop()
        assert joined
        assert all(not thread.is_alive() for thread in app._threads.values())
        if factory is not None:
            assert all(not thread.is_alive() for thread in factory.worker_threads.values()
                       if thread is not None)
        shutil.rmtree(state_dir, ignore_errors=True)


def test_crashed_controller_stalls_then_clears_after_stable_recovery():
    state_dir = new_state_dir()
    config = default_config(state_dir)
    config["panel"]["port"] = 0
    config["factory"]["enabled"] = False
    config["controller"].update({
        "poll_seconds": 0.05,
        "restart_backoff_seconds": 0.3,
        "stall_after_failures": 1,
    })
    app = PanelApplication(state_dir, config=config)
    original = app._controller_owner_loop
    failures_left = [1]

    def crash_once():
        if failures_left[0]:
            failures_left[0] -= 1
            raise RuntimeError("internal detail must not be exposed")
        original()

    app._controller_owner_loop = crash_once
    try:
        app.start()
        assert wait_until(lambda: any(
            item.get("type") == "component" and item.get("id") == "controller"
            for item in app.data.stalled()["items"]
        ))
        status, health = get_json(f"http://127.0.0.1:{app.panel_port}/v1/health")
        assert status == 200
        assert health["components"]["controller"] == {
            "state": "stalled", "failures": 1,
        }
        assert "internal detail" not in json.dumps(health)
        assert wait_for_health(app, lambda value: (
            value["components"]["controller"]["state"] == "running"
            and value["components"]["controller"]["failures"] == 0
        ))
        assert wait_until(lambda: not any(
            item.get("type") == "component" and item.get("id") == "controller"
            for item in app.data.stalled()["items"]
        ))
    finally:
        assert app.stop()
        shutil.rmtree(state_dir, ignore_errors=True)


def test_factory_crash_keeps_stall_alert_until_stable_recovery():
    state_dir = new_state_dir()
    config = default_config(state_dir)
    config["panel"]["port"] = 0
    config["factory"]["server"]["port"] = 0
    config["controller"].update({
        "poll_seconds": 0.05,
        "restart_backoff_seconds": 0.05,
        "stall_after_failures": 1,
        "stable_recovery_seconds": 1,
    })
    app = PanelApplication(state_dir, config=config)
    try:
        app.start()
        assert wait_for_health(app, lambda value:
                               value["components"]["factory"]["state"] == "running")
        factory = app.factory_app
        watcher = factory.worker_threads["watcher"]
        original_claim = factory._claim
        factory._claim = lambda: (_ for _ in ()).throw(RuntimeError("internal detail"))
        assert wait_until(lambda: (
            app.data.health()["components"]["factory"]["state"] == "stalled"
            and any(item.get("type") == "component" and item.get("id") == "factory"
                    for item in app.data.stalled()["items"])
        ))
        time.sleep(0.15)
        assert app.data.health()["components"]["factory"]["state"] == "stalled"
        assert "internal detail" not in json.dumps(app.data.health())
        factory._claim = original_claim
        assert wait_for_health(app, lambda value: (
            value["components"]["factory"]["state"] == "running"
            and value["components"]["factory"]["failures"] == 0
        ))
        assert app.factory_app.worker_threads["watcher"] is watcher
    finally:
        assert app.stop()
        shutil.rmtree(state_dir, ignore_errors=True)


def test_phone_service_uses_inline_config_interval_and_recovers():
    state_dir = new_state_dir()
    config = default_config(state_dir)
    config["panel"]["port"] = 0
    config["factory"]["enabled"] = False
    config["controller"].update({
        "poll_seconds": 0.03,
        "restart_backoff_seconds": 0.05,
        "stall_after_failures": 1,
        "stable_recovery_seconds": 1,
    })
    config["phone"] = {
        "enabled": True,
        "settings": {
            "heartbeat_key_env": "PANEL_TEST_PHONE_KEY",
            "allowance_file": str(state_dir / "allowance.json"),
            "poll_seconds": 0.2,
            "bridge": {"heartbeat_issue": 1},
        },
    }
    calls = []
    fail_once = [True]

    class FakePhoneService:
        def __init__(self, controller, *_args, **_kwargs):
            self.controller = controller

        def tick(self):
            calls.append(time.monotonic())
            if fail_once[0]:
                fail_once[0] = False
                raise RuntimeError("private phone error")
            self.controller.run_once()

    app = PanelApplication(
        state_dir, config=config,
        environ={"PANEL_TEST_PHONE_KEY": "k" * 32},
    )
    with patch("phone.node.bridge.Bridge.from_config", return_value=object()), \
            patch("panel.adapters.phone_node.PhoneNodeAdapter", return_value=object()), \
            patch("panel.phone_service.PhoneService", FakePhoneService):
        try:
            app.start()
            assert wait_until(lambda: (
                app.data.health()["components"]["phone_service"]["state"] == "stalled"
                and any(item.get("type") == "component"
                        and item.get("id") == "phone_service"
                        for item in app.data.stalled()["items"])
            ))
            assert wait_for_health(app, lambda value: (
                value["components"]["phone_service"]["state"] == "running"
                and value["components"]["phone_service"]["failures"] == 0
            ))
            assert wait_until(lambda: len(calls) >= 3)
            assert min(right - left for left, right in zip(calls[1:], calls[2:])) >= 0.14
        finally:
            assert app.stop()
            shutil.rmtree(state_dir, ignore_errors=True)


def test_generated_config_is_private_and_api_refuses_non_loopback_bind():
    state_dir = new_state_dir()
    app = PanelApplication(state_dir)
    try:
        assert app.config_created
        assert app.config_path == state_dir / "config.json"
        assert stat.S_IMODE(app.config_path.stat().st_mode) == 0o600
        assert app.config["factory"]["webhook"]["enabled"] is False
        assert app.config["phone"]["enabled"] is False
        try:
            create_server(host="0.0.0.0", port=0)
            raise AssertionError("external API binding was accepted")
        except ValueError:
            pass
    finally:
        shutil.rmtree(state_dir, ignore_errors=True)


def test_environment_state_and_port_overrides_take_precedence():
    state_dir = new_state_dir()
    controller_dir = state_dir / "controller"
    config = default_config(state_dir)
    config["panel"]["port"] = 8765
    app = PanelApplication(
        None, config=config,
        environ={
            "PANEL_STATE_DIR": str(state_dir),
            "PANEL_CONTROLLER_STATE_DIR": str(controller_dir),
            "PANEL_PORT": "0",
        },
    )
    try:
        assert app.state_dir == state_dir.resolve()
        assert app.controller_state_dir == controller_dir.resolve()
        assert app.panel_port == 0
    finally:
        shutil.rmtree(state_dir, ignore_errors=True)

    legacy_state = new_state_dir()
    legacy_config = default_config(legacy_state)
    legacy_config["panel"]["port"] = 8765
    legacy_app = PanelApplication(
        legacy_state, config=legacy_config,
        environ={"PANEL_API_PORT": "4321"},
    )
    try:
        assert legacy_app.panel_port == 4321
    finally:
        shutil.rmtree(legacy_state, ignore_errors=True)
