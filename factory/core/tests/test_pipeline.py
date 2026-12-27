"""Pipeline: success, failure, retry handling — including the self-repair
scenario where the first failing attempt updates the fingerprint record and
the retry consults it.
"""

import json

import pytest

from factory.adapters.chatbot import MockChatbot
from factory.adapters.sandbox import Sandbox


def test_success_reaches_packaged_artifact(pipeline):
    result = pipeline.run(
        {"id": "ok1", "text": "build a quote checker"}
    )
    assert result["status"] == "packaged"
    assert "code.py" in result["artifact"]
    assert result["artifact"]["code.py"].startswith("def solved")
    assert result["proof"]["ok"] is True
    assert result["rollback_plan"]["restore"] == (
        "reinstall previous artifact"
    )


def test_failure_terminates_cleanly_at_retry_cap(pipeline):
    """A job that always fails ends cleanly at the cap — never hangs."""

    class AlwaysFails:
        def complete(self, prompt):
            return (
                "```python\n"
                "def solved():\n"
                "    raise RuntimeError('boom')\n"
                "```\n"
            )

    pipeline._chatbot = AlwaysFails()
    result = pipeline.run(
        {"id": "bad1", "text": "impossible job"}
    )
    assert result["status"] == "failed"
    assert result["reason"] == "retry cap"
    assert result["clean"] is True


def test_self_repair_fingerprint_updated_then_consulted(pipeline):
    """First attempt fails -> fingerprint recorded -> retry consults it."""
    class CapturingChatbot(MockChatbot):
        def __init__(self):
            self.prompts = []

        def complete(self, prompt):
            self.prompts.append(prompt)
            return super().complete(prompt)

    pipeline._chatbot = CapturingChatbot()
    result = pipeline.run(
        {"id": "fix1", "text": "fix the flaky parser"}
    )
    assert result["status"] == "packaged"
    assert any(
        "Previous failure fingerprint:" in prompt
        for prompt in pipeline._chatbot.prompts
    )

    with open(pipeline._fingerprints._path) as handle:
        stored = json.load(handle)
    assert len(stored) == 1
    (fingerprint, entry), = stored.items()
    assert "boom" in entry["error"]

    states = pipeline._ledger.states("fix1")
    assert "attempt-failed" in " ".join(states)
    assert any(
        state.startswith("proof-green")
        for state in states
    )


def test_unverified_change_never_reaches_artifact(pipeline):
    """Gate enforcement: proof-red jobs cannot be packaged."""

    class AlwaysFails:
        def complete(self, prompt):
            return (
                "```python\n"
                "def solved():\n"
                "    raise RuntimeError('boom')\n"
                "```\n"
            )

    pipeline._chatbot = AlwaysFails()
    result = pipeline.run(
        {"id": "nv1", "text": "unverified work"}
    )
    assert result["status"] == "failed"
    assert "artifact" not in result


def test_budget_termination_is_clean(pipeline):
    """A job exceeding its time budget terminates cleanly, never hangs."""
    import time as _time

    pipeline._max_seconds = 0
    started = _time.time()
    result = pipeline.run(
        {"id": "slow1", "text": "any job"}
    )
    elapsed = _time.time() - started
    assert result["status"] == "failed"
    assert result["reason"] == "time budget"
    assert result["clean"] is True
    assert elapsed < 2.0


def test_steps_stop_and_repair_before_next_step(pipeline):
    class Bot:
        def __init__(self):
            self.prompts = []

        def complete(self, prompt):
            self.prompts.append(prompt)
            if prompt.startswith("Plan"):
                return "plan"
            if prompt.startswith("Fix this"):
                return "fix"
            if "Step 1:" in prompt and "fingerprint" not in prompt:
                return "def solved():\n    raise ValueError('bad')"
            return "def solved():\n    return 42"

    bot = Bot()
    pipeline._chatbot = bot
    result = pipeline.run({"id": "steps", "text": "job", "steps": ["one", "two"]})
    assert result["status"] == "packaged"
    assert len(result["proof"]["steps"]) == 2
    step_prompts = [p for p in bot.prompts if "Step " in p]
    assert ["Step 1:" in p for p in step_prompts] == [True, True, False]
    assert "fingerprint" in step_prompts[1]
    assert "Current verified code:" in step_prompts[2]


def test_step_checks_fail_closed_in_mock_mode(pipeline):
    pipeline._step_checks = [["python", "-c", "raise SystemExit(1)"]]
    result = pipeline.run({"id": "mock-check", "text": "job", "steps": ["one", "two"]})
    assert result["status"] == "stalled"
    assert result["reason"] == "sandbox-unavailable: no Docker lane"
    assert "artifact" not in result
    assert not any(state.startswith("proof-green") for state in pipeline._ledger.states("mock-check"))


