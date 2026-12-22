import json
import os
import subprocess
from datetime import datetime
from uuid import uuid4

import pytest

from phone.node.bridge import BridgeConflict
from phone.node.night_jobs import NightWorker, ResultConflict, in_window, install, load_environment, run_scrape


class Bridge:
    def __init__(self):
        self.comments = {}
        self.posts = []
        self.fail_post = False
        self.fail_read = False

    def result(self, number):
        if self.fail_read:
            raise OSError("read failed")
        return self.comments.get(number)

    def publish_result(self, number, result):
        if self.fail_post:
            raise OSError("post failed")
        self.posts.append((number, result))
        self.comments[number] = result

    def pending(self):
        return []

    def heartbeat(self, heartbeat):
        self.posts.append(heartbeat)


def job(kind="code"):
    return {
        "version": "adapter/1", "id": str(uuid4()), "kind": kind, "target": "phone",
        "privacy": "public", "payload": {"url": "https://example.org"},
        "payload_ref": None, "priority": 1, "idempotency_key": str(uuid4()),
        "deadline": None, "approval": "none", "reply_to": "queue",
        "created": "2026-01-01T00:00:00Z",
    }


@pytest.fixture
def worker(tmp_path):
    bridge = Bridge()
    calls = []
    config = {"state_dir": str(tmp_path), "night_start": "23:00", "night_end": "07:00",
              "coding": {}, "sites": {}}
    worker = NightWorker(config, bridge, telemetry=lambda: {"charging": True, "wifi": True},
                         clock=lambda: datetime(2026, 1, 1, 23, 30),
                         code=lambda payload, config, check: calls.append(payload) or {"patch": "ok"},
                         scrape=lambda url, *, sites, check: calls.append(url) or {"text": "ok"},
                         signer=lambda snapshot: "test-signature", safety=lambda: True)
    return worker, bridge, calls


def test_window_crosses_midnight():
    assert in_window(datetime(2026, 1, 1, 23), "23:00", "07:00")
    assert in_window(datetime(2026, 1, 2, 6, 59), "23:00", "07:00")
    assert not in_window(datetime(2026, 1, 2, 7), "23:00", "07:00")
    with pytest.raises(ValueError):
        in_window(datetime.now(), "23:00", "23:00")


@pytest.mark.parametrize("telemetry", [
    {"charging": False, "wifi": True}, {"charging": True, "wifi": False}, {},
])
def test_only_runs_when_charging_on_wifi(worker, telemetry):
    node, bridge, calls = worker
    node.telemetry = lambda: telemetry
    assert node.process(1, job()) is None
    assert not calls and not bridge.posts


def test_stopped_worker_refuses_new_work(worker):
    node, bridge, calls = worker
    node.stop_event.set()
    assert node.process(1, job()) is None
    assert not calls and not bridge.posts


def test_phone_stop_file_refuses_new_work(worker, tmp_path, monkeypatch):
    node, bridge, calls = worker
    monkeypatch.setattr("phone.node.night_jobs.Path.home", lambda: tmp_path)
    (tmp_path / "STOP-phone-runner").touch()
    assert node.process(1, job()) is None
    assert not calls and not bridge.posts


def test_result_checked_before_execution_and_not_repeated(worker):
    node, bridge, calls = worker
    task = job()
    existing = {"status": "done", "output": {"result": "existing"}}
    bridge.comments[1] = existing
    assert node.process(1, task) == existing
    assert calls == []


def test_uncertain_read_never_runs(worker):
    node, bridge, calls = worker
    bridge.fail_read = True
    with pytest.raises(OSError):
        node.process(1, job())
    assert calls == []


def test_uncertain_post_conflict_is_retained_without_reposting(worker):
    node, bridge, calls = worker
    task = job("scrape")
    bridge.fail_post = True
    with pytest.raises(OSError):
        node.process(1, task)
    assert len(calls) == 1
    bridge.fail_post = False
    bridge.comments[1] = {"status": "done", "output": {"text": "already posted"}}
    with pytest.raises(ResultConflict):
        node.process(1, task)
    record = json.loads((node.state / (task["idempotency_key"] + ".json")).read_text())
    assert record["conflict"] is True
    bridge.comments.clear()
    node.replay_results()
    assert len(calls) == 1 and not bridge.posts


