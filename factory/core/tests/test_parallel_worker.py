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
        _ledger = app.ledger

        def assign_issue(self, number):
            calls.append(("assign", number))
            return {"status": "assigned"}

        def reconcile_job(self, job, review_helper=None):
            calls.append(("reconcile", job["number"]))
            return {"status": "waiting"}

    app.github_lane = FakeGitHub()
    app.pipeline.run = lambda _: pytest.fail("local pipeline was called")
    app.queue.enqueue({"id": "i", "number": 7, "origin": "github",
                       "text": "Target: owner/repo\nFiles: src/a.py\nAcceptance test: pytest"})
    assert app.drain_once()["status"] == "waiting"
    assert calls == [("assign", 7), ("reconcile", 7)]
    assert app.queue.pop()["id"] == "i"


def test_phone_text_result_is_available_to_panel(config):
    app = FactoryApp(config)
    class Phone:
        def submit(self, job):
            return {"queued": True, "issue_number": 1}

        def poll_result(self, job, number):
            return {"status": "text", "reply": "reply"}

        def complete(self, job_id, confirmed=False):
            return confirmed

    app.phone_bridge = Phone()
    key = str(uuid4())
    task = {"idempotency_key": key, "privacy": "public", "payload_ref": None,
            "kind": "chat", "payload": {"text": "hello", "target": "qwen"}}
    app.submit(task)
    assert app.drain_once() == {"id": key, "status": "done", "reply": "reply"}
    assert app.result(key)["reply"] == "reply"
    assert app.depth() == 0


def test_panel_adapter_drives_factory_phone_queue(config, tmp_path):
    from panel.adapters.factory import FactoryAdapter
    from panel.ledger import Ledger
    from panel.tests.test_panel import job

    app = FactoryApp(config)

    class Phone:
        def submit(self, job):
            return {"queued": True, "issue_number": 1}

        def poll_result(self, job, number):
            return {"status": "text", "reply": "reply"}

        def complete(self, job_id, confirmed=False):
            return confirmed

    app.phone_bridge = Phone()
    adapter = FactoryAdapter("factory", Ledger(tmp_path / "panel-ledger"), client=app)
    task = job(kind="chat", payload={"text": "hello", "target": "qwen"})
    assert adapter.run(task)["status"] == "queued"
    assert app.depth() == 1
    assert app.drain_once()["status"] == "done"
    result = adapter.run(task)
    assert result["status"] == "done"
    assert result["output"]["result"]["reply"] == "reply"
    assert app.depth() == 0


def test_phone_pr_reconciles_through_shared_proof_gate(config):
    config["github_lane"]["repo"] = "owner/project"
    app = FactoryApp(config)
    class Phone:
        def submit(self, job):
            return {"queued": True, "issue_number": 3}

        def poll_result(self, job, number):
            return {"status": "code", "number": 4,
                    "url": "https://github.com/owner/project/pull/4"}

        def complete(self, job_id, confirmed=False):
            return confirmed

    class GitHub:
        def reconcile_phone_pr(self, job, pr_number, issue_number, review_helper=None):
            assert (pr_number, issue_number) == (4, 3)
            return {"status": "blocked"}

    app.phone_bridge = Phone()
    app.github_lane = GitHub()
    app.queue.enqueue({"id": "p", "target": "qwen", "text": "task",
                       "privacy": "public", "kind": "code",
                       "code_target": "owner/project", "files": ["safe.py"]})
    result = app.drain_once()
    assert result["phase"] == "blocked"
    assert result["pull_request"].endswith("/4")
    assert app.depth() == 1


@pytest.mark.parametrize("review,done", [
    ("requested", False),
    ("waiting", False),
    ("reviewed_fail", False),
    ("reviewed_pass", True),
    ("owner_notified", True),
])
def test_phone_pr_waits_for_review_or_owner_handoff(config, review, done):
    config["github_lane"]["repo"] = "owner/project"
    app = FactoryApp(config)

    class Phone:
        def submit(self, job):
            return {"queued": True, "issue_number": 3}

        def poll_result(self, job, number):
            return {"status": "code", "number": 4,
                    "url": "https://github.com/owner/project/pull/4"}

        def complete(self, job_id, confirmed=False):
            return confirmed

    class GitHub:
        def reconcile_phone_pr(self, *args, **kwargs):
            return {"status": "proof-green", "head": "head", "review": {"status": review}}

    app.phone_bridge = Phone()
    app.github_lane = GitHub()
    app.queue.enqueue({"id": "p", "target": "qwen", "text": "task",
                       "privacy": "public", "kind": "code",
                       "code_target": "owner/project", "files": ["safe.py"]})
    result = app.drain_once()
    assert result["status"] == ("done" if done else "waiting")
    assert result["review"] == review
    assert app.depth() == (0 if done else 1)
