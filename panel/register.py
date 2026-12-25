"""Load the evidence-backed lane register."""

import json
import time
import os
import sqlite3
import threading
from math import isfinite
from pathlib import Path

from panel.envelope import KINDS


OUTCOME_SCORES = {
    "merged_as_is": 1.0,
    "merged_after_changes": 0.5,
    "closed": 0.0,
}
DEFAULT_SCORE_WINDOW = 50
_LEDGER_OUTCOME_SCORES = {"passed": 1.0, "failed": 0.0}
_MEASUREMENT_FIELDS = {
    "duration_seconds", "reported_tokens", "reported_requests", "retries",
}


def _validated_measurement(measurement):
    if measurement is None:
        measurement = {}
    if not isinstance(measurement, dict) or set(measurement) - _MEASUREMENT_FIELDS:
        raise ValueError("invalid measurement fields")
    values = []
    for name in ("duration_seconds", "reported_tokens", "reported_requests", "retries"):
        value = measurement.get(name, "unknown")
        if value == "unknown":
            values.append(None)
        elif name == "duration_seconds":
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not isfinite(value) or value < 0):
                raise ValueError("invalid measurement value")
            values.append(float(value))
        elif type(value) is int and value >= 0:
            values.append(value)
        else:
            raise ValueError("invalid measurement value")
    return tuple(values)


