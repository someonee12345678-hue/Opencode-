"""Factory-level routing for GitHub jobs that require the phone lane."""

import threading

from factory.server import FactoryApp


def test_github_issue_phone_request_flows_through_registered_phone_lane(config):
    app = FactoryApp(config)

    class Phone:
        def submit(self, job):
            assert job["origin"] == "github"
            return {"queued": True, "issue_number": 1}

        def poll_result(self, job, number):
            return {"status": "text", "reply": "answer"}

        def complete(self, job_id, confirmed=False):
            return confirmed

    app.phone_bridge = Phone()
    app.queue.enqueue({
        "id": "github-phone",
        "origin": "github",
        "target": "qwen4",
        "required_resources": ["phone"],
        "text": "answer this request",
        "privacy": "public",
    })

    assert app.drain_once() == {
        "id": "github-phone", "status": "done", "reply": "answer",
    }
    assert app.queue.get("github-phone")["state"] == "completed"


def test_existing_copilot_issues_stay_on_github_lane():
    assert FactoryApp._lane({"origin": "github", "target": "copilot"}) == "github"


def test_github_intake_persists_phone_work_in_phone_queue_lane(
        config, monkeypatch):
    monkeypatch.setenv("FACTORY_GITHUB_TOKEN", "example")
    app = FactoryApp(config)

    class GitHub:
        def fetch_jobs(self, limit):
            return [{
                "id": "github-phone-intake",
                "origin": "github",
                "target": "qwen4",
                "required_resources": ["phone"],
                "text": "answer this",
            }]

    app.github_lane = GitHub()

    assert app.poll_github_once() == 1
    assert app.queue.get("github-phone-intake")["lane"] == "phone"
    claim = app.registry.claim(app.queue)
    assert claim["registry_lane"] == "phone"


def test_watchdog_recovers_phone_job_after_lane_dies_mid_job(config):
    config["workers"] = {"lease_seconds": 30, "lane_timeout_seconds": 1}
    app = FactoryApp(config)
    started, release = threading.Event(), threading.Event()

    class InterruptedPhone:
        def submit(self, job):
            started.set()
            assert release.wait(3)
            return {"queued": True, "issue_number": 1}

    class ReconnectedPhone:
        def submit(self, job):
            return {"queued": True, "issue_number": 2}

        def poll_result(self, job, number):
            return {"status": "text", "reply": "recovered answer"}

        def complete(self, job_id, confirmed=False):
            return confirmed

    app.phone_bridge = InterruptedPhone()
    app.queue.enqueue({
        "id": "recover-phone",
        "origin": "github",
        "target": "qwen4",
        "required_resources": ["phone"],
        "text": "answer this request",
        "privacy": "public",
    })
    claim = app._claim()
    result = []
    worker = threading.Thread(
        target=lambda: result.append(app._execute_claimed(claim, 0.01)),
    )
    worker.start()
    try:
        assert started.wait(2)
        assert app.registry.heartbeat("phone", now=0)
        assert app.watchdog.check(now=100) == 1
        assert app.queue.get("recover-phone")["state"] == "queued"
    finally:
        release.set()
        worker.join(3)
    assert not worker.is_alive()
    assert result == [None]

    app.register_lane("phone", ["phone"], timeout=1)
    app.phone_bridge = ReconnectedPhone()
    retry = app._claim()
    assert retry["registry_lane"] == "phone"
    assert app._execute_claimed(retry, 0.01) == {
        "id": "recover-phone", "status": "done", "reply": "recovered answer",
    }
    row = app.queue.get("recover-phone")
    assert row["state"] == "completed"
    assert row["result"]["reply"] == "recovered answer"


def test_server_restart_restores_then_reconnects_lane_health(config, tmp_path):
    from factory.lane_registry import LaneRegistry
    from factory.watchdog import Watchdog

    path = tmp_path / "lane-registry.json"
    config["storage"]["lane_registry"] = str(path)
    stale = LaneRegistry()
    stale.register("local", ["local"], now=0)
    Watchdog(stale, path).persist()

    app = FactoryApp(config)

    assert app.registry.lane("local")["dead"] is False


def test_reconnecting_builtin_lane_keeps_server_heartbeats(config):
    app = FactoryApp(config)

    app.register_lane("phone", ["phone"], timeout=1)

    assert "phone" in app._managed_lanes


def test_corrupt_watchdog_state_does_not_block_server_start(config, tmp_path):
    path = tmp_path / "lane-registry.json"
    path.write_text("{", encoding="utf-8")
    config["storage"]["lane_registry"] = str(path)

    app = FactoryApp(config)

    assert app.registry.lane("local")["dead"] is False
