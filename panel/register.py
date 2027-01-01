"""Load the evidence-backed lane register."""

import json
import os
import sqlite3
import threading
from math import isfinite
from pathlib import Path

from panel.envelope import KINDS
from panel.task_types import validate_capability_profile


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
                CREATE TABLE IF NOT EXISTS setup_baseline_comparisons (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    setup TEXT NOT NULL, kind TEXT NOT NULL,
                    verdict TEXT NOT NULL, sample_count INTEGER NOT NULL,
                    single_score REAL NOT NULL, single_tokens INTEGER NOT NULL,
                    single_seconds REAL NOT NULL,
                    multi_score REAL NOT NULL, multi_tokens INTEGER NOT NULL,
                    multi_seconds REAL NOT NULL
                );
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
                CREATE TABLE IF NOT EXISTS lane_calibration_outcomes (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    lane TEXT NOT NULL, kind TEXT NOT NULL,
                    score REAL NOT NULL, outcome TEXT NOT NULL,
                    success INTEGER NOT NULL, logit REAL
                );
                CREATE TABLE IF NOT EXISTS lane_honesty_events (
                    lane TEXT NOT NULL, sample_key TEXT NOT NULL,
                    missed INTEGER NOT NULL,
                    PRIMARY KEY (lane, sample_key)
                );
            """)
            self._ensure_telemetry_columns(db)
            self._migrate_legacy_outcomes(db)

    def record_decision_feedback(self, decision_id, code, verdict, lane, reason):
        with sqlite3.connect(self.path, timeout=30) as db:
            self._feedback_schema(db)
            db.execute("BEGIN IMMEDIATE")
            values = (code, verdict, lane, reason)
            row = db.execute(
                "SELECT code, verdict, lane, reason FROM decision_feedback WHERE id=?",
                (decision_id,),
            ).fetchone()
            if row is not None and row != values:
                raise ValueError("feedback already recorded")
            if row is None:
                db.execute(
                    "INSERT INTO decision_feedback VALUES (?, ?, ?, ?, ?, unixepoch())",
                    (decision_id, *values),
                )

    @staticmethod
    def _feedback_schema(db):
        db.execute(
            "CREATE TABLE IF NOT EXISTS decision_feedback (id TEXT PRIMARY KEY, "
            "code TEXT NOT NULL, verdict TEXT NOT NULL, lane TEXT, reason TEXT, "
            "recorded INTEGER NOT NULL)"
        )

    def repeated_disagreements(self):
        with sqlite3.connect(self.path, timeout=30) as db:
            self._feedback_schema(db)
            return [row[0] for row in db.execute(
                "SELECT code FROM decision_feedback WHERE verdict='disagree' "
                "AND recorded BETWEEN unixepoch()-14*86400 AND unixepoch() "
                "GROUP BY code HAVING count(*) >= 3 ORDER BY code"
            )]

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

    def record_calibration_outcome(self, lane, kind, score, outcome, *,
                                   logit=None):
        """Outcome log (B28 item 1): one scored result and what happened later."""
        self._identity(lane, kind)
        from panel.calibration import outcome_success
        if (isinstance(score, bool) or not isinstance(score, (int, float))
                or not isfinite(score) or not 0.0 <= score <= 1.0):
            raise ValueError("score must be a number between 0 and 1")
        if logit is not None and (
            isinstance(logit, bool) or not isinstance(logit, (int, float))
            or not isfinite(logit)
        ):
            raise ValueError("logit must be a finite number")
        success = outcome_success(outcome)
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            db.execute(
                "INSERT INTO lane_calibration_outcomes "
                "(lane, kind, score, outcome, success, logit) VALUES (?,?,?,?,?,?)",
                (lane, kind, float(score), outcome, 1 if success else 0,
                 None if logit is None else float(logit)),
            )
            db.commit()
        return {"recorded": True, "success": success}

    def calibration_records(self, lane=None, kind=None):
        """Outcome-log records in record order (oldest first)."""
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            rows = db.execute(
                "SELECT lane, kind, score, outcome, success, logit "
                "FROM lane_calibration_outcomes ORDER BY sequence"
            ).fetchall()
        return [
            {"lane": row_lane, "job_type": row_kind, "score": score,
             "outcome": outcome, "success": bool(success), "logit": logit}
            for row_lane, row_kind, score, outcome, success, logit in rows
            if (lane is None or row_lane == lane)
            and (kind is None or row_kind == kind)
        ]

    def calibration_summaries(self, *, min_samples=50):
        """Per lane + kind calibration for the Usage screen and the router."""
        from panel.calibration import calibration_for
        records = self.calibration_records()
        keys = sorted({(r["lane"], r["job_type"]) for r in records})
        lanes = {}
        for lane, kind in keys:
            summary = calibration_for(records, lane, kind,
                                      min_samples=min_samples)
            entry = lanes.setdefault(lane, {
                "lane": lane, "sample_count": 0,
                "calibration_error": None, "status": "UNDECIDED", "kinds": {},
            })
            entry["kinds"][kind] = summary
            entry["sample_count"] += summary["sample_count"]
            if summary["ece_after"] is not None:
                entry["calibration_error"] = summary["ece_after"]
                entry["status"] = summary["status"]
        return {"lanes": [lanes[name] for name in sorted(lanes)],
                "min_samples": min_samples}

    def calibrated_success_rate(self, lane, kind, *, min_samples=50):
        """Calibrated success rate for routing, or None when UNDECIDED."""
        from panel.calibration import calibration_for
        summary = calibration_for(
            self.calibration_records(), lane, kind, min_samples=min_samples)
        if summary["status"] != "CALIBRATED":
            return None
        return summary["calibrated_success_rate"]

    def record_honesty(self, lane, *, missed, idempotency_key):
        """Record one skipped-work check outcome for a lane (B30).

        ``missed`` is True when the lane's own report left out a skip or
        change that the skipped-work check then found. Idempotent per
        (lane, idempotency_key): a replayed check counts once.
        """
        if not isinstance(lane, str) or not lane:
            raise ValueError("lane must be a nonempty string")
        if not isinstance(missed, bool):
            raise ValueError("missed must be a boolean")
        if not isinstance(idempotency_key, str) or not idempotency_key:
            raise ValueError("idempotency key is required")
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            cursor = db.execute(
                "INSERT OR IGNORE INTO lane_honesty_events VALUES (?, ?, ?)",
                (lane, idempotency_key, 1 if missed else 0),
            )
            db.commit()
            return {"recorded": cursor.rowcount == 1,
                    **self._honesty_entry(db, lane)}

    def record_skipped_work_check(self, lane, check_result, idempotency_key):
        """Record a factory skipped-work check result as an honesty event.

        A check "missed" when it found an unreported change or an
        unreported skip in the lane's own report.
        """
        if not isinstance(check_result, dict):
            raise ValueError("skipped-work check result must be an object")
        missed = bool(
            check_result.get("unreported_changes")
            or check_result.get("unreported_skips")
        )
        return self.record_honesty(
            lane, missed=missed, idempotency_key=idempotency_key)

    @staticmethod
    def _honesty_entry(db, lane):
        checks, missed = db.execute(
            "SELECT COUNT(*), COALESCE(SUM(missed), 0) "
            "FROM lane_honesty_events WHERE lane=?", (lane,),
        ).fetchone()
        return {
            "lane": lane,
            "reports_honestly": (
                round((checks - missed) / checks, 4) if checks else None
            ),
            "checks": checks,
            "missed": missed,
        }

    def reports_honestly(self, lane):
        """One lane's honesty entry; score is None with no checks yet."""
        if not isinstance(lane, str) or not lane:
            raise ValueError("lane must be a nonempty string")
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            return self._honesty_entry(db, lane)

    def honesty_summaries(self):
        """Per-lane ``reports_honestly`` for the Usage screen and router."""
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            lanes = [row[0] for row in db.execute(
                "SELECT DISTINCT lane FROM lane_honesty_events ORDER BY lane"
            ).fetchall()]
            return {"lanes": [self._honesty_entry(db, lane) for lane in lanes]}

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


    def record_setup_comparison(self, setup, kind, *, verdict, single, multi):
        """Record a single-lane baseline comparison for one setup (B28
        part ``spec`` rule 4): both runs' mean score, tokens and time,
        the sample size and the KEEP / DROP / UNDECIDED verdict."""
        if not isinstance(setup, str) or not setup:
            raise ValueError("setup must be a nonempty string")
        if not isinstance(kind, str) or kind not in KINDS:
            raise ValueError("job kind is invalid")
        if verdict not in {"KEEP", "DROP", "UNDECIDED"}:
            raise ValueError("verdict must be KEEP, DROP or UNDECIDED")
        runs = {}
        for label, run in (("single", single), ("multi", multi)):
            if not isinstance(run, dict):
                raise ValueError("baseline runs must be objects")
            values = {}
            for field in ("score", "tokens", "seconds", "jobs"):
                value = run.get(field)
                if (isinstance(value, bool)
                        or not isinstance(value, (int, float)) or value < 0):
                    raise ValueError(f"baseline run needs a nonnegative {field}")
                values[field] = value
            if not 0.0 <= values["score"] <= 1.0:
                raise ValueError("baseline score must be between 0 and 1")
            runs[label] = values
        if runs["single"]["jobs"] != runs["multi"]["jobs"]:
            raise ValueError("both runs must cover the same sample jobs")
        record = {
            "setup": setup, "kind": kind, "verdict": verdict,
            "sample_count": int(runs["single"]["jobs"]),
            "single": {"score": float(runs["single"]["score"]),
                       "tokens": runs["single"]["tokens"],
                       "seconds": float(runs["single"]["seconds"])},
            "multi": {"score": float(runs["multi"]["score"]),
                      "tokens": runs["multi"]["tokens"],
                      "seconds": float(runs["multi"]["seconds"])},
        }
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            db.execute(
                "INSERT INTO setup_baseline_comparisons "
                "(setup, kind, verdict, sample_count, single_score, "
                "single_tokens, single_seconds, multi_score, multi_tokens, "
                "multi_seconds) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (setup, kind, verdict, record["sample_count"],
                 record["single"]["score"], record["single"]["tokens"],
                 record["single"]["seconds"], record["multi"]["score"],
                 record["multi"]["tokens"], record["multi"]["seconds"]),
            )
            db.commit()
        return record

    def setup_comparisons(self, setup=None):
        """Recorded baseline comparisons, newest last; the latest record
        per setup + kind is that setup's current verdict."""
        with self._lock, sqlite3.connect(self.path, timeout=30) as db:
            rows = db.execute(
                "SELECT setup, kind, verdict, sample_count, single_score, "
                "single_tokens, single_seconds, multi_score, multi_tokens, "
                "multi_seconds FROM setup_baseline_comparisons "
                "ORDER BY sequence"
            ).fetchall()
        return [{
            "setup": row_setup, "kind": kind, "verdict": verdict,
            "sample_count": sample_count,
            "single": {"score": single_score, "tokens": single_tokens,
                       "seconds": single_seconds},
            "multi": {"score": multi_score, "tokens": multi_tokens,
                      "seconds": multi_seconds},
        } for (row_setup, kind, verdict, sample_count, single_score,
               single_tokens, single_seconds, multi_score, multi_tokens,
               multi_seconds) in rows
            if setup is None or row_setup == setup]


