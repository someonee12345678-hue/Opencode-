import base64
import hashlib
import importlib.util
import io
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from factory import platform_checks
from factory.platform_checks import requested_os


HEAD = "a" * 40
DISPATCH_SHA = "d" * 40
WORKFLOW_BLOB = "b" * 40
RUNNER_BLOB = "c" * 40
REPO = "example/project"


def hosted_config():
    return {
        "repo": REPO,
        "head": HEAD,
        "workflow_ref": "main",
        "workflow_blob": WORKFLOW_BLOB,
        "runner_blob": RUNNER_BLOB,
        "token_env": "FACTORY_TEST_CREDENTIAL",
        "allow_public_payload": True,
    }


def _archive(result):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("factory-platform-result.json", json.dumps(result))
    return stream.getvalue()


class HostedAPI:
    def __init__(self):
        self.body = None
        self.run_changes = {}
        self.job_changes = {}
        self.artifacts = []
        self.artifact_result = None
        self.check_result = True
        self.calls = []

    def request(self, token, path, deadline, body=None):
        self.calls.append((path, body))
        if "/git/ref/heads/" in path:
            return {"object": {"sha": DISPATCH_SHA}}
        if "/contents/" in path:
            return {"sha": RUNNER_BLOB if "factory-platform-check.py" in path else WORKFLOW_BLOB}
        if path.endswith("/dispatches"):
            self.body = body
            assert body["ref"] == "main"
            inputs = body["inputs"]
            payload = json.loads(base64.b64decode(inputs["payload"], validate=True))
            self.artifacts = [{
                "id": 456, "name": "factory-platform-" + inputs["nonce"], "expired": False,
                "size_in_bytes": 200, "workflow_run": {"id": 123},
            }]
            self.artifact_result = {
                "version": 1, "nonce": inputs["nonce"], "job_hash": inputs["job_hash"],
                "payload_hash": inputs["payload_hash"], "commit_sha": HEAD,
                "platform": inputs["platform"], "candidate_ok": True,
                "checks_count": len(payload["checks"]), "checks_ok": True,
            }
            if not self.check_result:
                self.artifact_result["candidate_ok"] = False
            if inputs["platform"] == "ubuntu":
                self.artifact_result["sandbox"] = "docker"
            return {}
        if "/workflows/" in path and "/runs?" in path:
            inputs = self.body["inputs"]
            run = {
                "id": 123,
                "head_sha": DISPATCH_SHA,
                "head_branch": "main",
                "head_repository": {"full_name": REPO},
                "path": platform_checks.WORKFLOW_PATH,
                "event": "workflow_dispatch",
                "display_title": "factory-{nonce}-{job_hash}-{payload_hash}".format(**inputs),
                "run_attempt": 1,
                "status": "completed",
                "conclusion": "success" if self.check_result else "failure",
            }
            run.update(self.run_changes)
            return {"workflow_runs": [run]}
        if "/attempts/1/jobs?" in path:
            inputs = self.body["inputs"]
            job = {
                "name": "Factory " + inputs["platform"],
                "run_id": 123,
                "status": "completed",
                "conclusion": "success" if self.check_result else "failure",
                "labels": [inputs["platform"] + "-latest"],
            }
            job.update(self.job_changes)
            return {"total_count": 1, "jobs": [job]}
        if "/artifacts?" in path:
            return {"total_count": len(self.artifacts), "artifacts": self.artifacts}
        raise AssertionError("unexpected API path")


def dispatch(monkeypatch, api, platform="windows", checks=None):
    monkeypatch.setattr(platform_checks, "_request", api.request)
    monkeypatch.setattr(
        platform_checks, "_download_artifact",
        lambda *_: _archive(api.artifact_result),
    )
    monkeypatch.setenv("FACTORY_TEST_CREDENTIAL", "example")
    return platform_checks.dispatch_platform_check(
        hosted_config(), "job 1", "def solved():\n    return 42\n", platform,
        checks or [], __import__("time").monotonic() + 10,
    )


def test_platform_selection_refuses_unknown():
    assert requested_os({}) == "linux"
    assert requested_os({"os": "windows"}) == "windows"
    assert requested_os({"os": "macos"}) == "macos"
    for bad in ("Windows", "", None, 1, "ubuntu"):
        with pytest.raises(ValueError):
            requested_os({"os": bad})


