"""The worker loop drains the queue and publishes through the gate."""

import json
import multiprocessing
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from factory.control import SQLiteJobControls
from factory.queue import JobQueue
from factory.server import FactoryApp


def test_server_import_when_controls_lack_posix_file_locking():
    code = """
import builtins
original_import = builtins.__import__
def guarded_import(name, *args, **kwargs):
    if name == 'fcntl' and args[0].get('__name__') == 'factory.control':
        raise ImportError('not available')
    return original_import(name, *args, **kwargs)
builtins.__import__ = guarded_import
from factory.server import FactoryApp
from factory.control import JobControls, SQLiteJobControls
assert JobControls().status('job') is None
try:
    SQLiteJobControls('unused')
except RuntimeError as error:
    assert 'POSIX file locking' in str(error)
else:
    raise AssertionError('unsupported platform was not rejected')
"""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
    subprocess.run([sys.executable, "-c", code], env=env, check=True)


def _crash_controlled_worker(config, queue_path, db_path, entered):
    os.environ["FACTORY_CONTROL_DB"] = db_path
    app = FactoryApp(config)
    queue = JobQueue(path=queue_path, backend="sqlite")
    lease = queue.claim(1)

    def run(_):
        entered.send(lease["lease_until"])
        entered.close()
        time.sleep(30)

    app.pipeline.run = run
    app._run_job(lease["job"])


def test_lease_retry_recovers_controls_after_worker_death(tmp_path, config, monkeypatch):
    queue_path = str(tmp_path / "queue.sqlite3")
    db_path = str(tmp_path / "controls.sqlite3")
    queue = JobQueue(path=queue_path, backend="sqlite")
    queue.enqueue({"id": "recover", "text": "build", "target": "generic"})
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    worker = context.Process(target=_crash_controlled_worker,
                             args=(config, queue_path, db_path, sender))
    worker.start()
    sender.close()
    try:
        assert receiver.poll(10)
        lease_until = receiver.recv()
        controls = SQLiteJobControls(db_path)
        with pytest.raises(ValueError, match="already running"):
            controls.start("recover")
        assert controls.control("recover", "pause")[1] is None
        assert controls.control("recover", "steer", "retry direction")[1] is None
        controls.finish("recover")
        assert controls.status("recover") == {"paused": True}
    finally:
        receiver.close()
        if worker.is_alive():
            worker.terminate()
        worker.join(10)
    assert not worker.is_alive()
    time.sleep(max(0, lease_until - time.time()) + 0.05)
    replacement = queue.claim(10)
    assert replacement["job"]["id"] == "recover"
    monkeypatch.setenv("FACTORY_CONTROL_DB", db_path)
    app = FactoryApp(config)
    assert app.controls.status("recover") == {"paused": True}
    assert controls.control("recover", "resume")[1] is None
    observed = []

    def run(job):
        observed.append(app._checkpoint(job["id"], 1))
        return {"id": job["id"], "status": "failed"}

    monkeypatch.setattr(app.pipeline, "run", run)
    result = app._run_job(replacement["job"])
    assert observed == ["retry direction"]
    assert app.controls.status("recover") is None
    assert queue.complete("recover", replacement["lease_token"], result)


def test_worker_drains_queue_and_publishes(
    tmp_path,
    config,
    monkeypatch,
):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.json").write_text(
        json.dumps(config)
    )
    app = FactoryApp(config)
    app.webhook(
        {
            "X-Factory-Signature": "test-secret",
            "X-Event-Id": "w1",
        },
        json.dumps(
            {"text": "build a quote checker"}
        ).encode(),
    )
    assert app.queue.depth() == 1
    result = app.drain_once()
    assert result["status"] == "packaged"
    assert app.queue.depth() == 0
    assert (
        result["published"]["rule"]
        == "no bot may publish unless the rules pass"
    )
    assert (
        tmp_path / "artifacts" / "w1" / "code.py"
    ).exists()


