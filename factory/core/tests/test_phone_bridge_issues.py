"""Tests for the private, paste-only phone bridge handoff."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest

from factory.adapters.phone_bridge import PhoneBridgeLane, _GitHubClient


class FakeGitHub:
    def __init__(self, private=True):
        self.private = private
        self.issues = []
        self.calls = 0
        self.fail_list = False
        self.create_failure = None

    def is_private(self, repo):
        return self.private

    def list_issues(self, repo):
        if self.fail_list:
            raise RuntimeError("private data")
        return list(self.issues)

    def create_issue(self, repo, title, body):
        self.calls += 1
        if self.create_failure == "before":
            raise RuntimeError("private data")
        issue = {"number": len(self.issues) + 1, "title": title, "body": body}
        self.issues.append(issue)
        if self.create_failure == "after":
            raise RuntimeError("private data")
        return issue


@pytest.fixture
def setup(tmp_path):
    client = FakeGitHub()

    def make(**kwargs):
        return PhoneBridgeLane(
            tmp_path / "in", tmp_path / "out", tmp_path / "run",
            bridge_repo="owner/private-bridge", client=client, **kwargs
        )

    return make, client, tmp_path


def job(job_id="job-1", **kwargs):
    return dict({"id": job_id, "target": "QWEN-4", "text": "Do the task"}, **kwargs)


def test_text_and_code_envelopes_are_pinned_and_paste_only(setup):
    make, client, tmp_path = setup
    lane = make()
    result = lane.submit(job())
    assert result["queued"] and result["paste_only"] and result["bot"] == "qwen4"
    assert client.issues[0]["title"] == "[Builder-Text]"
    assert client.issues[0]["body"] == (
        "UNIVERSAL-BUILDER-JOB/1\nTASK: job-1\nPROVIDER: qwen4\n\n"
        "PROMPT:\nDo the task"
    )
    assert list((tmp_path / "in").iterdir()) == []
    assert lane.complete("job-1", confirmed=True)
    result = lane.submit(job("job-2", target="qwen", kind="code",
                             code_target="owner/project", files=["a.py", "b.py"]))
    assert result["queued"]
    assert client.issues[1]["title"] == "[Builder-Code]"
    assert client.issues[1]["body"] == (
        "UNIVERSAL-BUILDER-JOB/1\nTASK: job-2\nPROVIDER: qwen4\n"
        "TARGET: owner/project\nFILES: a.py, b.py\n\nPROMPT:\nDo the task"
    )


@pytest.mark.parametrize("target", ["deepseek", "claude", "", None])
def test_disabled_and_unknown_targets_do_not_handoff(setup, target):
    make, client, _ = setup
    assert not make().submit(job(target=target))["queued"]
    assert not client.issues


def test_private_repo_must_be_verified_and_no_exception_data_leaks(setup):
    make, client, _ = setup
    client.private = False
    assert not make().submit(job())["queued"]
    client.private = True
    client.fail_list = True
    result = make().submit(job())
    assert not result["queued"]
    assert "private data" not in str(result)
    assert client.calls == 0
    client.fail_list = False
    assert make().submit(job())["queued"]


@pytest.mark.parametrize("info,expected", [
    ({"private": True, "visibility": "private"}, True),
    ({"private": True, "visibility": "internal"}, False),
    ({"private": True}, False),
    ({"private": False, "visibility": "private"}, False),
])
def test_github_requires_explicit_private_visibility(monkeypatch, info, expected):
    client = _GitHubClient("test-placeholder")
    monkeypatch.setattr(client, "_request", lambda path: info)
    assert client.is_private("owner/repo") is expected


def test_unconfigured_bridge_and_missing_credentials_fail_closed(tmp_path, monkeypatch):
    args = (tmp_path / "in", tmp_path / "out", tmp_path / "run")
    assert not PhoneBridgeLane(*args).submit(job())["queued"]
    monkeypatch.delenv("TEST_BRIDGE_CREDENTIAL", raising=False)
    lane = PhoneBridgeLane(*args, bridge_repo="owner/repo",
                           token_env="TEST_BRIDGE_CREDENTIAL")
    assert not lane.submit(job())["queued"]
    assert list((tmp_path / "in").iterdir()) == []


def test_repeated_and_changed_jobs_survive_restart_and_completion(setup):
    make, client, _ = setup
    assert make().submit(job())["issue_number"] == 1
    assert make().submit(job())["issue_number"] == 1
    assert not make().submit(job(text="changed"))["queued"]
    assert not make().submit(job("job-2"))["queued"]
    assert not make().complete("job-2", confirmed=True)
    assert not make().complete("job-1")
    assert not make().submit(job("job-2"))["queued"]
    assert make().complete("job-1", confirmed=True)
    assert make().submit(job())["issue_number"] == 1
    assert make().submit(job("job-2"))["issue_number"] == 2
    assert make().complete("job-1", confirmed=True)
    assert not make().submit(job("job-3"))["queued"]
    assert client.calls == 2


def test_reconciles_accepted_create_after_failure(setup):
    make, client, _ = setup
    client.create_failure = "after"
    assert not make().submit(job())["queued"]
    assert not make().submit(job("job-2"))["queued"]
    assert make().submit(job())["issue_number"] == 1
    assert client.calls == 1


def test_unconfirmed_create_is_never_blindly_retried(setup):
    make, client, _ = setup
    client.create_failure = "before"
    assert not make().submit(job())["queued"]
    client.create_failure = None
    assert "uncertain" in make().submit(job())["reason"]
    assert not make().submit(job("job-2"))["queued"]
    assert not make().complete("job-1", confirmed=True)
    assert client.calls == 1


def test_reconciliation_conflict_is_refused(setup):
    make, client, _ = setup
    client.issues.append({
        "number": 1, "title": "[Builder-Text]",
        "body": "UNIVERSAL-BUILDER-JOB/1\nTASK: job-1\nPROVIDER: qwen4\n\nPROMPT:\nother",
    })
    assert "conflict" in make().submit(job())["reason"]
    assert client.calls == 0


def test_concurrent_jobs_do_not_double_book(setup):
    make, client, _ = setup
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda name: make().submit(job(name)), ("a", "b")))
    assert sum(result["queued"] for result in results) == 1
    assert client.calls == 1


@pytest.mark.parametrize("changes", [
    {"id": "../escape"},
    {"id": "job\nPROMPT:"},
    {"kind": "other"},
    {"kind": "code"},
    {"kind": "code", "code_target": "repo\nFILES: forged", "files": ["a"]},
    {"kind": "code", "code_target": "repo", "files": ["a\nPROMPT:"]},
    {"text": " "},
])
def test_invalid_jobs_do_not_handoff(setup, changes):
    make, client, _ = setup
    assert not make().submit(job(**changes))["queued"]
    assert client.calls == 0


def test_closed_owner_text_result_and_spoofs(setup):
    make, client, _ = setup
    lane = make(owner="owner")
    client.get_issue = lambda repo, number: {
        "number": number, "state": "closed", "updated_at": "2026-01-01T00:00:00Z",
    }
    comments = []
    client.get_comments = lambda repo, number: comments
    marker = "<!-- deepseek-phone-bridge-result:1:1234567890abcdef -->"
    comments.append({"user": {"login": "stranger"},
                     "body": "Chatbot reply for request #1: hello\n" + marker})
    assert lane.poll_result(job(), 1)["status"] != "text"
    comments[0]["user"]["login"] = "owner"
    assert lane.poll_result(job(), 1) == {"status": "text", "reply": "hello"}
    comments[0]["body"] += " trailing"
    assert lane.poll_result(job(), 1)["status"] != "text"


def test_closed_owner_code_result_requires_exact_target(setup):
    make, client, _ = setup
    lane = make(owner="owner")
    client.get_issue = lambda repo, number: {"number": number, "state": "closed"}
    marker = "<!-- deepseek-phone-bridge-code-result:9:1234567890abcdef -->"
    entry = {"user": {"login": "owner"},
             "body": "PR for review: https://github.com/owner/project/pull/42\n" + marker}
    client.get_comments = lambda repo, number: [entry]
    request = job(kind="code", code_target="owner/project", files=["a.py"])
    assert lane.poll_result(request, 9)["number"] == 42
    entry["body"] = entry["body"].replace("owner/project", "other/project")
    assert lane.poll_result(request, 9)["status"] == "waiting"
    entry["body"] = entry["body"].replace("other/project", "owner/project").replace(":9:", ":8:")
    assert lane.poll_result(request, 9)["status"] == "waiting"


def test_result_requires_closed_issue_and_unambiguous_comment(setup):
    make, client, _ = setup
    lane = make(owner="owner")
    issue = {"number": 2, "state": "open"}
    client.get_issue = lambda repo, number: issue
    entry = {"user": {"login": "owner"},
             "body": "Chatbot reply for request #2: yes\n"
                     "<!-- deepseek-phone-bridge-result:2:1234567890abcdef -->"}
    client.get_comments = lambda repo, number: [entry]
    assert lane.poll_result(job(), 2)["status"] == "waiting"
    issue["state"] = "closed"
    client.get_comments = lambda repo, number: [entry, entry]
    assert lane.poll_result(job(), 2)["status"] == "waiting"


def test_open_issue_stalls_after_one_day(setup):
    make, client, _ = setup
    lane = make(owner="owner")
    client.get_issue = lambda repo, number: {
        "number": number, "state": "open", "updated_at": "2026-01-01T00:00:00Z",
    }
    client.get_comments = lambda repo, number: []
    now = datetime(2026, 1, 2, tzinfo=timezone.utc)
    assert lane.poll_result(job(), 1, now=now)["status"] == "stalled"