@pytest.mark.parametrize("platform", ["windows", "macos", "ubuntu"])
def test_dispatch_executes_and_verifies_exact_run_and_artifact(monkeypatch, platform):
    api = HostedAPI()

    def download(_token, path, _deadline):
        assert path.endswith("/actions/artifacts/456/zip")
        return _archive(api.artifact_result)

    monkeypatch.setattr(platform_checks, "_request", api.request)
    monkeypatch.setattr(platform_checks, "_download_artifact", download)
    monkeypatch.setenv("FACTORY_TEST_CREDENTIAL", "example")
    result = platform_checks.dispatch_platform_check(
        hosted_config(), "job 1", "def solved():\n    return 42\n", platform,
        [["python", "-c", "import ast,sys; ast.parse(sys.stdin.read())"]],
        __import__("time").monotonic() + 10,
    )
    inputs = api.body["inputs"]
    raw = base64.b64decode(inputs["payload"], validate=True)
    payload = json.loads(raw)
    assert payload["code"] == "def solved():\n    return 42\n"
    assert payload["checks"] == [["python", "-c", "import ast,sys; ast.parse(sys.stdin.read())"]]
    assert hashlib.sha256(raw).hexdigest() == inputs["payload_hash"]
    assert inputs["commit_sha"] == HEAD
    assert result == {
        "runtime_ok": True, "reason": "runtime checks passed",
        "run_id": 123, "artifact_id": 456,
    }


@pytest.mark.parametrize("changes", [
    {"head_sha": "e" * 40}, {"event": "push"}, {"path": "other.yml"},
    {"run_attempt": 2}, {"conclusion": "failure"}, {"id": 124},
])
def test_dispatch_rejects_untrusted_run(monkeypatch, changes):
    api = HostedAPI()
    api.run_changes = changes
    assert not dispatch(monkeypatch, api)["runtime_ok"]


@pytest.mark.parametrize("changes", [
    {"run_id": 999}, {"name": "Factory macos"},
    {"labels": ["macos-latest"]}, {"conclusion": "failure"},
])
def test_dispatch_rejects_untrusted_job(monkeypatch, changes):
    api = HostedAPI()
    api.job_changes = changes
    api.artifact_result = {}
    assert not dispatch(monkeypatch, api)["runtime_ok"]


@pytest.mark.parametrize("changes", [
    {"name": "Factory windows"}, {"labels": ["windows-latest"]},
    {"labels": ["ubuntu-22.04"]},
])
def test_ubuntu_lane_refuses_wrong_job_name_or_label(monkeypatch, changes):
    api = HostedAPI()
    api.job_changes = changes
    api.artifact_result = {}
    assert not dispatch(monkeypatch, api, platform="ubuntu")["runtime_ok"]


def test_ubuntu_lane_requires_docker_sandbox_in_artifact(monkeypatch):
    api = HostedAPI()

    def download(_token, path, _deadline):
        return _archive(dict(api.artifact_result, sandbox="host"))

    monkeypatch.setattr(platform_checks, "_request", api.request)
    monkeypatch.setattr(platform_checks, "_download_artifact", download)
    monkeypatch.setenv("FACTORY_TEST_CREDENTIAL", "example")
    result = platform_checks.dispatch_platform_check(
        hosted_config(), "job 1", "def solved():\n    return 42\n", "ubuntu",
        [], __import__("time").monotonic() + 10,
    )
    assert result["runtime_ok"] is False


def test_ubuntu_lane_passing_artifact_gives_runtime_ok(monkeypatch):
    api = HostedAPI()
    result = dispatch(monkeypatch, api, platform="ubuntu")
    assert result["runtime_ok"] is True
    assert result["run_id"] == 123


def test_failed_candidate_result_is_read_back_for_repair(monkeypatch):
    api = HostedAPI()
    api.check_result = False
    result = dispatch(monkeypatch, api)
    assert result == {
        "runtime_ok": False, "check_failed": True, "reason": "hosted candidate failed",
        "run_id": 123, "artifact_id": 456,
    }


def test_dispatch_fails_closed_without_token_or_trusted_blobs(monkeypatch):
    api = HostedAPI()
    monkeypatch.setattr(platform_checks, "_request", api.request)
    monkeypatch.delenv("FACTORY_TEST_CREDENTIAL", raising=False)
    result = platform_checks.dispatch_platform_check(
        hosted_config(), "job", "def solved(): pass", "windows", [],
        __import__("time").monotonic() + 10,
    )
    assert result["reason"] == "hosted token not configured"
    assert not api.calls
    monkeypatch.setenv("FACTORY_TEST_CREDENTIAL", "example")
    config = hosted_config()
    config["allow_public_payload"] = False
    assert platform_checks.dispatch_platform_check(
        config, "job", "def solved(): pass", "windows", [],
        __import__("time").monotonic() + 10,
    )["runtime_ok"] is False
    assert not api.calls

    def bad_blob(_token, path, _deadline, body=None):
        if "/git/ref/heads/" in path:
            return {"object": {"sha": DISPATCH_SHA}}
        if "/contents/" in path:
            return {"sha": "d" * 40}
        raise AssertionError("dispatch should not start")

    monkeypatch.setattr(platform_checks, "_request", bad_blob)
    assert platform_checks.dispatch_platform_check(
        hosted_config(), "job", "def solved(): pass", "windows", [],
        __import__("time").monotonic() + 10,
    )["reason"] == "untrusted hosted workflow"