def test_checkpoint_steering_and_timeout(pipeline):
    notes = iter(["adjust first", "adjust second"])
    pipeline._checkpoint = lambda job_id, remaining: next(notes)
    class Bot:
        def __init__(self):
            self.prompts = []
        def complete(self, prompt):
            self.prompts.append(prompt)
            return "def solved():\n    return 1"
    bot = Bot()
    pipeline._chatbot = bot
    result = pipeline.run({"id": "steer", "text": "job", "steps": ["one", "two"]})
    assert result["status"] == "packaged"
    assert any("adjust first" in p for p in bot.prompts)
    assert any("adjust second" in p for p in bot.prompts)
    assert "adjust" not in " ".join(pipeline._ledger.states("steer"))

    def timed_out(job_id, remaining):
        raise TimeoutError()
    pipeline._checkpoint = timed_out
    result = pipeline.run({"id": "pause", "text": "job"})
    assert result["reason"] == "time budget"


def test_non_linux_candidate_never_packaged(pipeline):
    for platform in ("windows", "macos", "unknown"):
        result = pipeline.run({"id": platform, "text": "job", "os": platform})
        assert result["status"] == "failed"
        assert "artifact" not in result


@pytest.mark.parametrize("platform", ["windows", "macos"])
def test_hosted_runtime_success_is_package_eligible(pipeline, monkeypatch, platform):
    from factory import pipeline as pipeline_module
    calls = []

    def dispatch(config, job_id, code, platform, checks, deadline):
        calls.append((job_id, code, platform, checks))
        return {"runtime_ok": True, "reason": "runtime checks passed", "run_id": 123}

    monkeypatch.setattr(pipeline_module, "dispatch_platform_check", dispatch)
    monkeypatch.setattr(pipeline._sandbox, "run_checks", lambda *a, **k: {"ok": True})
    result = pipeline.run({"id": "job", "text": "job", "os": platform})
    assert result["status"] == "packaged"
    assert result["proof"]["ok"]
    assert calls[0][0] == "job" and "def solved" in calls[0][1]
    assert calls[0][2] == platform


@pytest.mark.parametrize("platform", ["windows", "macos"])
def test_hosted_runtime_failure_never_packages(pipeline, monkeypatch, platform):
    from factory import pipeline as pipeline_module
    monkeypatch.setattr(
        pipeline_module, "dispatch_platform_check",
        lambda *args: {"runtime_ok": False, "reason": "hosted runtime check failed"},
    )
    result = pipeline.run({"id": "job", "text": "job", "os": platform})
    assert result["status"] == "failed"
    assert "artifact" not in result


def test_hosted_check_failure_retries_before_packaging(pipeline, monkeypatch):
    from factory import pipeline as pipeline_module
    outcomes = iter([
        {"runtime_ok": False, "check_failed": True, "reason": "hosted step check failed",
         "run_id": 12, "artifact_id": 34},
        {"runtime_ok": True, "reason": "runtime checks passed",
         "run_id": 13, "artifact_id": 35},
    ])
    monkeypatch.setattr(
        pipeline_module, "dispatch_platform_check", lambda *args: next(outcomes),
    )
    result = pipeline.run({"id": "remote-retry", "text": "job", "os": "windows"})
    assert result["status"] == "packaged"
    assert result["proof"]["steps"][0]["checks"]["platform_check"]["run_id"] == 13
    assert "platform-check-failed" in pipeline._ledger.states("remote-retry")


def test_docker_unavailable_reason_is_recorded_on_job(pipeline, monkeypatch):
    pipeline._sandbox = Sandbox(True, 5, 128, ["allowed.example"])
    monkeypatch.setattr("factory.adapters.sandbox.shutil.which", lambda _: None)
    result = pipeline.run({"id": "network-job", "text": "build"})
    assert result["status"] == "stalled"
    assert result["reason"] == "sandbox-unavailable: no Docker lane"
    entries = [
        entry for entry in pipeline._ledger.entries("network-job")
        if entry["state"] == "sandbox-unavailable"
    ]
    assert len(entries) == 1
    assert "no Docker lane" in entries[0]["detail"]
    assert "local-docker:" in entries[0]["detail"]
    assert "ubuntu:" in entries[0]["detail"]


def test_no_local_docker_goes_to_hosted_ubuntu_lane(pipeline, monkeypatch):
    from factory import pipeline as pipeline_module

    seen = []

    def dispatch(config, job_id, code, platform, checks, deadline):
        seen.append((job_id, platform, checks))
        return {"runtime_ok": True, "reason": "runtime checks passed",
                "run_id": 777, "artifact_id": 888}

    monkeypatch.setattr(pipeline._sandbox, "docker_ready",
                        lambda: (False, "docker daemon unavailable"))
    monkeypatch.setattr(pipeline_module, "dispatch_platform_check", dispatch)
    pipeline._step_checks = [["python", "-c", "pass"]]
    result = pipeline.run({"id": "docker-lane", "text": "job"})
    assert result["status"] == "packaged"
    assert seen == [("docker-lane", "ubuntu", [["python", "-c", "pass"]])]
    assert result["proof"]["checks"]["lane"] == "ubuntu"
    assert result["proof"]["checks"]["run_id"] == 777
    assert any(
        entry["state"] == "sandbox-lane" and "lane=ubuntu run_id=777" in entry["detail"]
        for entry in pipeline._ledger.entries("docker-lane")
    )


