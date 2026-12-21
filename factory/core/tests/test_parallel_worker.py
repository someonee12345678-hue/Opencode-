import threading
from uuid import uuid4

import pytest
from factory.server import FactoryApp


def test_slow_lane_does_not_block_another_lane(config):
    config["workers"] = {"max_workers": 2, "lane_caps": {"github": 2, "local": 1}}
    app = FactoryApp(config)
    started = threading.Event()
    release = threading.Event()
    complete = threading.Event()

    def run(job):
        if job["id"] == "slow":
            started.set()
            release.wait(5)
        else:
            complete.set()

    app._run_job = run
    app.queue.enqueue({"id": "slow", "origin": "github"})
    app.queue.enqueue({"id": "same-lane", "origin": "github"})
    app.queue.enqueue({"id": "local", "target": "generic"})
    worker = app.start_worker(interval=0.01)
    try:
        assert started.wait(2)
        assert complete.wait(2)
        assert app.queue.depth() == 1
    finally:
        app._stop.set()
        release.set()
        worker.join(timeout=3)
    assert not worker.is_alive()


def test_failed_job_is_requeued_without_exception_details(config):
    app = FactoryApp(config)
    app.queue.enqueue({"id": "bad", "target": "generic"})
    job = app._claim()

    def fail(_):
        raise ValueError("private data")

    app._run_job = fail
    app._execute_claimed(job, 0.01)
    assert app.queue.pop()["id"] == "bad"
    assert "private data" not in repr(app.ledger.entries("bad"))


def test_panel_client_uses_one_queue_and_rejects_replay_conflicts(config):
    app = FactoryApp(config)
    key = str(uuid4())
    task = {
        "idempotency_key": key, "privacy": "public", "payload_ref": None,
        "kind": "code", "payload": {"text": "make a change"},
    }
    ticket = app.submit(task)
    assert app.submit(task) == ticket
    assert app.depth() == 1
    assert app.result(key) is None
    changed = dict(task, payload={"text": "different"})
    with pytest.raises(ValueError):
        app.submit(changed)
    with pytest.raises(ValueError):
        app.submit(dict(task, privacy="micah"))
    assert app.drain_once()["status"] == "waiting"
    assert app.result(key)["status"] == "waiting"


def test_phone_handoff_requeues_and_never_uses_local_pipeline(config):
    config["phone_bridge"] = {}
    app = FactoryApp(config)

    class FakePhone:
        def submit(self, job):
            return {"queued": False, "reason": "busy"}

    app.phone_bridge = FakePhone()
    app.pipeline.run = lambda _: pytest.fail("local pipeline was called")
    app.queue.enqueue({"id": "p", "target": "qwen", "text": "task", "privacy": "public"})
    assert app.drain_once()["reason"] == "busy"
    assert app.queue.pop()["id"] == "p"


def test_phone_code_refuses_protected_or_unsafe_paths(config):
    config["phone_bridge"] = {}
    config["github_lane"]["repo"] = "owner/repo"
    app = FactoryApp(config)
    app.phone_bridge = type("Phone", (), {
        "submit": lambda *_: pytest.fail("unsafe phone handoff")
    })()
    for path in ("infra/file", "../file", "safe/../infra/file", "/tmp/file"):
        app.queue.enqueue({"id": path, "target": "qwen", "kind": "code",
                           "files": [path], "text": "task", "privacy": "public",
                           "code_target": "owner/repo"})
        assert app.drain_once()["reason"] == "phone code paths require owner review"
        assert app.queue.pop()["id"] == path


def test_github_handoff_assigns_and_reconciles(config, monkeypatch):
    monkeypatch.setenv("FACTORY_GITHUB_TOKEN", "example")
    config["phone_bridge"] = {}
    app = FactoryApp(config)
    calls = []

    class FakeGitHub:
        def assign_issue(self, number):
            calls.append(("assign", number))
            return {"status": "assigned"}

        def reconcile_job(self, job, review_helper=None):
            calls.append(("reconcile", job["number"]))
            return {"status": "waiting"}

    app.github_lane = FakeGitHub()
    app.pipeline.run = lambda _: pytest.fail("local pipeline was called")
    app.queue.enqueue({"id": "i", "number": 7, "origin": "github", "text": "task"})
    assert app.drain_once()["status"] == "waiting"
    assert calls == [("assign", 7), ("reconcile", 7)]
    assert app.queue.pop()["id"] == "i"
