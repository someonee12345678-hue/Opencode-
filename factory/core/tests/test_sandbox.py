import ctypes.util
import shutil
import subprocess
import sys

import pytest

from factory.adapters.sandbox import Sandbox


def test_unsupported_allowlist_never_executes(tmp_path):
    marker = tmp_path / "ran"
    sandbox = Sandbox(True, 5, 128, ["example.com"])
    result = sandbox.run_checks("open(%r, 'w').close()" % str(marker))
    assert not result["ok"]
    assert "unsupported" in result["error"]
    assert not marker.exists()


def test_isolation_failure_never_executes(tmp_path, monkeypatch):
    marker = tmp_path / "ran"
    monkeypatch.setattr("factory.adapters.sandbox.shutil.which", lambda _: "/bin/false")
    result = Sandbox(True, 5, 128).run_checks(
        "open(%r, 'w').close()\ndef solved(): return 1" % str(marker)
    )
    assert not result["ok"]
    assert not marker.exists()


@pytest.mark.skipif(
    sys.platform != "linux" or not ctypes.util.find_library("seccomp"),
    reason="requires Linux seccomp",
)
def test_real_candidate_checks_and_socket_filter(tmp_path, monkeypatch):
    # Test the seccomp layer and commands even when CI disallows namespaces.
    # Production still invokes real unshare; this test does not prove it works.
    wrapper = tmp_path / "namespace-test-wrapper"
    wrapper.write_text(
        "#!" + sys.executable + "\n"
        "import os,sys\n"
        "os.execvp(sys.argv[5], sys.argv[5:])\n"
    )
    wrapper.chmod(0o755)
    monkeypatch.setattr("factory.adapters.sandbox.shutil.which", lambda _: str(wrapper))
    sandbox = Sandbox(True, 5, 128)
    marker = tmp_path / "checked"
    code = (
        "import socket\n"
        "try:\n"
        "    socket.socket()\n"
        "except PermissionError:\n"
        "    pass\n"
        "else:\n"
        "    raise AssertionError('socket allowed')\n"
        "def solved(): return 1\n"
    )
    check = [
        sys.executable, "-c",
        "import pathlib,sys; assert 'def solved' in sys.stdin.read(); "
        "pathlib.Path(sys.argv[1]).touch()", str(marker),
    ]
    assert sandbox.run_checks(code, [check])["ok"]
    assert marker.exists()
    assert not sandbox.run_checks(code, [[sys.executable, "-c", "raise SystemExit(1)"]])["ok"]


@pytest.mark.skipif(
    sys.platform != "linux" or not ctypes.util.find_library("seccomp"),
    reason="requires Linux seccomp",
)
def test_pipeline_repairs_real_owner_check_before_next_step(pipeline, tmp_path, monkeypatch):
    wrapper = tmp_path / "namespace-test-wrapper"
    wrapper.write_text(
        "#!" + sys.executable + "\n"
        "import os,sys\n"
        "os.execvp(sys.argv[5], sys.argv[5:])\n"
    )
    wrapper.chmod(0o755)
    monkeypatch.setattr("factory.adapters.sandbox.shutil.which", lambda _: str(wrapper))
    pipeline._sandbox = Sandbox(True, 5, 128)
    pipeline._step_checks = [[
        sys.executable, "-c",
        "import sys; assert 'return 42' in sys.stdin.read()",
    ]]

    class Bot:
        def __init__(self):
            self.steps = []

        def complete(self, prompt):
            if prompt.startswith("Plan"):
                return "plan"
            if prompt.startswith("Fix this"):
                return "fix"
            self.steps.append(prompt)
            if "Step 1:" in prompt and "fingerprint" not in prompt:
                return "def solved(): return 0"
            return "def solved(): return 42"

    bot = Bot()
    pipeline._chatbot = bot
    result = pipeline.run({"id": "real-check", "text": "job", "steps": ["one", "two"]})
    assert result["status"] == "packaged"
    assert len(bot.steps) == 3
    assert "Step 1:" in bot.steps[0] and "Step 1:" in bot.steps[1]
    assert "Step 2:" in bot.steps[2]


def test_invalid_check_is_refused():
    sandbox = Sandbox(False, 5, 128)
    assert not sandbox.run_checks("def solved(): return 1", ["echo unsafe"])["ok"]


@pytest.mark.skipif(sys.platform != "linux", reason="requires Linux")
def test_real_namespace_with_socket_denial():
    unshare = shutil.which("unshare")
    if not unshare or not ctypes.util.find_library("seccomp"):
        pytest.skip("isolation tools unavailable")
    probe = subprocess.run(
        [unshare, "--user", "--map-root-user", "--net", "--", "true"],
        capture_output=True, timeout=5,
    )
    if probe.returncode:
        pytest.skip("user/network namespaces unavailable")
    code = (
        "import socket\n"
        "try: socket.socket()\n"
        "except PermissionError: pass\n"
        "else: raise AssertionError('socket allowed')\n"
        "def solved(): return 1\n"
    )
    result = Sandbox(True, 5, 128).run_checks(
        code, [[sys.executable, "-c", "import sys; assert 'solved' in sys.stdin.read()"]]
    )
    assert result["ok"]
