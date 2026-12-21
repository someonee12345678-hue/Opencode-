"""Scrub gate: nothing personal reaches a public repo. Enforced in code."""

import pytest

from factory.adapters.scrub_gate import ScrubGate, ScrubRefused
from factory.github_lane import GitHubLane
from factory.publish import PublishRefused, Publisher


def test_refuses_owner_name_email_and_phone():
    gate = ScrubGate()
    assert gate.check_text("written by Micah") != []
    assert gate.check_text("Koivumaki review") != []
    assert gate.check_text("mail me at owner@gmail.com") != []
    assert gate.check_text("call 604-555-1234") != []
    assert gate.check_text("call 604 555-1234") != []


def test_passes_clean_text():
    gate = ScrubGate()
    assert gate.check_text("the Owner lifted the hold on 21 Dec 2026") == []
    assert gate.check_files([]) == {}
    assert gate.refuse_or_pass([]) == {"scrub": "clean", "checked": 0}


def test_refuse_or_pass_raises_with_the_hits(tmp_path):
    gate = ScrubGate()
    bad = tmp_path / "note.txt"
    bad.write_text("Micah said ship it")
    with pytest.raises(ScrubRefused):
        gate.refuse_or_pass([str(bad)])


def test_honors_allow_names():
    gate = ScrubGate(allow_names=("micah",))
    assert gate.check_text("Micah") == []
    assert gate.check_text("Koivumaki") != []


def test_extra_patterns_from_config():
    gate = ScrubGate(extra_patterns=["someonee12345678-hue"])
    assert gate.check_text("owner is someonee12345678-hue") != []
    assert ScrubGate().check_text("owner is someonee12345678-hue") == []


def packaged_with(text):
    return {
        "status": "packaged",
        "artifact": {"code.py": text},
        "proof": {"ok": True},
        "rollback_plan": {"previous": None, "restore": "reinstall"},
    }


def test_publish_refuses_personal_artifact_and_writes_nothing(tmp_path):
    pub = Publisher(str(tmp_path / "art"))
    with pytest.raises(PublishRefused):
        pub.publish({"id": "j1"}, packaged_with("# for Micah\n"))
    assert not (tmp_path / "art" / "j1").exists()


def test_publish_passes_clean_artifact(tmp_path):
    pub = Publisher(str(tmp_path / "art"))
    result = pub.publish({"id": "j2"}, packaged_with("# for the Owner\n"))
    assert "published" in result


class _Ledger:
    def __init__(self):
        self.rows = []

    def record(self, job_id, state, detail=""):
        self.rows.append((job_id, state, detail))


def _lane_result(summary):
    return {
        "proof": {"ok": True},
        "rollback_plan": {"restore": "reinstall"},
        "summary": summary,
    }


def test_github_lane_refuses_personal_diff_text():
    ledger = _Ledger()
    lane = GitHubLane("owner/repo", ledger)
    out = lane.open_draft_pr(
        {"id": "issue-1", "title": "Fix"}, _lane_result("as Micah asked"), "b1"
    )
    assert out is None
    assert any(state == "scrub-refused" for _, state, _ in ledger.rows)


def test_github_lane_refuses_handle_from_config_pattern():
    ledger = _Ledger()
    lane = GitHubLane(
        "owner/repo", ledger,
        scrub_gate=ScrubGate(extra_patterns=["someonee12345678-hue"]),
    )
    out = lane.open_draft_pr(
        {"id": "issue-2", "title": "Fix"},
        _lane_result("syncs someonee12345678-hue/deepseek-phone-bridge"),
        "b1",
    )
    assert out is None
    assert any(state == "scrub-refused" for _, state, _ in ledger.rows)
