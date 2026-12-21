"""Phone bridge lane rules and the unified folder gate."""

import json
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
    )


def test_unknown_target_is_refused_not_guessed(lane):
    ticket = lane.submit({
        "id": "j1",
        "target": "claude",
        "text": "hi",
    })
    assert ticket["queued"] is False
    assert "unknown target" in ticket["reason"]


def test_deepseek_gets_only_deepseek(lane, tmp_path):
    lane.submit({
        "id": "j2",
        "target": "deepseek",
        "text": "hello",
    })
    with open(tmp_path / "in" / "j2.json") as handle:
        payload = json.load(handle)
    assert payload["target"] == "deepseek"
    assert payload["voice"] == "owner"


def test_qwen_variants_all_land_on_qwen4(lane, tmp_path):
    for i, name in enumerate(
        ("qwen", "qwen4", "QWEN-4")
    ):
        lane2 = PhoneBridgeLane(
            str(tmp_path / "in"),
            str(tmp_path / "out"),
            str(tmp_path / "run"),
        )
        lock_path = tmp_path / "run" / "qwen4.lock"
        if lock_path.exists():
            lock_path.unlink()
        lane2.submit({
            "id": "q%d" % i,
            "target": name,
            "text": "hi",
        })
        with open(
            tmp_path / "in" / ("q%d.json" % i)
        ) as handle:
            payload = json.load(handle)
        assert payload["target"] == "qwen4"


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
    assert "legal" in ticket["reason"]


def test_oversize_refused(lane):
    ticket = lane.submit({
        "id": "d",
        "target": "deepseek",
        "text": "x" * 5000,
    })
    assert ticket["queued"] is False
    assert "char cap" in ticket["reason"]


def test_collect_releases_the_bot_lock(lane, tmp_path):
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
    with open(
        os.path.join(lane._outbox, "e.meta"),
        "w",
    ) as handle:
        json.dump({"bot": "qwen4"}, handle)

    reply = lane.collect("e")

    assert reply == "the answer"
    assert not os.path.exists(
        os.path.join(lane._running, "qwen4.lock")
    )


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
