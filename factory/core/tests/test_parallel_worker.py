import threading
import time
from uuid import uuid4

import pytest
from factory.server import FactoryApp


@pytest.mark.parametrize("backend", ["file", "sqlite"])
def test_restart_preserves_panel_results_and_submission_identity(config, tmp_path, backend):
    config["storage"]["queue"] = str(tmp_path / "jobs")
    config["storage"]["backend"] = backend
    app = FactoryApp(config)
    key = str(uuid4())
    task = {"idempotency_key": key, "privacy": "public", "payload_ref": None,
            "kind": "chat", "payload": {"text": "hello", "target": "qwen"}}
    app.submit(task)
    app._run_job = lambda job: {"id": job["id"], "status": "done", "reply": "ok"}
    assert app.drain_once()["status"] == "done"
    app.ledger.record(key, "test", "persisted")
    restarted = FactoryApp(config)
    restarted.submit(task)
    assert restarted.result(key)["reply"] == "ok"
    assert restarted.ledger.entries(key)[0]["detail"] == "persisted"
    with pytest.raises(ValueError):
        restarted.submit({**task, "payload": {"text": "different", "target": "qwen"}})


def test_waiting_job_state_is_persisted_for_retry(config):
    app = FactoryApp(config)
    app.phone_bridge = None
    key = str(uuid4())
    task = {"idempotency_key": key, "privacy": "public", "payload_ref": None,
            "kind": "chat", "payload": {"text": "hello", "target": "qwen"}}
    app.submit(task)
    assert app.drain_once()["status"] == "waiting"
    restarted = FactoryApp(config)
    row = restarted.queue.get(key)
    assert row["state"] == "queued"
    assert row["job"]["_retry_after"] > time.time()
    assert restarted.result(key)["status"] == "waiting"
    assert restarted._claim() is None


def test_shared_workers_respect_lane_caps_and_renew_leases(config):
    config["workers"] = {"max_workers": 2, "lease_seconds": 0.15}
    first = FactoryApp(config)
    second = FactoryApp(config)
    first.queue.enqueue({"id": "local-1", "target": "generic"})
    first.queue.enqueue({"id": "local-2", "target": "generic"})
    first.queue.enqueue({"id": "other", "target": "github"})
    claim = first._claim()
    started, release = threading.Event(), threading.Event()

    def run(job):
        started.set()
        assert release.wait(3)
        return {"id": job["id"], "status": "done"}

    first._run_job = run
    worker = threading.Thread(target=first._execute_claimed, args=(claim, 0.01))
    worker.start()
    try:
        assert started.wait(2)
        time.sleep(0.35)
        other = second._claim()
        assert other["job"]["id"] == "other"
        second._run_job = lambda job: {"id": job["id"], "status": "done"}
        second._execute_claimed(other, 0.01)
        assert second._claim() is None
    finally:
        release.set()
        worker.join(3)
    assert not worker.is_alive()
    assert first.queue.get("local-1")["state"] == "completed"
    last = second._claim()
    assert last["job"]["id"] == "local-2"
    second._execute_claimed(last, 0.01)


def test_factory_pollers_are_isolated_restartable_and_joined(config):
    app = FactoryApp(config)
    poll_started, release_poll, claimed = threading.Event(), threading.Event(), threading.Event()
    app.poll_watcher_once = lambda: (poll_started.set(), release_poll.wait(3))
    app._run_job = lambda job: claimed.set() or {
        "id": job["id"], "status": "done",
    }
    worker = app.start_worker(interval=0.01)
    threads = app.worker_threads
    try:
        assert poll_started.wait(2)
        assert app.start_worker(interval=0.01) is worker
        assert all(app.worker_threads[name] is thread for name, thread in threads.items())
        app.queue.enqueue({"id": "poll-independent", "target": "generic"})
        assert claimed.wait(2)
    finally:
        release_poll.set()
        assert app.stop_worker(timeout=3)
    assert all(not thread.is_alive() for thread in app.worker_threads.values())


def test_lost_lease_cannot_complete_or_requeue(config, monkeypatch):
    config["workers"] = {"lease_seconds": 0.12}
    app = FactoryApp(config)
    app.queue.enqueue({"id": "lost", "target": "generic"})
    claim = app._claim()
    started, release = threading.Event(), threading.Event()

    def run(job):
        started.set()
        assert release.wait(3)
        return {"id": job["id"], "status": "done"}

    app._run_job = run
    worker = threading.Thread(target=app._execute_claimed, args=(claim, 0.01))
    worker.start()
    try:
        assert started.wait(2)
        monkeypatch.setattr(app.queue, "renew", lambda *_: False)
        time.sleep(0.2)
    finally:
        release.set()
        worker.join(3)
    assert not worker.is_alive()
    assert app.queue.get("lost")["state"] == "queued"
    assert app.queue.get("lost")["result"] is None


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
