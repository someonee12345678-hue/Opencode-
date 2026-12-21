"""Phone bridge lane rules and the unified folder gate."""

import os

import pytest

from factory.adapters.folder_watch_lane import FolderWatchLane
from factory.adapters.phone_bridge import PhoneBridgeLane
from factory.adapters.storage import Ledger
from factory.queue import JobQueue


@pytest.fixture
def lane(tmp_path):
    return PhoneBridgeLane(
        str(tmp_path / "in"),
        str(tmp_path / "out"),
        str(tmp_path / "run"),
        bridge_repo="owner/private-bridge",
        client=FakeGitHub(),
    )


class FakeGitHub:
    def __init__(self):
        self.issues = []

    def is_private(self, repo):
        return True

    def list_issues(self, repo):
        return list(self.issues)

    def create_issue(self, repo, title, body):
        issue = {"number": len(self.issues) + 1, "title": title, "body": body}
        self.issues.append(issue)
        return issue


def test_unknown_target_is_refused_not_guessed(lane):
    ticket = lane.submit({
        "id": "j1",
        "target": "claude",
        "text": "hi",
    })
    assert ticket["queued"] is False
    assert "unknown target" in ticket["reason"]


def test_deepseek_is_disabled(lane, tmp_path):
    result = lane.submit({
        "id": "j2",
        "target": "deepseek",
        "text": "hello",
    })
    assert result["queued"] is False
    assert list((tmp_path / "in").iterdir()) == []


def test_qwen_variants_all_land_on_qwen4(lane, tmp_path):
    for i, name in enumerate(
        ("qwen", "qwen4", "QWEN-4")
    ):
        ticket = lane.submit({
            "id": "q%d" % i,
            "target": name,
            "text": "hi",
        })
        assert ticket["queued"] and ticket["bot"] == "qwen4"
        assert "PROVIDER: qwen4\n" in lane._client.issues[-1]["body"]
        assert lane.complete("q%d" % i, confirmed=True)
    assert list((tmp_path / "in").iterdir()) == []


def test_busy_bot_is_not_doublebooked(lane):
    first = lane.submit({
        "id": "a",
        "target": "qwen",
        "text": "one",
    })
    second = lane.submit({
        "id": "b",
        "target": "qwen",
        "text": "two",
    })
    assert first["queued"] is True
    assert second["queued"] is False
    assert "busy" in second["reason"]


def test_deepseek_refuses_legal_text(lane):
    ticket = lane.submit({
        "id": "c",
        "target": "deepseek",
        "text": "review this legal contract please",
    })
    assert ticket["queued"] is False
    assert "disabled" in ticket["reason"]


def test_oversize_refused(lane):
    ticket = lane.submit({
        "id": "d",
        "target": "qwen",
        "text": "x" * 36001,
    })
    assert ticket["queued"] is False
    assert "char cap" in ticket["reason"]


def test_collect_does_not_release_issue_lock(lane, tmp_path):
    lane.submit({
        "id": "e",
        "target": "qwen",
        "text": "go",
    })
    os.makedirs(lane._outbox, exist_ok=True)
    with open(
        os.path.join(lane._outbox, "e.reply"),
        "w",
    ) as handle:
        handle.write("the answer")
    reply = lane.collect("e")

    assert reply == "the answer"
    assert os.path.exists(
        os.path.join(lane._running, "qwen4.lock")
    )
    assert lane.complete("e", confirmed=True)


def test_folder_lane_feeds_the_one_queue(tmp_path, config):
    config = dict(config)
    config["watcher"] = {
        "inbox": str(tmp_path / "inbox"),
        "processed": str(tmp_path / "processed"),
        "quarantine": str(tmp_path / "quarantine"),
        "debounce_seconds": 0.01,
    }
    queue = JobQueue()
    ledger = Ledger(
        str(tmp_path / "ledger.jsonl")
    )
    lane = FolderWatchLane(
        config,
        queue,
        ledger,
    )
    os.makedirs(tmp_path / "inbox", exist_ok=True)
    (
        tmp_path / "inbox" / "j.json"
    ).write_text(
        '{"id": "f1", "text": "job"}'
    )

    assert lane.poll_once() == 1
    assert queue.depth() == 1
    assert queue.pop()["id"] == "f1"