def test_pipeline_controls_are_removed_after_exception(tmp_path, config, monkeypatch):
    monkeypatch.setenv("FACTORY_CONTROL_DB", str(tmp_path / "controls.sqlite3"))
    app = FactoryApp(config)

    def fail(job):
        assert app.controls.status(job["id"]) == {"paused": False}
        raise RuntimeError("failed")

    monkeypatch.setattr(app.pipeline, "run", fail)
    app.queue.enqueue({"id": "local", "text": "build", "target": "generic"})
    with pytest.raises(RuntimeError):
        app.drain_once()
    assert app.controls.status("local") is None


def test_failed_job_is_never_published(
    tmp_path,
    config,
    monkeypatch,
):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.json").write_text(
        json.dumps(config)
    )
    app = FactoryApp(config)

    class AlwaysFails:
        def complete(self, prompt):
            return (
                "```python\n"
                "def solved():\n"
                "    raise RuntimeError('boom')\n"
                "```\n"
            )

    app.pipeline._chatbot = AlwaysFails()
    app.webhook(
        {
            "X-Factory-Signature": "test-secret",
            "X-Event-Id": "w2",
        },
        json.dumps({"text": "impossible"}).encode(),
    )
    result = app.drain_once()
    assert result["status"] == "failed"
    assert "published" not in result
    assert any(
        state == "publish-refused"
        for state in app.ledger.states("w2")
    )


def test_watcher_scan_enters_the_same_queue(
    tmp_path,
    config,
    monkeypatch,
):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.json").write_text(
        json.dumps(config)
    )
    app = FactoryApp(config)
    inbox = config["watcher"]["inbox"]
    os.makedirs(inbox, exist_ok=True)
    with open(
        os.path.join(inbox, "j1.json"),
        "w",
    ) as handle:
        json.dump(
            {"id": "j1", "text": "from the folder"},
            handle,
        )
    app.poll_watcher_once()
    assert app.queue.depth() == 1


def test_missing_github_token_warns_once_and_local_jobs_still_run(
    tmp_path, config, monkeypatch, capsys,
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("FACTORY_GITHUB_TOKEN", raising=False)
    config["github_lane"].update(enabled=True, repo="owner/repo")
    app = FactoryApp(config)
    assert app.poll_github_once() == 0
    assert app.poll_github_once() == 0
    assert capsys.readouterr().out.count("GitHub lane waiting for token") == 1
    app.queue.enqueue({"id": "local", "text": "build", "target": "generic"})
    assert app.drain_once()["status"] == "packaged"


def test_github_poll_uses_only_configured_environment_token(
    tmp_path, config, monkeypatch,
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("FACTORY_GITHUB_TOKEN", "example")
    config["github_lane"].update(enabled=True, repo="owner/repo")
    app = FactoryApp(config)
    calls = []

    def run(args, **kwargs):
        calls.append(kwargs["env"]["GH_TOKEN"])
        return type("Response", (), {
            "returncode": 0,
            "stdout": '[{"number": 1, "title": "t", "body": "b"}]',
            "stderr": "",
        })()

    monkeypatch.setattr("subprocess.run", run)
    assert app.poll_github_once() == 1
    assert app.queue.pop()["id"] == "issue-1"
    assert calls == ["example"]


def test_unwired_jobs_wait_without_running_mock_pipeline(tmp_path, config, monkeypatch):
    monkeypatch.chdir(tmp_path)
    app = FactoryApp(config)
    app.queue.enqueue({"id": "issue-1", "text": "build", "origin": "github"})
    app.queue.enqueue({"id": "phone-1", "text": "build", "target": "qwen"})
    app.queue.enqueue({"id": "local", "text": "build", "target": "generic"})
    assert app.drain_once()["status"] == "waiting"
    assert app.drain_once()["status"] == "waiting"
    assert app.drain_once()["status"] == "packaged"
    assert app.queue.depth() == 2