def test_saved_result_replays_after_restart_even_if_not_pending(worker):
    node, bridge, calls = worker
    task = job("scrape")
    bridge.fail_post = True
    with pytest.raises(OSError):
        node.process(1, task)
    bridge.fail_post = False
    restarted = NightWorker(node.config, bridge, telemetry=node.telemetry, clock=node.clock,
                            signer=node.signer, safety=node.safety)
    restarted.tick()
    assert len(calls) == 1
    assert bridge.comments[1] == {"status": "done", "output": {"text": "ok"}}
    restarted.tick()
    assert len(bridge.posts) == 1


def test_replay_accepts_noncanonical_valid_idempotency_key(worker):
    node, bridge, _ = worker
    task = job("scrape")
    task["idempotency_key"] = task["idempotency_key"].upper()
    bridge.fail_post = True
    with pytest.raises(OSError):
        node.process(1, task)
    bridge.fail_post = False
    node.replay_results()
    assert bridge.comments[1]["status"] == "done"


def test_saved_result_reconciles_matching_remote_without_reposting(worker):
    node, bridge, calls = worker
    task = job("scrape")
    bridge.fail_post = True
    with pytest.raises(OSError):
        node.process(1, task)
    bridge.fail_post = False
    bridge.comments[1] = {"status": "done", "output": {"text": "ok"}}
    node.replay_results()
    assert len(calls) == 1 and not bridge.posts
    assert json.loads((node.state / (task["idempotency_key"] + ".json")).read_text())["published"]


def test_remote_conflict_quarantines_saved_result(worker):
    node, bridge, calls = worker
    task = job("scrape")
    bridge.fail_post = True
    with pytest.raises(OSError):
        node.process(1, task)
    bridge.result = lambda _: (_ for _ in ()).throw(BridgeConflict("conflicting"))
    node.replay_results()
    record = json.loads((node.state / (task["idempotency_key"] + ".json")).read_text())
    assert record["conflict"] is True
    assert node.last_error == "result_conflict"
    assert len(calls) == 1


def test_interrupted_job_is_reported_without_retry(worker):
    node, bridge, calls = worker
    task = job()
    bridge.fail_post = True
    node.code = lambda *_: (_ for _ in ()).throw(RuntimeError())
    with pytest.raises(OSError):
        node.process(1, task)
    path = node.state / (task["idempotency_key"] + ".json")
    record = json.loads(path.read_text())
    record["status"] = "running"
    path.write_text(json.dumps(record))
    bridge.fail_post = False
    result = node.process(1, task)
    assert result == {"status": "uncertain", "error": "job_interrupted"}
    assert calls == []


def test_tick_reconciles_without_starting_work_when_unplugged(worker):
    node, bridge, calls = worker
    task = job()
    bridge.fail_post = True
    with pytest.raises(OSError):
        node.process(1, task)
    bridge.fail_post = False
    node.telemetry = lambda: {"charging": False, "wifi": True}
    bridge.pending = lambda: [(1, task)]
    node.tick()
    assert len(calls) == 1
    assert bridge.posts[0][1]["status"] == "done"


def test_tick_keeps_other_jobs_moving_after_an_error(worker):
    node, bridge, calls = worker
    first, second = job(), job("scrape")
    bridge.pending = lambda: [(1, first), (2, second)]
    old_result = bridge.result
    bridge.result = lambda number: (_ for _ in ()).throw(OSError()) if number == 1 else old_result(number)
    node.tick()
    assert len(calls) == 1
    assert bridge.posts[0][0] == 2


def test_failure_reported_with_safe_scrape_handoff(worker):
    node, bridge, calls = worker
    node.scrape = lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("private"))
    result = node.process(1, job("scrape"))
    assert result == {"status": "failed", "error": "job_failed", "retry_safe": True}
    assert bridge.posts == [(1, result)]
    assert node.last_error == "job_failed"


def test_non_json_result_is_reported_as_failure(worker):
    node, bridge, calls = worker
    node.scrape = lambda *args, **kwargs: {"value": float("nan")}
    result = node.process(1, job("scrape"))
    assert result["status"] == "failed"
    assert bridge.posts == [(1, result)]


