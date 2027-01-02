"""Structured quota evidence; unknown and observations are not quotas."""
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from panel.ledger import Ledger
from panel.register import load_register, validate_limits_v2, with_owner_limit
from panel.router import Router
from panel.usage import structured_allowance
from panel.tests.test_panel import fixture_register, job
from research.architecture.router_math import budget_left

NOW = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)


class StructuredLimitsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger = Ledger(Path(self.tmp.name) / "ledger")
        self.codex = next(l for l in fixture_register() if l["name"] == "codex")
        self.ledger.append(event="lane_measurement", lane="codex", kind="code",
            privacy="public", error="unknown", next_action="done",
            occurred_at="2026-12-31T11:00:00Z",
            measurement={"duration_seconds": 1, "reported_tokens": 9,
                         "reported_requests": 2, "retries": 0})

    def test_unknown_owner_slot_and_numeric_budget(self):
        self.assertIsNone(structured_allowance(self.codex, self.ledger, now=NOW))
        configured = with_owner_limit(self.codex, kind="requests", value=3,
                                      window="day", reset_rule="utc_day")
        budget = structured_allowance(configured, self.ledger, now=NOW)
        self.assertEqual(budget_left(budget, 0, 0)["requests_left"], 1)
        self.assertIsNone(budget_left(budget, 0, 0)["tokens_left"])
        self.assertIsNone(self.codex["limits_v2"][0]["value"])

    def test_codex_execution_with_known_budget_and_without(self):
        calls = []
        def execute(lane, _job):
            calls.append(lane["name"])
            return {"passed": True}
        router = Router([self.codex], self.ledger, clock=lambda: NOW)
        self.assertEqual(router.route(job(), execute=execute)["status"], "stalled")
        configured = with_owner_limit(self.codex, kind="requests", value=3,
                                      window="day", reset_rule="utc_day")
        router = Router([configured], self.ledger, clock=lambda: NOW)
        self.assertEqual(router.route(job(), execute=execute)["lane"], "codex")
        self.assertEqual(calls, ["codex"])

    def test_malformed_entries_are_rejected(self):
        entry = {"kind": "requests", "value": True, "window": "day",
                 "reset_rule": "utc_day", "error": None, "source": "owner",
                 "confidence": "high"}
        with self.assertRaises(ValueError):
            validate_limits_v2([entry])
        with self.assertRaises(ValueError):
            validate_limits_v2([{**entry, "value": 5, "window": "fortnight"}])

    def test_rate_wall_is_recorded_without_raw_exception(self):
        configured = with_owner_limit(self.codex, kind="requests", value=3,
                                      window="day", reset_rule="utc_day")
        router = Router([configured], self.ledger, clock=lambda: NOW)
        router.route(job(), execute=lambda *_: {"status": "failed", "http_status": 429})
        records = [json.loads(x) for x in self.ledger.path.read_text().splitlines()]
        observed = next(r["limit_entry"] for r in records if r["event"] == "limit_observed")
        self.assertEqual(observed["error"], 429)
        self.assertIsNone(observed["value"])
        self.assertTrue(observed["source"].startswith("measured:"))
        self.assertTrue(budget_left(structured_allowance(configured, self.ledger, now=NOW),
                                    0, 0)["exhausted"])

    def test_observation_is_not_a_quota(self):
        zen = next(l for l in fixture_register() if l["name"] == "zen-deepseek")
        self.assertTrue(any(e["role"] == "observation" for e in zen["limits_v2"]))
        self.assertIsNone(structured_allowance(zen, self.ledger, now=NOW))

    def test_utc_reset_excludes_previous_day_and_missing_measurements_are_unknown(self):
        tomorrow = datetime(2027, 1, 1, 0, 1, tzinfo=timezone.utc)
        configured = with_owner_limit(self.codex, kind="requests", value=3,
                                      window="day", reset_rule="utc_day")
        fresh = structured_allowance(configured, self.ledger, now=tomorrow)
        self.assertEqual(budget_left(fresh, 0, 0)["requests_left"], 3)
        self.ledger.append(event="lane_measurement", lane="codex", kind="code",
            error="unknown", next_action="done", occurred_at="2027-01-01T00:00:01Z",
            measurement={"duration_seconds": 1, "reported_tokens": 9,
                         "reported_requests": "unknown", "retries": 0})
        self.assertIsNone(structured_allowance(configured, self.ledger, now=tomorrow))
