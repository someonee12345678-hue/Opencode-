import copy
import base64
import hashlib
import textwrap
import time
from pathlib import Path

import pytest

from factory import platform_checks
from factory.platform_checks import requested_os, verify_hosted_result


HEAD = "a" * 40
BLOB = "b" * 40
REPO = "example/project"


def responses():
    return {
        "content": {"sha": BLOB},
        "runs": {
            "total_count": 1,
            "workflow_runs": [{
                "id": 123,
                "head_sha": HEAD,
                "head_repository": {"full_name": REPO},
                "path": ".github/workflows/factory-platform.yml",
                "event": "push",
                "status": "completed",
                "run_attempt": 2,
            }],
        },
        "jobs": {
            "total_count": 1,
            "jobs": [{
                "name": "Factory static windows",
                "run_id": 123,
                "status": "completed",
                "conclusion": "success",
                "labels": ["windows-latest"],
            }],
        },
    }


def verify(data, platform="windows", head=HEAD, blob=BLOB):
    def fetch(path):
        if "/contents/" in path:
            assert "ref=" + head in path
            return data["content"]
        if "/workflows/" in path:
            assert "head_sha=" + head in path
            return data["runs"]
        assert "/runs/123/attempts/2/jobs?" in path
        return data["jobs"]

    return verify_hosted_result(fetch, REPO, head, platform, blob)


def test_platform_selection_refuses_unknown():
    assert requested_os({}) == "linux"
    assert requested_os({"os": "windows"}) == "windows"
    assert requested_os({"os": "macos"}) == "macos"
    for bad in ("Windows", "", None, 1):
        with pytest.raises(ValueError):
            requested_os({"os": bad})


def test_only_exact_head_trusted_workflow_and_correct_job_pass():
    data = responses()
    assert verify(data) == (True, "green")
    assert verify(data, platform="macos")[0] is False
    data["runs"]["workflow_runs"][0]["head_sha"] = "c" * 40
    assert verify(data)[0] is False
    data = responses()
    data["content"]["sha"] = "c" * 40
    assert verify(data)[0] is False
    assert verify(responses(), head="invalid")[0] is False
    assert verify(responses(), blob="invalid")[0] is False


def test_incomplete_failed_or_untrusted_checks_never_pass():
    original = responses()
    for section, key, value in [
        ("runs", "total_count", 2),
        ("jobs", "total_count", 2),
        ("run", "status", "in_progress"),
        ("run", "event", "pull_request"),
        ("run", "head_repository", {"full_name": "other/project"}),
        ("job", "conclusion", "failure"),
        ("job", "labels", ["macos-latest"]),
        ("job", "run_id", 999),
    ]:
        data = copy.deepcopy(original)
        obj = data[section] if section in ("runs", "jobs") else (
            data["runs"]["workflow_runs"][0] if section == "run"
            else data["jobs"]["jobs"][0]
        )
        obj[key] = value
        assert verify(data)[0] is False, (section, key)
    data = responses()
    data["jobs"]["jobs"].append(copy.deepcopy(data["jobs"]["jobs"][0]))
    data["jobs"]["total_count"] = 2
    assert verify(data)[0] is False


def test_newer_pending_run_cannot_reuse_old_success():
    data = responses()
    newer = copy.deepcopy(data["runs"]["workflow_runs"][0])
    newer.update(id=124, status="in_progress")
    data["runs"]["workflow_runs"].append(newer)
    data["runs"]["total_count"] = 2
    assert verify(data) == (False, "untrusted-or-incomplete-run")


def test_api_failure_fails_closed():
    def unavailable(_):
        raise OSError("offline")

    assert verify_hosted_result(unavailable, REPO, HEAD, "windows", BLOB) == (
        False, "github-unavailable"
    )


def hosted_config():
    return {
        "repo": REPO, "head": HEAD, "workflow_blob": BLOB,
        "token_env": "FACTORY_TEST_CREDENTIAL", "allow_public_payload": True,
    }


class HostedAPI:
    def __init__(self):
        self.inputs = None
        self.run_changes = {}
        self.job_changes = {}
        self.dispatch_result = {"workflow_run_id": 123}
        self.calls = []

    def __call__(self, credential, path, deadline, body=None):
        self.calls.append(path)
        if "/contents/" in path:
            return {"sha": BLOB}
        if path.endswith("/dispatches"):
            assert body["ref"] == HEAD and body["return_run_details"] is True
            self.inputs = body["inputs"]
            return self.dispatch_result
        if "/jobs?" in path:
            job = {
                "name": "Factory static " + self.inputs["platform"], "run_id": 123,
                "status": "completed", "conclusion": "success",
                "labels": [self.inputs["platform"] + "-latest"],
            }
            job.update(self.job_changes)
            return {"total_count": 1, "jobs": [job]}
        run = {
            "id": 123, "head_sha": HEAD, "head_repository": {"full_name": REPO},
            "path": platform_checks.WORKFLOW_PATH, "event": "workflow_dispatch",
            "run_attempt": 1, "status": "completed", "conclusion": "success",
            "display_title": "factory-{nonce}-{job_hash}-{payload_hash}".format(**self.inputs),
        }
        run.update(self.run_changes)
        return run


