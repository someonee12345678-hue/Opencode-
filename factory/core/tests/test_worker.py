"""The worker loop drains the queue and publishes through the gate."""

import json
import os

from factory.server import FactoryApp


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