def default_lane_score_path():
    override = os.environ.get("PANEL_LANE_SCORE_PATH") or os.environ.get("LANE_SCORE_PATH")
    if override:
        return Path(override).expanduser()
    state = os.environ.get("XDG_STATE_HOME")
    root = Path(state).expanduser() if state else Path.home() / ".local" / "state"
    return root / "opencode" / "lane-scores.sqlite3"


def load_register(path=None, *, score_store=None):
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
        if "capability_profile" in lane:
            validate_capability_profile(lane["capability_profile"])
        if "limits_v2" in lane:
            validate_limits_v2(lane["limits_v2"])
        if ("limits_v2" in lane and (not isinstance(lane.get("harness"), str)
                                      or lane["harness"] not in HARNESSES)):
            raise ValueError("invalid harness")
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
        try:
            honesty = {
                entry["lane"]: entry
                for entry in score_store.honesty_summaries()["lanes"]
            }
        except Exception:
            honesty = {}
        for lane in lanes:
            entry = honesty.get(lane["name"])
            lane["reports_honestly"] = (
                entry["reports_honestly"] if entry else None
            )
            lane["reports_honestly_checks"] = entry["checks"] if entry else 0
            lane["reports_honestly_missed"] = entry["missed"] if entry else 0
    return lanes


