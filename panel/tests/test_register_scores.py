from panel.tests.test_panel import fixture_register
from uuid import uuid4

from panel.register import LaneScoreStore, load_register
from panel.router import Router


class Ledger:
    def append(self, **_record):
        pass


def _job(kind):
    return {
        "version": "adapter/1",
        "id": str(uuid4()),
        "kind": kind,
        "target": "any",
        "privacy": "public",
        "payload": {},
        "payload_ref": None,
        "priority": 5,
        "idempotency_key": str(uuid4()),
        "deadline": None,
        "approval": "none",
        "reply_to": "queue",
        "created": "2026-01-01T00:00:00Z",
    }


def test_persisted_merge_ready_score_routes_by_lane_and_job_kind(tmp_path):
    path = tmp_path / "lane-scores.sqlite"
    scores = LaneScoreStore(path)
    scores.record("factory", "code", "merged_as_is", "pr-1")
    scores.record("factory", "code", "merged_as_is", "pr-1")
    scores.record("copilot-agent", "code", "closed", "pr-2")

    restarted = LaneScoreStore(path)
    assert restarted.score("factory", "code") == 1.0
    assert restarted.score("factory", "chat") == 0.5
    assert Router(fixture_register(), Ledger(), score_store=restarted).route(
        _job("code"),
    ) == {"status": "selected", "lane": "factory"}