@pytest.mark.parametrize("platform", ["windows", "macos"])
def test_dispatch_binds_real_candidate_and_verifies_returned_run(monkeypatch, platform):
    api = HostedAPI()
    monkeypatch.setattr(platform_checks, "_request", api)
    monkeypatch.setenv("FACTORY_TEST_CREDENTIAL", "example")
    code = "def solved():\n    return 42\n"
    result = platform_checks.dispatch_static_check(
        hosted_config(), "job 1", code, platform, time.monotonic() + 10)
    assert result == {"static_ok": True, "reason": "static check passed", "run_id": 123}
    assert base64.b64decode(api.inputs["candidate"]).decode() == code
    assert api.inputs["payload_hash"] == hashlib.sha256(code.encode()).hexdigest()
    assert api.inputs["job_hash"] == hashlib.sha256(b"job 1").hexdigest()
    assert len(api.calls) == 4


@pytest.mark.parametrize("changes", [
    {"head_sha": "c" * 40}, {"event": "push"}, {"display_title": "other"},
    {"run_attempt": 2}, {"conclusion": "failure"}, {"id": 124},
    {"head_repository": {"full_name": "other/project"}}, {"path": "other.yml"},
])
def test_dispatch_rejects_mismatched_run(monkeypatch, changes):
    api = HostedAPI()
    api.run_changes = changes
    monkeypatch.setattr(platform_checks, "_request", api)
    monkeypatch.setenv("FACTORY_TEST_CREDENTIAL", "example")
    assert not platform_checks.dispatch_static_check(
        hosted_config(), "job", "def solved(): pass", "windows", time.monotonic() + 10
    )["static_ok"]


@pytest.mark.parametrize("changes", [
    {"run_id": 999}, {"name": "Factory static macos"},
    {"labels": ["macos-latest"]}, {"conclusion": "failure"},
])
def test_dispatch_rejects_mismatched_job(monkeypatch, changes):
    api = HostedAPI()
    api.job_changes = changes
    monkeypatch.setattr(platform_checks, "_request", api)
    monkeypatch.setenv("FACTORY_TEST_CREDENTIAL", "example")
    assert not platform_checks.dispatch_static_check(
        hosted_config(), "job", "def solved(): pass", "windows", time.monotonic() + 10
    )["static_ok"]


def test_dispatch_requires_opt_in_credentials_and_run_id(monkeypatch):
    api = HostedAPI()
    monkeypatch.setattr(platform_checks, "_request", api)
    monkeypatch.delenv("FACTORY_TEST_CREDENTIAL", raising=False)
    config = hosted_config()
    check = lambda: platform_checks.dispatch_static_check(
        config, "job", "def solved(): pass", "windows", time.monotonic() + 10)
    assert not check()["static_ok"] and not api.calls
    monkeypatch.setenv("FACTORY_TEST_CREDENTIAL", "example")
    config["allow_public_payload"] = False
    assert not check()["static_ok"] and not api.calls
    config["allow_public_payload"] = True
    api.dispatch_result = {}
    assert not check()["static_ok"]
    assert len(api.calls) == 2


def test_dispatch_refuses_untrusted_workflow_and_redacts_api_errors(monkeypatch):
    monkeypatch.setenv("FACTORY_TEST_CREDENTIAL", "example")
    calls = []

    def untrusted(credential, path, deadline, body=None):
        calls.append(path)
        return {"sha": "c" * 40}

    monkeypatch.setattr(platform_checks, "_request", untrusted)
    check = lambda: platform_checks.dispatch_static_check(
        hosted_config(), "job", "def solved(): pass", "macos", time.monotonic() + 10)
    assert check()["reason"] == "untrusted workflow"
    assert len(calls) == 1

    def offline(*args):
        raise OSError("sensitive diagnostic")

    monkeypatch.setattr(platform_checks, "_request", offline)
    assert check() == {"static_ok": False, "reason": "hosted API unavailable or invalid response"}


def test_dispatch_expired_deadline_stops_before_api(monkeypatch):
    monkeypatch.setenv("FACTORY_TEST_CREDENTIAL", "example")
    assert platform_checks.dispatch_static_check(
        hosted_config(), "job", "def solved(): pass", "windows", time.monotonic() - 1
    ) == {"static_ok": False, "reason": "hosted API unavailable or invalid response"}


def test_workflow_static_contract_does_not_execute_candidate(monkeypatch):
    workflow = (Path(__file__).resolve().parents[3] / "runner/factory-platform.yml").read_text()
    script = textwrap.dedent(workflow.split("        run: |\n", 1)[1])
    code = b"raise RuntimeError('must not execute')\ndef solved(): return 1\n"
    for key, value in {
        "PLATFORM": "windows", "JOB_HASH": "a" * 64, "NONCE": "b" * 32,
        "PAYLOAD_HASH": hashlib.sha256(code).hexdigest(),
        "CANDIDATE": base64.b64encode(code).decode(),
    }.items():
        monkeypatch.setenv(key, value)
    exec(compile(script, "workflow", "exec"), {})
    monkeypatch.setenv("PAYLOAD_HASH", "c" * 64)
    with pytest.raises(SystemExit):
        exec(compile(script, "workflow", "exec"), {})