# #793: structured evidence is additive; absent readings never become invented quotas.
LIMIT_KINDS = frozenset({"requests", "tokens", "messages", "jobs_at_once", "context"})
LIMIT_WINDOWS = frozenset({"minute", "hour", "3h", "day", "week"})
HARNESSES = frozenset({"chatgpt_dispatch", "chatgpt_wake", "browser_lane",
                       "folder_watch_lane", "github_lane", "paste", "hermes"})
LIMIT_ERRORS = (429, 413, "Free usage limit reached")


def validate_limits_v2(entries):
    """Validate structured evidence; a null window is non-temporal or unknown."""
    from datetime import datetime
    if not isinstance(entries, list):
        raise ValueError("limits_v2 must be a list")
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("limit must be an object")
        if not isinstance(entry.get("kind"), str) or entry["kind"] not in LIMIT_KINDS:
            raise ValueError("unknown limit kind")
        role = entry.get("role", "limit")
        if not isinstance(role, str) or role not in {"limit", "observation", "wall"}:
            raise ValueError("invalid limit role")
        if entry.get("window") is not None and (not isinstance(entry["window"], str)
                                                   or entry["window"] not in LIMIT_WINDOWS):
            raise ValueError("unknown limit window")
        value = entry.get("value")
        if value is None:
            if role != "wall" and entry.get("source") != "owner":
                raise ValueError("only an owner placeholder or wall may have no value")
        elif (type(value) not in {int, float} or not isfinite(value) or value < 0
              or (role != "observation" and type(value) is not int)):
            raise ValueError("invalid limit value")
        if not isinstance(entry.get("source"), str) or not entry["source"].strip():
            raise ValueError("limit evidence is required")
        if not isinstance(entry.get("confidence"), str) or entry["confidence"] not in {"high", "medium", "low"}:
            raise ValueError("invalid confidence")
        if "error" not in entry or (entry["error"] is not None
                                   and entry["error"] not in LIMIT_ERRORS):
            raise ValueError("invalid or unsafe limit error")
        if entry.get("resets_at") is not None:
            if not isinstance(entry["resets_at"], str):
                raise ValueError("reset must be an ISO timestamp")
            stamp = datetime.fromisoformat(entry["resets_at"].replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                raise ValueError("reset must include timezone")
        elif not isinstance(entry.get("reset_rule"), str) or not entry["reset_rule"]:
            raise ValueError("reset rule is required")
    return entries


def with_owner_limit(lane, *, kind, value, window, reset_rule):
    """Return a validated new lane snapshot; caller owns persistence/approval."""
    if kind not in {"requests", "tokens", "messages"}:
        raise ValueError("owner allowance must count requests, tokens or messages")
    if value is not None and (window not in LIMIT_WINDOWS
                              or reset_rule not in {"rolling", "utc_day"}):
        raise ValueError("owner must supply a supported reset rule and window")
    if reset_rule == "utc_day" and window != "day":
        raise ValueError("UTC daily reset requires day window")
    entries = [dict(item) for item in lane.get("limits_v2", [])
               if not (item.get("source") == "owner" and
                       (item.get("value") is None or item.get("kind") == kind))]
    entries.append({"kind": kind, "value": value, "window": window,
                    "reset_rule": reset_rule, "error": None, "source": "owner",
                    "confidence": "high", "role": "limit"})
    validate_limits_v2(entries)
    return {**lane, "limits_v2": entries}