class LaneScoreStore:
    """Durable, idempotent per-lane/per-kind lifecycle outcomes."""

    def __init__(self, path=None, *, window_size=DEFAULT_SCORE_WINDOW):
        if type(window_size) is not int or window_size < 1:
            raise ValueError("window_size must be a positive integer")
        self.path = Path(path) if path is not None else default_lane_score_path()
        self.window_size = window_size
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
                CREATE TABLE IF NOT EXISTS lane_score_samples (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    lane TEXT NOT NULL, kind TEXT NOT NULL, source TEXT NOT NULL,
                    sample_key TEXT NOT NULL, outcome TEXT NOT NULL, score REAL NOT NULL,
                    duration_seconds REAL, reported_tokens INTEGER,
                    reported_requests INTEGER, retries INTEGER,
                    UNIQUE (lane, kind, source, sample_key)
                );
                CREATE TABLE IF NOT EXISTS lane_measurement_events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    lane TEXT NOT NULL, kind TEXT NOT NULL, sample_key TEXT NOT NULL,
                    outcome TEXT NOT NULL, duration_seconds REAL, reported_tokens INTEGER,
                    reported_requests INTEGER, retries INTEGER,
                    UNIQUE (lane, kind, sample_key)
                );
                CREATE TABLE IF NOT EXISTS lane_merge_readiness (
                    lane TEXT PRIMARY KEY,
                    marked_ready INTEGER NOT NULL,
                    merged_clean INTEGER NOT NULL
                );
            """)
            self._ensure_telemetry_columns(db)
            self._migrate_legacy_outcomes(db)

    @staticmethod
    def _ensure_telemetry_columns(db):
        columns = {row[1] for row in db.execute("PRAGMA table_info(lane_score_samples)")}
        for name, sql_type in (
            ("duration_seconds", "REAL"),
            ("reported_tokens", "INTEGER"),
            ("reported_requests", "INTEGER"),
            ("retries", "INTEGER"),
        ):
            if name not in columns:
                db.execute(f"ALTER TABLE lane_score_samples ADD COLUMN {name} {sql_type}")

    @staticmethod
    def _migrate_legacy_outcomes(db):
        """Make scores written by earlier factory versions visible to the window."""
        rows = db.execute(
            "SELECT lane, kind, outcome_key, outcome, score FROM lane_score_outcomes"
        ).fetchall()
        db.executemany(
            "INSERT OR IGNORE INTO lane_score_samples "
            "(lane, kind, source, sample_key, outcome, score) VALUES (?, ?, ?, ?, ?, ?)",
            [(lane, kind, "factory_merge", key, outcome, score)
             for lane, kind, key, outcome, score in rows],
        )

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
            if old is None:
                score = OUTCOME_SCORES[outcome]
                db.execute(
                    "INSERT INTO lane_score_outcomes VALUES (?, ?, ?, ?, ?)",
                    (lane, kind, idempotency_key, outcome, score),
                )
                db.execute(
                    "INSERT OR IGNORE INTO lane_score_samples "
                    "(lane, kind, source, sample_key, outcome, score) "
                    "VALUES (?, ?, 'factory_merge', ?, ?, ?)",
                    (lane, kind, idempotency_key, outcome, score),
                )
            return {
                "recorded": old is None,
                "score": self._rolling_score(db, lane, kind),
            }

    def record_observation(self, lane, kind, outcome, idempotency_key, *,
                           source="router_ledger", measurement=None):
        """Record a bounded, idempotent runtime pass/fail observation."""
        self._identity(lane, kind)
        if source != "router_ledger":
            raise ValueError("unknown measurement source")
        if outcome not in {*_LEDGER_OUTCOME_SCORES, "unknown"}:
            raise ValueError("unknown measurement outcome")
        if not isinstance(idempotency_key, str) or not idempotency_key:
            raise ValueError("idempotency key is required")
        metrics = _validated_measurement(measurement)
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            db.execute("BEGIN IMMEDIATE")
            telemetry = db.execute(
                "INSERT OR IGNORE INTO lane_measurement_events "
                "(lane, kind, sample_key, outcome, duration_seconds, reported_tokens, "
                "reported_requests, retries) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (lane, kind, idempotency_key, outcome, *metrics),
            )
            if outcome in _LEDGER_OUTCOME_SCORES:
                score = _LEDGER_OUTCOME_SCORES[outcome]
                db.execute(
                    "INSERT OR IGNORE INTO lane_score_samples "
                    "(lane, kind, source, sample_key, outcome, score, duration_seconds, "
                    "reported_tokens, reported_requests, retries) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (lane, kind, source, idempotency_key, outcome, score, *metrics),
                )
            return {
                "recorded": telemetry.rowcount == 1,
                "score": self._rolling_score(db, lane, kind),
            }

    def ingest_ledger(self, path):
        """Import sanitized terminal observations from the panel routing ledger."""
        imported = duplicates = skipped = 0
        try:
            source = Path(path).open(encoding="utf-8")
        except OSError:
            return {"available": False, "imported": 0, "duplicates": 0, "skipped": 0}
        try:
            with source:
                for line in source:
                    try:
                        record = json.loads(line)
                        if not isinstance(record, dict):
                            raise ValueError
                        if record.get("event") != "lane_measurement":
                            continue
                        if record.get("privacy") not in {"public", "micah"}:
                            skipped += 1
                            continue
                        lane, kind, key, outcome = (
                            record.get("lane"), record.get("kind"),
                            record.get("reference"), record.get("error"),
                        )
                        if outcome not in {*_LEDGER_OUTCOME_SCORES, "unknown"}:
                            raise ValueError("unknown measurement outcome")
                        result = self.record_observation(
                            lane, kind, outcome, key, measurement=record.get("measurement"),
                        )
                    except (TypeError, ValueError, KeyError, json.JSONDecodeError):
                        skipped += 1
                        continue
                    if result["recorded"]:
                        imported += 1
                    else:
                        duplicates += 1
        except (OSError, UnicodeError, sqlite3.Error):
            return {"available": False, "imported": imported,
                    "duplicates": duplicates, "skipped": skipped}
        return {
            "available": True, "imported": imported,
            "duplicates": duplicates, "skipped": skipped,
        }

    def _rolling_rows(self, db, lane, kind):
        return db.execute(
            "SELECT source, score, duration_seconds, reported_tokens, "
            "reported_requests, retries FROM lane_score_samples "
            "WHERE lane=? AND kind=? ORDER BY sequence DESC LIMIT ?",
            (lane, kind, self.window_size),
        ).fetchall()

    def _rolling_telemetry_rows(self, db, lane, kind):
        return db.execute(
            "SELECT outcome, duration_seconds, reported_tokens, "
            "reported_requests, retries FROM lane_measurement_events "
            "WHERE lane=? AND kind=? ORDER BY sequence DESC LIMIT ?",
            (lane, kind, self.window_size),
        ).fetchall()

    def _rolling_score(self, db, lane, kind):
        rows = self._rolling_rows(db, lane, kind)
        return (sum(row[1] for row in rows) / len(rows)) if rows else 0.5

    def summary(self, lane, kind):
        self._identity(lane, kind)
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            score_rows = self._rolling_rows(db, lane, kind)
            telemetry_rows = self._rolling_telemetry_rows(db, lane, kind)
        if not score_rows and not telemetry_rows:
            return None
        sources = {row[0] for row in score_rows}
        if telemetry_rows:
            sources.add("router_ledger")
        def total(index):
            values = [row[index] for row in telemetry_rows if row[index] is not None]
            return sum(values) if values else "unknown"

        durations = [row[1] for row in telemetry_rows if row[1] is not None]
        return {
            "lane": lane,
            "kind": kind,
            "score": (
                sum(row[1] for row in score_rows) / len(score_rows)
                if score_rows else "unknown"
            ),
            "sample_count": len(score_rows),
            "window_size": self.window_size,
            "source": next(iter(sources)) if len(sources) == 1 else "mixed",
            "duration_seconds": sum(durations) if durations else "unknown",
            "duration_seconds_mean": sum(durations) / len(durations) if durations else "unknown",
            "duration_samples": len(durations),
            "reported_tokens": total(2),
            "reported_tokens_samples": sum(row[2] is not None for row in telemetry_rows),
            "reported_requests": total(3),
            "reported_requests_samples": sum(row[3] is not None for row in telemetry_rows),
            "retries": total(4),
            "retries_samples": sum(row[4] is not None for row in telemetry_rows),
        }

    def summaries(self):
        """Return recent, privacy-safe lane/kind measurements for reporting."""
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            pairs = db.execute(
                "SELECT lane, kind FROM lane_score_samples "
                "UNION SELECT lane, kind FROM lane_measurement_events ORDER BY lane, kind"
            ).fetchall()
        return [summary for lane, kind in pairs
                if (summary := self.summary(lane, kind)) is not None]

    def score(self, lane, kind):
        self._identity(lane, kind)
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            rows = self._rolling_rows(db, lane, kind)
        return sum(row[1] for row in rows) / len(rows) if rows else 0.5

    def record_merge_readiness(self, lane, *, merged_without_fix_rounds):
        """Count one marked-ready PR outcome for the merge-readiness rate."""
        if not isinstance(lane, str) or not lane:
            raise ValueError("lane must be a nonempty string")
        if not isinstance(merged_without_fix_rounds, bool):
            raise ValueError("merged_without_fix_rounds must be a boolean")
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            db.execute(
                "INSERT INTO lane_merge_readiness VALUES (?, 1, ?) "
                "ON CONFLICT(lane) DO UPDATE SET "
                "marked_ready = marked_ready + 1, "
                "merged_clean = merged_clean + excluded.merged_clean",
                (lane, 1 if merged_without_fix_rounds else 0),
            )
            db.commit()

    def merge_readiness(self):
        """Per-lane rate of marked-ready PRs that merged with no fix rounds."""
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            rows = db.execute(
                "SELECT lane, marked_ready, merged_clean "
                "FROM lane_merge_readiness ORDER BY lane"
            ).fetchall()
        return {"lanes": [{
            "lane": lane,
            "marked_ready": marked_ready,
            "merged_without_fix_rounds": merged_clean,
            "rate": round(merged_clean / marked_ready, 4) if marked_ready else None,
        } for lane, marked_ready, merged_clean in rows]}


def default_lane_score_path():
    override = os.environ.get("PANEL_LANE_SCORE_PATH") or os.environ.get("LANE_SCORE_PATH")
    if override:
        return Path(override).expanduser()
    state = os.environ.get("XDG_STATE_HOME")
    root = Path(state).expanduser() if state else Path.home() / ".local" / "state"
    return root / "opencode" / "lane-scores.sqlite3"


def lane_overrides_path():
    """The phone's own lane-health file (written by Hermes's lane watch), if any."""
    override = os.environ.get("OPENCODE_LANE_OVERRIDES")
    if override:
        return Path(override).expanduser()
    jobs_db = os.environ.get("OPENCODE_JOBS_DB")
    if jobs_db:
        return Path(jobs_db).expanduser().with_name("lane-overrides.json")
    return Path.home() / ".local" / "state" / "opencode-jobs" / "lane-overrides.json"


_OVERRIDE_NOTIFIED = set()


def _override_notify_once(key, text):
    """Tell Micah once per damaged-file state; never let telling break the read."""
    if key in _OVERRIDE_NOTIFIED:
        return
    _OVERRIDE_NOTIFIED.add(key)
    try:
        from panel.hermes_link import common
        common.notify("Lane pause file damaged", text)
    except Exception:
        pass


def _read_overrides_file(path):
    """(data, raw) for a readable overrides file, else (None, None)."""
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, ValueError):
        return None, None
    return (data, raw) if isinstance(data, dict) else (None, None)


def apply_lane_overrides(lanes, path=None, *, now=None):
    """Pause lanes that are out of allowance or broken right now.

    The overrides file can only switch a lane OFF (never on), so a stale or edited
    file can never turn on a lane Micah switched off. Each entry may carry an
    "until" date (YYYY-MM-DD); after that day the pause lapses by itself.

    Fail closed: every good read refreshes a backup copy next to the file. If the
    file itself is unreadable (cut off mid-write, damaged), the last good copy is
    used instead and Micah is told once — a broken file never switches a paused
    lane back on.
    """
    path = Path(path) if path is not None else lane_overrides_path()
    backup = path.with_name(path.name + ".bak")
    data, raw = _read_overrides_file(path)
    if data is not None:
        try:
            old = backup.read_text(encoding="utf-8") if backup.exists() else None
            if old != raw:
                backup.write_text(raw, encoding="utf-8")
        except OSError:
            pass
    else:
        data, _ = _read_overrides_file(backup)
        if data is not None:
            _override_notify_once(
                "backup:" + str(path),
                "The lane pause file %s is damaged, so the last good copy is in use; "
                "paused lanes stay paused." % path.name)
        elif path.exists():
            _override_notify_once(
                "damaged:" + str(path),
                "The lane pause file %s is damaged and no good copy exists; "
                "no pauses could be read from it." % path.name)
            return lanes
        else:
            return lanes
    paused = data.get("paused") if isinstance(data, dict) else None
    if not isinstance(paused, dict):
        return lanes
    today = time.strftime("%Y-%m-%d", time.localtime(now if now is not None else time.time()))
    for lane in lanes:
        entry = paused.get(lane["name"])
        if not isinstance(entry, dict):
            continue
        until = entry.get("until")
        if isinstance(until, str) and until and today >= until:
            continue
        until_ts = entry.get("until_ts")
        if isinstance(until_ts, (int, float)) and (now if now is not None else time.time()) >= until_ts:
            continue  # a circuit-breaker pause ran out: the lane gets tried again
        lane["on"] = False
        lane["paused"] = str(entry.get("why", "paused on this phone"))[:200]
    return lanes


def load_register(path=None, *, score_store=None, overrides=True):
    explicit = path is not None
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
    if score_store is not None:
        measurements = {}
        for item in score_store.summaries():
            measurements.setdefault(item["lane"], {})[item["kind"]] = {
                key: value for key, value in item.items()
                if key not in {"lane", "kind"}
            }
        for lane in lanes:
            if lane["name"] in measurements:
                lane["measurements"] = measurements[lane["name"]]
    if overrides and not explicit:
        apply_lane_overrides(lanes)
    return lanes
