"""Rules 5, 13, 14 and the self-audit loop, proven."""

import json

import pytest

from factory.best_of_n import BestOfN
from factory.github_lane import GitHubLane
from factory.self_audit import SelfAudit
from tests.conftest import MockChatbot


class FakeSandbox:
    def __init__(self, fail_first=0):
        self.calls = 0
        self._fail = fail_first

    def run_checks(self, code):
        self.calls += 1
        if self.calls <= self._fail:
            return {
                "ok": False,
                "error": "boom",
            }
        return {
            "ok": True,
            "error": "",
        }


def test_best_of_n_keeps_first_green():
    bon = BestOfN(
        MockChatbot(),
        FakeSandbox(fail_first=1),
        fingerprints=None,
    )
    winner = bon.run(
        "build a quote checker",
        n=3,
    )
    assert winner["ok"] is True
    assert winner["n"] == 2


def test_best_of_n_respects_cap():
    bon = BestOfN(
        MockChatbot(),
        FakeSandbox(),
        None,
    )
    with pytest.raises(AssertionError):
        bon.run("x", n=5)


def test_github_lane_fetches_labeled_issues(
    tmp_path,
    monkeypatch,
):
    lane = GitHubLane(
        "someonee12345678-hue/deepseek-phone-bridge",
        ledger=None,
    )

    def fake_run(*args, **kwargs):
        return type(
            "R",
            (),
            {
                "returncode": 0,
                "stdout": json.dumps([
                    {
                        "number": 183,
                        "title": "t",
                        "body": "b",
                    }
                ]),
                "stderr": "",
            },
        )()

    monkeypatch.setattr(
        "subprocess.run",
        fake_run,
    )
    jobs = lane.fetch_jobs()
    assert jobs[0]["id"] == "issue-183"
    assert lane.fetch_jobs() == []


def test_draft_pr_requires_proof_green():
    ledger = type(
        "L",
        (),
        {
            "record": staticmethod(
                lambda *args, **kwargs: None
            )
        },
    )()
    lane = GitHubLane("r", ledger=ledger)
    red = {
        "proof": {"ok": False},
        "rollback_plan": {"restore": "x"},
    }
    assert lane.open_draft_pr(
        {"id": "i", "title": "t"},
        red,
        "b",
    ) is None


def test_self_audit_proposes_after_repeats(workspace):
    for i in range(3):
        workspace["fingerprints"].record(
            "k%d" % i,
            "SameError line1",
            "fix",
        )
    audit = SelfAudit(
        workspace["fingerprints"],
        workspace["ledger"],
        None,
    )
    proposal = audit.run()
    assert proposal is not None
    assert "Recurring failure x3" in proposal["text"]
