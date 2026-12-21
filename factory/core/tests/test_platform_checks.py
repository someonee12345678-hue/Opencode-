import copy

import pytest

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
                "name": "Factory platform windows",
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
