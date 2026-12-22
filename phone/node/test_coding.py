import os
from pathlib import Path
import subprocess
import sys
import threading
import time

import pytest

from phone.node import coding


@pytest.fixture
def job(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    work_root = tmp_path / "jobs"
    work_root.mkdir(mode=0o700)
    (repo / "src").mkdir()
    (repo / "src" / "file.py").write_text("before\n")
    (repo / ".github").mkdir()
    (repo / ".github" / "private.txt").write_text("not included\n")
    env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@localhost",
               GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@localhost")
    for args in (["init", "-q", "--template="], ["add", "."], ["commit", "-qm", "test"]):
        subprocess.run(["git", *args], cwd=repo, env=env, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    aider = tmp_path / "aider"
    aider.write_text("placeholder")
    config = {"repos": {"demo": str(repo)}, "work_root": str(work_root),
              "aider": str(aider), "model": "openai/local", "timeout": 10,
              "poll_interval": 0.1, "api_base": "http://localhost:9000/v1"}
    payload = {"repo": "demo", "prompt": "Make the change", "files": ["src/file.py"]}
    return repo, work_root, config, payload


def conditions():
    return True


def mock_aider(monkeypatch, action, running=False):
    seen = {}

    class Process:
        pid = 123456789
        returncode = None if running else 0

        def __init__(self, args, **kwargs):
            seen.update(args=args, **kwargs)
            action(Path(kwargs["cwd"]))

        def poll(self):
            return self.returncode

        def wait(self):
            self.returncode = -9
            return self.returncode

    killed = []
    original_popen = subprocess.Popen

    def popen(args, **kwargs):
        if Path(args[0]).name == "git":
            return original_popen(args, **kwargs)
        return Process(args, **kwargs)

    monkeypatch.setattr(coding.subprocess, "Popen", popen)
    monkeypatch.setattr(coding.os, "killpg", lambda pid, sig: killed.append((pid, sig)))
    return seen, killed


def test_isolated_patch_and_environment(job, monkeypatch):
    repo, root, config, payload = job
    (repo / "src" / "file.py").write_text("uncommitted source change\n")
    monkeypatch.setenv("PRIVATE_EXAMPLE", "must-not-be-inherited")

    def edit(work):
        assert not (work / ".github").exists()
        assert (work / "src/file.py").read_text() == "before\n"
        (work / "src/file.py").write_text("after\n")

    seen, killed = mock_aider(monkeypatch, edit)
    result = coding.run_code(payload, config, conditions)
    assert result["ok"] and "-before" in result["patch"] and "+after" in result["patch"]
    assert (repo / "src/file.py").read_text() == "uncommitted source change\n"
    assert "PRIVATE_EXAMPLE" not in seen["env"]
    assert seen["env"]["OMP_NUM_THREADS"] == "4"
    assert seen["start_new_session"] and seen["stdout"] == subprocess.DEVNULL
    assert "preexec_fn" not in seen
    assert "--no-auto-test" in seen["args"] and "--no-suggest-shell-commands" in seen["args"]
    assert payload["prompt"] not in seen["args"]
    assert killed and list(root.iterdir()) == []


def test_new_allowlisted_file_is_a_patch_addition(job, monkeypatch):
    repo, root, config, payload = job
    payload["files"] = ["new/file.py"]
    mock_aider(monkeypatch, lambda work: (work / "new/file.py").write_text("new\n"))
    result = coding.run_code(payload, config, conditions)
    assert "new file mode" in result["patch"] and "+new" in result["patch"]
    assert not (repo / "new").exists()
    assert list(root.iterdir()) == []


@pytest.mark.parametrize("filename", [
    "../outside", "/absolute", ".github/workflows/job.yml", "src/.env",
    "AGENTS.md", "agents/instructions.txt", "src/auth.py", "src//file.py",
])
def test_rejects_unsafe_files(job, filename):
    _, root, config, payload = job
    payload["files"] = [filename]
    with pytest.raises(coding.CodeJobError):
        coding.run_code(payload, config, conditions)
    assert list(root.iterdir()) == []


@pytest.mark.parametrize("action", [
    lambda work: (work / "other.py").write_text("unexpected"),
    lambda work: (work / ".ignored").write_text("unexpected"),
    lambda work: (work / "src/file.py").unlink(),
])
def test_rejects_out_of_scope_or_invalid_changes(job, monkeypatch, action):
    # Deletion is explicitly in scope; replace it with a symlink after deleting.
    def edit(work):
        action(work)
        if not (work / "src/file.py").exists():
            (work / "src/file.py").symlink_to("/dev/null")

    _, root, config, payload = job
    mock_aider(monkeypatch, edit)
    with pytest.raises(coding.CodeJobError):
        coding.run_code(payload, config, conditions)
    assert list(root.iterdir()) == []


def test_stops_process_group_on_condition_loss(job, monkeypatch):
    _, root, config, payload = job
    _, killed = mock_aider(monkeypatch, lambda work: None, running=True)
    checks = iter([True, True, False])
    with pytest.raises(coding.CodeJobError):
        coding.run_code(payload, config, lambda: next(checks))
    assert killed and list(root.iterdir()) == []


def test_timeout_stops_process_group(job, monkeypatch):
    _, root, config, payload = job
    config["timeout"] = 1
    _, killed = mock_aider(monkeypatch, lambda work: None, running=True)
    with pytest.raises(coding.CodeJobError):
        coding.run_code(payload, config, conditions)
    assert killed and list(root.iterdir()) == []


def test_hung_check_fails_closed(job):
    _, root, config, payload = job
    config["timeout"] = 1
    event = threading.Event()
    try:
        with pytest.raises(coding.CodeJobError):
            coding.run_code(payload, config, lambda: event.wait(3))
    finally:
        event.set()
    assert list(root.iterdir()) == []


def test_slow_condition_check_is_allowed(job, monkeypatch):
    _, root, config, payload = job
    mock_aider(monkeypatch, lambda work: None)
    first = True

    def slow_check():
        nonlocal first
        if first:
            first = False
            time.sleep(2.2)
        return True

    assert coding.run_code(payload, config, slow_check)["ok"]
    assert list(root.iterdir()) == []


def test_real_limit_launcher_executes_aider(job):
    _, root, config, payload = job
    aider = Path(config["aider"])
    aider.write_text(
        f"#!{sys.executable}\n"
        "from pathlib import Path\n"
        "Path('src/file.py').write_text('after\\n')\n"
    )
    aider.chmod(0o700)
    result = coding.run_code(payload, config, conditions)
    assert result["ok"] and "+after" in result["patch"]
    assert list(root.iterdir()) == []


@pytest.mark.parametrize("change", [
    {"api_base": "https://example.com/v1"}, {"model": "other/model"},
    {"timeout": 3601}, {"memory_mb": 8192},
])
def test_invalid_config_fails_closed(job, change):
    _, root, config, payload = job
    config.update(change)
    with pytest.raises(coding.CodeJobError):
        coding.run_code(payload, config, conditions)
    assert list(root.iterdir()) == []


def test_prompt_command_and_check_error_are_generic(job):
    _, _, config, payload = job
    payload["prompt"] = "/run something"
    with pytest.raises(coding.CodeJobError):
        coding.run_code(payload, config, conditions)
    payload["prompt"] = "change it"

    def bad_check():
        raise ValueError("private diagnostic")

    with pytest.raises(coding.CodeJobError, match="^Code job failed or was stopped\\.$"):
        coding.run_code(payload, config, bad_check)


def test_large_patch_is_rejected(job, monkeypatch):
    _, root, config, payload = job
    mock_aider(monkeypatch, lambda work: (work / "src/file.py").write_text("x" * 25000))
    with pytest.raises(coding.CodeJobError):
        coding.run_code(payload, config, conditions)
    assert list(root.iterdir()) == []


def test_json_encoded_result_size_is_bounded(job, monkeypatch):
    _, root, config, payload = job
    mock_aider(monkeypatch, lambda work: (work / "src/file.py").write_text('"' * 15000))
    with pytest.raises(coding.CodeJobError):
        coding.run_code(payload, config, conditions)
    assert list(root.iterdir()) == []


def test_only_literal_true_is_eligible(job):
    _, _, config, payload = job
    with pytest.raises(coding.CodeJobError):
        coding.run_code(payload, config, lambda: {"charging": True})


def test_optional_key_is_forwarded_only_by_name(job, monkeypatch):
    _, root, config, payload = job
    env_name = "LOCAL_MODEL_KEY"
    monkeypatch.setenv(env_name, os.urandom(24).hex())
    config["api_key_env"] = env_name
    seen, _ = mock_aider(monkeypatch, lambda work: None)
    assert coding.run_code(payload, config, conditions)["ok"]
    if seen["env"].get("OPENAI_API_KEY") != os.environ[env_name]:
        raise AssertionError("Local model key was not forwarded")
    assert env_name not in seen["env"]
    assert list(root.iterdir()) == []


def test_missing_key_and_remote_endpoint_fail_closed(job, monkeypatch):
    _, _, config, payload = job
    monkeypatch.delenv("LOCAL_MODEL_KEY", raising=False)
    config["api_key_env"] = "LOCAL_MODEL_KEY"
    with pytest.raises(coding.CodeJobError):
        coding.run_code(payload, config, conditions)
    monkeypatch.setenv("LOCAL_MODEL_KEY", os.urandom(24).hex())
    config["api_base"] = "https://example.com/v1"
    with pytest.raises(coding.CodeJobError):
        coding.run_code(payload, config, conditions)