def test_hosted_lane_down_records_reasons_and_never_runs_on_host(pipeline, monkeypatch):
    from factory import pipeline as pipeline_module

    monkeypatch.setattr(pipeline._sandbox, "docker_ready",
                        lambda: (False, "docker image not pinned"))
    monkeypatch.setattr(
        pipeline._sandbox, "run_checks",
        lambda *a, **k: pytest.fail("candidate ran on the host"),
    )
    monkeypatch.setattr(
        pipeline_module, "dispatch_platform_check",
        lambda *args: {"runtime_ok": False, "reason": "hosted checks not configured"},
    )
    pipeline._step_checks = [["python", "-c", "pass"]]
    result = pipeline.run({"id": "no-lane", "text": "job"})
    assert result["status"] == "stalled"
    assert result["reason"] == "sandbox-unavailable: no Docker lane"
    assert "artifact" not in result
    entries = [
        entry for entry in pipeline._ledger.entries("no-lane")
        if entry["state"] == "sandbox-unavailable"
    ]
    assert len(entries) == 1
    assert "local-docker: docker image not pinned" in entries[0]["detail"]
    assert "ubuntu: hosted checks not configured" in entries[0]["detail"]


def test_local_docker_lane_used_when_ready(pipeline, monkeypatch):
    from factory import pipeline as pipeline_module

    monkeypatch.setattr(pipeline._sandbox, "docker_ready", lambda: (True, ""))
    monkeypatch.setattr(
        pipeline._sandbox, "run_checks",
        lambda *a, **k: {"ok": True, "error": ""},
    )
    monkeypatch.setattr(
        pipeline_module, "dispatch_platform_check",
        lambda *args: pytest.fail("hosted lane called while local Docker works"),
    )
    pipeline._step_checks = [["python", "-c", "pass"]]
    result = pipeline.run({"id": "local-docker", "text": "job"})
    assert result["status"] == "packaged"
    assert result["proof"]["checks"]["lane"] == "local-docker"
    assert any(
        entry["state"] == "sandbox-lane" and "lane=local-docker" in entry["detail"]
        for entry in pipeline._ledger.entries("local-docker")
    )


def test_ubuntu_lane_check_failure_retries_before_packaging(pipeline, monkeypatch):
    from factory import pipeline as pipeline_module

    outcomes = iter([
        {"runtime_ok": False, "check_failed": True,
         "reason": "hosted step check failed", "run_id": 12, "artifact_id": 34},
        {"runtime_ok": True, "reason": "runtime checks passed",
         "run_id": 13, "artifact_id": 35},
    ])
    monkeypatch.setattr(pipeline._sandbox, "docker_ready",
                        lambda: (False, "docker daemon unavailable"))
    monkeypatch.setattr(
        pipeline_module, "dispatch_platform_check", lambda *args: next(outcomes),
    )
    pipeline._step_checks = [["python", "-c", "pass"]]
    result = pipeline.run({"id": "ubuntu-retry", "text": "job"})
    assert result["status"] == "packaged"
    assert result["proof"]["checks"]["run_id"] == 13
    assert "platform-check-failed" in pipeline._ledger.states("ubuntu-retry")


def test_config_pins_docker_image_and_platform_checks():
    from pathlib import Path
    config = json.loads(
        (Path(__file__).resolve().parents[1] / "config.json").read_text()
    )
    assert config["sandbox"]["docker_image"] == (
        "docker.io/library/python@sha256:"
        "d1f53c761efb83cc3c238a8ee02e85384c7482f2b282fcbc817e5a38e3d55cd7"
    )
    lane = config["platform_checks"]
    assert lane["repo"] == "someonee12345678-hue/Opencode-"
    assert lane["workflow_ref"] == "main"
    assert lane["token_env"] == "FACTORY_GITHUB_TOKEN"
    assert lane["allow_public_payload"] is True
    for key in ("head", "workflow_blob", "runner_blob"):
        assert len(lane[key]) == 40


def test_steering_is_not_persisted_in_failure_fingerprints(pipeline):
    pipeline._checkpoint = lambda *_: "private steering note"
    class Bot:
        def complete(self, prompt):
            if prompt.startswith("Plan"):
                return "plan"
            return "def solved():\n    raise ValueError('private steering note')"
    pipeline._chatbot = Bot()
    result = pipeline.run({"id": "redacted", "text": "job"})
    assert result["status"] == "failed"
    with open(pipeline._fingerprints._path) as handle:
        assert "private steering note" not in handle.read()