def test_result_archive_rejects_extra_paths_and_large_result():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("../other", "{}")
    with pytest.raises(ValueError):
        platform_checks._artifact_result(stream.getvalue())
    with pytest.raises(ValueError):
        platform_checks._artifact_result(b"x" * (platform_checks.MAX_ARTIFACT_BYTES + 1))
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("factory-platform-result.json", '{"version":1,"version":1}')
    with pytest.raises(ValueError, match="duplicate result key"):
        platform_checks._artifact_result(stream.getvalue())


def test_workflow_has_least_privilege_and_real_runtime_artifact():
    root = Path(__file__).resolve().parents[3]
    workflow = (root / "runner/factory-platform.yml").read_text()
    helper = (root / "runner/factory-platform-check.py").read_text()
    assert "contents: read" in workflow
    assert "secrets." not in workflow
    assert "environment:" not in workflow
    assert "timeout-minutes:" in workflow
    assert "windows-latest" in workflow and "macos-latest" in workflow
    assert "upload-artifact" in workflow
    assert "subprocess.run" in helper
    assert "factory-platform-result.json" in helper


def test_hosted_result_redirect_is_never_followed_with_auth(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self, _):
            return b"zip"

    class Opener:
        def __init__(self):
            self.requests = []

        def open(self, request, timeout):
            self.requests.append(request)
            if len(self.requests) == 1:
                raise platform_checks.HTTPError(
                    request.full_url, 302, "redirect",
                    {"Location": "https://example.com/artifact"}, None,
                )
            return Response()

    opener = Opener()
    monkeypatch.setattr(platform_checks, "build_opener", lambda *_: opener)
    with pytest.raises(ValueError, match="untrusted artifact redirect"):
        platform_checks._download_artifact("credential", "artifact", 999999999)
    assert len(opener.requests) == 1


def test_artifact_download_strips_api_authorization_on_redirect(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self, _):
            return b"zip"

    class Opener:
        def __init__(self):
            self.requests = []

        def open(self, request, timeout):
            self.requests.append(request)
            if len(self.requests) == 1:
                raise platform_checks.HTTPError(
                    request.full_url, 302, "redirect",
                    {"Location": "https://sample.blob.core.windows.net/artifact"}, None,
                )
            return Response()

    opener = Opener()
    monkeypatch.setattr(platform_checks, "build_opener", lambda *_: opener)
    assert platform_checks._download_artifact("credential", "artifact", 999999999) == b"zip"
    assert any(key.lower() == "authorization" for key in opener.requests[0].headers)
    assert not any(key.lower() == "authorization" for key in opener.requests[1].headers)


@pytest.mark.parametrize("returncodes,expected", [([0, 0], 0), ([1, 0], 1)])
def test_hosted_runner_executes_sanitized_commands_and_writes_result(
    tmp_path, monkeypatch, returncodes, expected,
):
    root = Path(__file__).resolve().parents[3]
    spec = importlib.util.spec_from_file_location(
        "factory_platform_runner", root / "runner/factory-platform-check.py",
    )
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    payload = json.dumps({
        "code": "def solved(): return 1",
        "checks": [["python", "-c", "import sys; assert sys.stdin.read()"]],
    }, sort_keys=True, separators=(",", ":")).encode()
    inputs = {
        "platform": "windows", "nonce": "d" * 32,
        "job_hash": "a" * 64, "payload_hash": hashlib.sha256(payload).hexdigest(),
        "commit_sha": "b" * 40, "payload": base64.b64encode(payload).decode(),
    }
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"inputs": inputs}))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("UNTRUSTED_SECRET_SHOULD_NOT_BE_INHERITED", "no")
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return SimpleNamespace(returncode=returncodes[len(calls) - 1])

    monkeypatch.setattr(runner.subprocess, "run", run)
    assert runner.run(str(event)) == expected
    assert len(calls) == 2
    assert calls[1][0][0] == runner.sys.executable
    for _, kwargs in calls:
        assert "UNTRUSTED_SECRET_SHOULD_NOT_BE_INHERITED" not in kwargs["env"]
        assert kwargs["cwd"] != str(tmp_path)
        assert kwargs["input"] == "def solved(): return 1"
    result = json.loads((tmp_path / "factory-platform-result.json").read_text())
    assert result["candidate_ok"] is (returncodes[0] == 0)
    assert result["checks_ok"] is (returncodes[1] == 0)


def test_hosted_runner_rejects_invalid_payload_before_execution(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[3]
    spec = importlib.util.spec_from_file_location(
        "factory_platform_runner_invalid", root / "runner/factory-platform-check.py",
    )
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"inputs": {"platform": "linux"}}))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        runner.subprocess, "run",
        lambda *_args, **_kwargs: pytest.fail("invalid payload executed"),
    )
    with pytest.raises(ValueError, match="invalid dispatch input"):
        runner.run(str(event))
