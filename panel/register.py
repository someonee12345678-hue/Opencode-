"""Load the evidence-backed lane register."""

import json
import os
import sqlite3
import threading
from pathlib import Path

from panel.envelope import KINDS


OUTCOME_SCORES = {
    "merged_as_is": 1.0,
    "merged_after_changes": 0.5,
    "closed": 0.0,
}


class LaneScoreStore:
    """Durable, idempotent per-lane/per-kind lifecycle outcomes."""

    def __init__(self, path=None):
        self.path = Path(path) if path is not None else default_lane_score_path()
        self._lock = threading.RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path, timeout=30) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS lane_score_baselines (
                    lane TEXT NOT NULL, kind TEXT NOT NULL, reference TEXT NOT NULL,
                    head TEXT NOT NULL, PRIMARY KEY (lane, kind, reference)
                );
                CREATE TABLE IF NOT EXISTS lane_score_outcomes (
                    lane TEXT NOT NULL, kind TEXT NOT NULL, outcome_key TEXT NOT NULL,
                    outcome TEXT NOT NULL, score REAL NOT NULL,
                    PRIMARY KEY (lane, kind, outcome_key)
                );
            """)

    @staticmethod
    def _identity(lane, kind):
        if not isinstance(lane, str) or not lane:
            raise ValueError("lane must be a nonempty string")
        if not isinstance(kind, str) or kind not in KINDS:
            raise ValueError("job kind is invalid")

    def set_baseline(self, lane, kind, reference, head):
        self._identity(lane, kind)
        if not isinstance(reference, str) or not reference or not isinstance(head, str) or not head:
            raise ValueError("baseline reference and head are required")
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            db.execute(
                "INSERT OR IGNORE INTO lane_score_baselines VALUES (?, ?, ?, ?)",
                (lane, kind, reference, head),
            )
            row = db.execute(
                "SELECT head FROM lane_score_baselines WHERE lane=? AND kind=? AND reference=?",
                (lane, kind, reference),
            ).fetchone()
            return {"recorded": row[0] == head, "head": row[0]}

    def baseline(self, lane, kind, reference):
        self._identity(lane, kind)
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            row = db.execute(
                "SELECT head FROM lane_score_baselines WHERE lane=? AND kind=? AND reference=?",
                (lane, kind, reference),
            ).fetchone()
        return row[0] if row else None

    def record(self, lane, kind, outcome, idempotency_key, **_metadata):
        self._identity(lane, kind)
        if outcome not in OUTCOME_SCORES:
            raise ValueError("unknown merge outcome")
        if not isinstance(idempotency_key, str) or not idempotency_key:
            raise ValueError("idempotency key is required")
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute(
                "SELECT score FROM lane_score_outcomes WHERE lane=? AND kind=? AND outcome_key=?",
                (lane, kind, idempotency_key),
            ).fetchone()
            if old:
                row = db.execute(
                    "SELECT AVG(score) FROM lane_score_outcomes WHERE lane=? AND kind=?",
                    (lane, kind),
                ).fetchone()
                return {"recorded": False, "score": float(row[0])}
            score = OUTCOME_SCORES[outcome]
            db.execute(
                "INSERT INTO lane_score_outcomes VALUES (?, ?, ?, ?, ?)",
                (lane, kind, idempotency_key, outcome, score),
            )
            value = db.execute(
                "SELECT AVG(score) FROM lane_score_outcomes WHERE lane=? AND kind=?",
                (lane, kind),
            ).fetchone()[0]
            return {"recorded": True, "score": float(value)}

    def score(self, lane, kind):
        self._identity(lane, kind)
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            row = db.execute(
                "SELECT AVG(score) FROM lane_score_outcomes WHERE lane=? AND kind=?",
                (lane, kind),
            ).fetchone()
        return float(row[0]) if row and row[0] is not None else 0.5


def default_lane_score_path():
    override = os.environ.get("PANEL_LANE_SCORE_PATH") or os.environ.get("LANE_SCORE_PATH")
    if override:
        return Path(override).expanduser()
    state = os.environ.get("XDG_STATE_HOME")
    root = Path(state).expanduser() if state else Path.home() / ".local" / "state"
    return root / "opencode" / "lane-scores.sqlite3"


def load_register(path=None):
    path = Path(path) if path is not None else Path(__file__).with_name("register.json")
    with path.open(encoding="utf-8") as source:
        lanes = json.load(source)["lanes"]
    names = set()
    for lane in lanes:
        name = lane["name"]
        if not isinstance(name, str) or not name or name in names:
            raise ValueError("lane names must be unique nonempty strings")
        names.add(name)
        if not isinstance(lane["on"], bool) or not isinstance(lane["kid_safe"], bool):
            raise ValueError("lane switches must be boolean")
        if not isinstance(lane["automatic"], bool):
            raise ValueError("automatic must be boolean")
        if not isinstance(lane.get("owner_only", False), bool):
            raise ValueError("owner_only must be boolean")
        if set(lane["capabilities"]) != KINDS or any(
            value not in {"strong", "ok", "weak", "unknown"}
            for value in lane["capabilities"].values()
        ):
            raise ValueError("invalid capability cells")
    return lanes