def test_scheduler_credentials_are_loaded_only_from_private_file(tmp_path, monkeypatch):
    path = tmp_path / "environment.json"
    path.write_text(json.dumps({"TEST_BRIDGE": "example", "TEST_HEARTBEAT": "example"}))
    path.chmod(0o600)
    monkeypatch.delenv("TEST_BRIDGE", raising=False)
    monkeypatch.delenv("TEST_HEARTBEAT", raising=False)
    config = {"environment_file": str(path), "heartbeat_key_env": "TEST_HEARTBEAT",
              "bridge": {"token_env": "TEST_BRIDGE"}}
    load_environment(config, required=True)
    assert os.environ["TEST_BRIDGE"] == "example"
    path.chmod(0o644)
    with pytest.raises(ValueError):
        load_environment(config, required=True)


def test_scraper_subprocess_stops_on_condition_loss(tmp_path, monkeypatch):
    killed = []

    class Process:
        pid = 123456789

        def wait(self, timeout=None):
            if timeout is not None:
                raise subprocess.TimeoutExpired("scrape", timeout)
            return -9

        def poll(self):
            return None

    monkeypatch.setattr("phone.node.night_jobs.subprocess.Popen", lambda *a, **k: Process())
    monkeypatch.setattr("phone.node.night_jobs.os.killpg", lambda pid, sig: killed.append(pid))
    readings = iter([True, True, False])
    with pytest.raises(TimeoutError):
        run_scrape("https://example.org", {}, tmp_path, lambda: next(readings), timeout=30)
    assert killed == [Process.pid]


def test_scraper_subprocess_stops_on_deadline(tmp_path, monkeypatch):
    killed = []

    class Process:
        pid = 123456789

        def wait(self, timeout=None):
            if timeout is not None:
                raise subprocess.TimeoutExpired("scrape", timeout)
            return -9

        def poll(self):
            return None

    monkeypatch.setattr("phone.node.night_jobs.subprocess.Popen", lambda *a, **k: Process())
    monkeypatch.setattr("phone.node.night_jobs.os.killpg", lambda pid, sig: killed.append(pid))
    clock = iter([0, 0, 0, 31])
    monkeypatch.setattr("phone.node.night_jobs.time.monotonic", lambda: next(clock))
    with pytest.raises(TimeoutError):
        run_scrape("https://example.org", {}, tmp_path, lambda: True, timeout=30)
    assert killed == [Process.pid]


def test_scraper_subprocess_reads_bounded_result(tmp_path, monkeypatch):
    class Process:
        pid = 123456789

        def wait(self, timeout=None):
            return 0

        def poll(self):
            return 0

    def popen(*args, **kwargs):
        kwargs["stdout"].write(b'{"text":"ok"}')
        return Process()

    monkeypatch.setattr("phone.node.night_jobs.subprocess.Popen", popen)
    assert run_scrape("https://example.org", {}, tmp_path, lambda: True) == {"text": "ok"}


def test_heartbeat_is_monotonic_and_has_required_fields(worker):
    node, bridge, _ = worker
    node.heartbeat()
    node.heartbeat()
    assert [entry["sequence"] for entry in bridge.posts] == [1, 2]
    assert bridge.posts[1]["charging"] and bridge.posts[1]["wifi"]


def test_heartbeat_replays_identical_signed_snapshot_after_restart(worker):
    node, bridge, _ = worker
    attempted = []

    def offline(snapshot):
        attempted.append(snapshot)
        raise OSError("offline")

    bridge.heartbeat = offline
    with pytest.raises(OSError):
        node.heartbeat()
    saved = json.loads((node.state / "heartbeat.json").read_text())
    assert saved["pending"] == attempted[0]
    restarted = NightWorker(node.config, bridge, telemetry=lambda: {"charging": False, "wifi": False},
                            clock=node.clock, signer=node.signer, safety=node.safety)
    bridge.heartbeat = lambda snapshot: attempted.append(snapshot)
    restarted.heartbeat()
    assert attempted[1] == attempted[0]
    restarted.heartbeat()
    assert attempted[2]["sequence"] == 2
    assert attempted[2]["charging"] is False


def test_installs_android_charging_wifi_schedule(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr("phone.node.night_jobs.subprocess.run",
                        lambda args, **kwargs: calls.append((args, kwargs)))
    install(tmp_path / "config.json", {"state_dir": str(tmp_path)})
    command = calls[0][0]
    assert "--charging" in command and "unmetered" in command and "--persisted" in command
    assert (tmp_path / "night-gate.sh").stat().st_mode & 0o777 == 0o700
