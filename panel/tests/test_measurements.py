import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from panel.api import PanelData
from panel.ledger import Ledger
from panel.register import LaneScoreStore, load_register
from panel.router import Router
from panel.usage import LaneMeasurementUsage
from panel.tests.test_panel import available, job, lane


NOW = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)


class LaneMeasurementTests(unittest.TestCase):
    def test_factory_scores_use_a_bounded_rolling_window(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LaneScoreStore(Path(directory) / "scores.sqlite", window_size=2)
            store.record("factory", "code", "merged_as_is", "pr-1")
            store.record("factory", "code", "merged_after_changes", "pr-2")
            result = store.record("factory", "code", "closed", "pr-3")

            self.assertEqual(result["score"], 0.25)
            self.assertEqual(store.score("factory", "code"), 0.25)
            summary = store.summary("factory", "code")
            self.assertEqual(
                {key: summary[key] for key in (
                    "lane", "kind", "score", "sample_count", "window_size", "source",
                )},
                {"lane": "factory", "kind": "code", "score": 0.25,
                 "sample_count": 2, "window_size": 2, "source": "factory_merge"},
            )
            self.assertEqual(summary["reported_tokens"], "unknown")

    def test_ledger_ingestion_is_idempotent_and_excludes_kid_measurements(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger = root / "routing.jsonl"
            records = [
                {"event": "lane_measurement", "lane": "phone", "kind": "code",
                 "error": "passed", "reference": "job-1", "privacy": "public",
                 "measurement": {"duration_seconds": 1.25, "reported_tokens": 12,
                                 "reported_requests": 1, "retries": 0}},
                {"event": "lane_measurement", "lane": "phone", "kind": "code",
                 "error": "failed", "reference": "job-2", "privacy": "micah",
                 "measurement": {"duration_seconds": 2, "reported_tokens": "unknown",
                                 "reported_requests": "unknown", "retries": 1}},
                {"event": "lane_measurement", "lane": "phone", "kind": "code",
                 "error": "passed", "reference": "job-3", "privacy": "kid"},
                {"event": "decision", "lane": "phone", "kind": "code",
                 "error": "selected", "reference": "job-4", "privacy": "public"},
            ]
            ledger.write_text(
                "".join(json.dumps(item) + "\n" for item in records), encoding="utf-8",
            )
            store = LaneScoreStore(root / "scores.sqlite")

            self.assertEqual(store.ingest_ledger(ledger), {
                "available": True, "imported": 2, "duplicates": 0, "skipped": 1,
            })
            self.assertEqual(store.ingest_ledger(ledger), {
                "available": True, "imported": 0, "duplicates": 2, "skipped": 1,
            })
            self.assertEqual(store.score("phone", "code"), 0.5)
            summary = store.summary("phone", "code")
            self.assertEqual(summary["source"], "router_ledger")
            self.assertEqual(summary["duration_seconds"], 3.25)
            self.assertEqual(summary["reported_tokens"], 12)
            self.assertEqual(summary["reported_requests"], 1)
            self.assertEqual(summary["retries"], 1)

    def test_legacy_factory_outcomes_are_migrated(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scores.sqlite"
            with sqlite3.connect(path) as db:
                db.execute(
                    "CREATE TABLE lane_score_outcomes ("
                    "lane TEXT NOT NULL, kind TEXT NOT NULL, outcome_key TEXT NOT NULL, "
                    "outcome TEXT NOT NULL, score REAL NOT NULL, "
                    "PRIMARY KEY (lane, kind, outcome_key))"
                )
                db.execute(
                    "INSERT INTO lane_score_outcomes VALUES (?, ?, ?, ?, ?)",
                    ("factory", "code", "old-pr", "merged_as_is", 1.0),
                )

            store = LaneScoreStore(path)
            self.assertEqual(store.score("factory", "code"), 1.0)
            self.assertEqual(store.summary("factory", "code")["sample_count"], 1)

    def test_register_and_usage_publish_only_aggregated_measurements(self):
        with tempfile.TemporaryDirectory() as directory:
            store = LaneScoreStore(Path(directory) / "scores.sqlite")
            store.record("factory", "code", "merged_as_is", "pr-1")

            lanes = {lane["name"]: lane for lane in load_register(score_store=store)}
            self.assertEqual(lanes["factory"]["measurements"]["code"]["score"], 1.0)
            reading = LaneMeasurementUsage(store).readings()
            self.assertEqual(reading["measurements"], store.summaries())
            self.assertNotIn("pr-1", json.dumps(reading))

    def test_router_emits_real_telemetry_and_only_explicit_passes_score(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            ledger = Ledger(path / "routing.jsonl")
            scores = LaneScoreStore(path / "scores.sqlite")
            first = lane("first", backup="second")
            second = lane("second")
            router = Router([first, second], ledger, score_store=scores)

            result = router.route(
                job(),
                execute=lambda item, _: (
                    {"status": "failed", "retry_safe": True,
                     "usage": {"total_tokens": 7, "requests": 1}}
                    if item["name"] == "first"
                    else {"status": "done", "passed": True,
                          "usage": {"prompt_tokens": 5, "completion_tokens": 8,
                                    "requests": 1, "retries": 2}}
                ),
                allowance=available,
            )
            self.assertEqual(result["status"], "done")
            events = [
                json.loads(line) for line in (path / "routing.jsonl").read_text().splitlines()
                if json.loads(line)["event"] == "lane_measurement"
            ]
            self.assertEqual([item["error"] for item in events], ["failed", "passed"])
            self.assertEqual(events[0]["measurement"]["reported_tokens"], 7)
            self.assertEqual(events[1]["measurement"]["reported_tokens"], 13)
            self.assertEqual(events[1]["measurement"]["reported_requests"], 1)
            self.assertEqual(events[1]["measurement"]["retries"], 3)
            self.assertGreaterEqual(events[1]["measurement"]["duration_seconds"], 0)
            self.assertEqual(scores.score("second", "code"), 1.0)

            unknown = Router([lane("unknown")], ledger, score_store=scores)
            done = unknown.route(
                job(),
                execute=lambda *_: {"status": "done"},
                allowance=available,
            )
            self.assertEqual(done["status"], "done")
            self.assertEqual(scores.score("unknown", "code"), 0.5)
            last = [
                json.loads(line) for line in (path / "routing.jsonl").read_text().splitlines()
                if json.loads(line)["event"] == "lane_measurement"
            ][-1]
            self.assertEqual(last["error"], "unknown")
            summary = scores.summary("unknown", "code")
            self.assertEqual(summary["score"], "unknown")
            self.assertGreaterEqual(summary["duration_seconds"], 0)
            self.assertEqual(summary["reported_tokens"], "unknown")

    def test_usage_and_morning_report_expose_measurements_and_keep_unknowns(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            ledger = Ledger(path / "routing.jsonl")
            ledger.append(
                event="lane_measurement", lane="phone", kind="code", privacy="public",
                error="passed", next_action="done", reference="job-1",
                occurred_at=(NOW - timedelta(minutes=2)).isoformat(),
                measurement={"duration_seconds": 3.5, "reported_tokens": 42,
                             "reported_requests": "unknown", "retries": 0},
            )
            ledger.append(
                event="lane_measurement", lane="phone", kind="code", privacy="kid",
                error="passed", next_action="done", reference="kid-job",
                occurred_at=(NOW - timedelta(minutes=1)).isoformat(),
                measurement={"duration_seconds": 1, "reported_tokens": 7,
                             "reported_requests": 1, "retries": 0},
            )
            scores = LaneScoreStore(path / "scores.sqlite")
            data = PanelData(ledger_path=ledger.path, score_store=scores, meters={})

            usage = data.usage()
            self.assertEqual(usage["ledger_available"], True)
            measurement = next(
                item for item in usage["measurements"]
                if item["lane"] == "phone" and item["kind"] == "code"
            )
            self.assertEqual(measurement["reported_tokens"], 42)
            self.assertEqual(measurement["reported_requests"], "unknown")

            report = data.morning_report(NOW - timedelta(hours=1))
            self.assertEqual(report["lane_measurements"]["available"], True)
            attempts = report["lane_measurements"]["measurements"]
            self.assertEqual(len(attempts), 1)
            self.assertEqual(attempts[0]["duration_seconds"], 3.5)
            self.assertEqual(attempts[0]["reported_tokens"], 42)
            self.assertEqual(attempts[0]["reported_requests"], "unknown")

    def test_success_is_not_failed_when_measurement_sink_is_unavailable(self):
        class PartialLedger:
            def append(self, **record):
                if record.get("event") == "lane_measurement":
                    raise OSError("storage unavailable")

        router = Router([lane("first")], PartialLedger())
        result = router.route(
            job(), execute=lambda *_: {"status": "done"},
            allowance=available,
        )
        self.assertEqual(result["status"], "done")


if __name__ == "__main__":
    unittest.main()
