import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from panel.api import PanelData
from panel.controller import Controller
from panel.ledger import Ledger
from panel.register import load_register
from panel.router import Router
from panel.tests.test_panel import fixture_register, job, lane
from panel.usage import GitHubUsage


NOW = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)


class UsageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        score_path = Path(self.tmp.name) / "lane-scores.sqlite"
        env = patch.dict(os.environ, {"PANEL_LANE_SCORE_PATH": str(score_path)})
        env.start()
        self.addCleanup(env.stop)

    def test_copilot_billing_and_unknown_quota(self):
        def fetch(path, params=None):
            if path == "/user":
                return {"login": "example"}
            self.assertEqual(params, {"year": 2026, "month": 12})
            return {"usageItems": [
                {"product": "Copilot", "sku": "Copilot Premium Request",
                 "unitType": "requests", "grossQuantity": 80},
                {"product": "other", "sku": "other", "unitType": "requests", "grossQuantity": 99},
            ]}

        source = GitHubUsage(fetch=fetch, clock=lambda: NOW)
        reading = source.copilot()
        self.assertEqual(reading["premium_requests_used"], 80)
        self.assertEqual(reading["sessions_used"], "unknown")
        self.assertEqual(reading["premium_requests_left"], "unknown")
        source.premium_limit = 100
        self.assertEqual(source.copilot()["warning"], "80 percent")
        self.assertEqual(source.copilot()["left"], 20)
        source.premium_limit = 80
        self.assertEqual(source.copilot()["warning"], "exhausted")

    def test_unavailable_or_invalid_github_is_unknown(self):
        def unavailable(*_):
            raise OSError("unavailable")

        source = GitHubUsage(fetch=unavailable, clock=lambda: NOW)
        self.assertEqual(source.copilot()["used"], "unknown")
        self.assertEqual(source.muse()["used"], "unknown")
        source.fetch = lambda *_: {"usageItems": [{"product": "Copilot",
            "sku": "Copilot Premium Request", "unitType": "requests", "grossQuantity": -1}]}
        source.username = "example"
        self.assertEqual(source.copilot()["used"], "unknown")
        source.fetch = lambda *_: {"usageItems": [{"product": "Copilot",
            "sku": "unrecognized", "unitType": "requests", "grossQuantity": 3}]}
        self.assertEqual(source.copilot()["used"], "unknown")

    def test_muse_pagination_deduplication_and_dates(self):
        def comment(value, date, login="example"):
            return {"body": f"- Tokens used: {value}. Running total: 999 million",
                    "created_at": date, "user": {"login": login}}

        def fetch(path, params=None):
            if path.endswith("/issues"):
                return [{"number": 1}, {"number": 2}] if params["labels"] == "for-muse" else [{"number": 1}]
            if path.endswith("/1/comments"):
                return [comment("1M", "2026-12-21T11:00:00Z"),
                        comment("1M", "2026-12-21T11:01:00Z")]
            return [comment("2,000", "2026-12-20T11:00:00Z")]

        source = GitHubUsage(fetch=fetch, clock=lambda: NOW)
        reading = source.muse()
        self.assertEqual(reading["tokens_today"], 1_000_000)
        self.assertEqual(reading["tokens_month"], 1_002_000)
        self.assertEqual(reading["left"], 198_998_000)
        self.assertEqual(reading["warning"], "none")

    def test_muse_threshold_and_unavailable_page(self):
        def fetch(path, params=None):
            if path.endswith("/issues"):
                return [{"number": 1}]
            return [{"body": "Tokens used: 160 million", "created_at": "2026-11-21T11:00:00Z",
                     "user": {"login": "example"}}]
        source = GitHubUsage(fetch=fetch, clock=lambda: NOW)
        reading = source.muse()
        self.assertEqual(reading["warning"], "80 percent")
        self.assertEqual(reading["tokens_month"], 0)
        self.assertEqual(reading["left"], 40_000_000)
        source.fetch = lambda *_: (_ for _ in ()).throw(OSError())
        self.assertEqual(source.muse()["tokens_month"], "unknown")

    def test_incomplete_pagination_is_unknown(self):
        def fetch(path, params=None):
            if params["page"] == 2:
                raise OSError("page unavailable")
            return [{"number": number} for number in range(100)]
        source = GitHubUsage(fetch=fetch, clock=lambda: NOW)
        self.assertEqual(source.muse()["used"], "unknown")

    def test_api_publishes_meter_readings(self):
        source = GitHubUsage(fetch=lambda *_: (_ for _ in ()).throw(OSError()))
        data = PanelData(meters={"muse": source.muse, "copilot-agent": source.copilot})
        readings = {item["lane"]: item for item in data.usage()["lanes"]}
        self.assertEqual(readings["muse"]["tokens_today"], "unknown")
        self.assertEqual(readings["copilot-agent"]["sessions_left"], "unknown")

    def test_meter_redirects_automatic_and_manual_lanes(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Ledger(Path(tmp) / "ledger")
            for automatic in (True, False):
                router = Router([lane("first", backup="second", automatic=automatic),
                                 lane("second", automatic=False)], ledger)
                result = router.route(job(), meter=lambda name: "exhausted" if name == "first" else "unknown")
                self.assertEqual(result, {"status": "manual", "lane": "second"})

    def test_controller_uses_meter_for_muse(self):
        def fetch(path, params=None):
            if path.endswith("/issues"):
                return [{"number": 1}]
            return [{"body": "Tokens used: 200 million", "created_at": "2026-12-21T11:00:00Z",
                     "user": {"login": "example"}}]
        source = GitHubUsage(fetch=fetch, clock=lambda: NOW)
        with tempfile.TemporaryDirectory() as tmp:
            lanes = [item for item in fixture_register() if item["name"] in {"muse", "chatgpt"}]
            lanes.reverse()
            controller = Controller(tmp, lanes=lanes, status_path=Path(tmp) / "status",
                                    meters={"muse": source.muse})
            self.addCleanup(controller.close)
            task = job(kind="report")
            controller.submit(task)
            controller.run_queue()
            row = controller.db.execute("SELECT state, lane FROM jobs WHERE id=?", (task["id"],)).fetchone()
            # No live executor was supplied; the automatic lane is queued for dispatch.
            self.assertEqual(row, ("queued", "chatgpt"))


if __name__ == "__main__":
    unittest.main()


class OwnerQuotaStorageTests(unittest.TestCase):
    def test_owner_limit_is_persisted_without_changing_legacy_data(self):
        import json
        from panel.usage import write_owner_limit
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "register.json"
            source = Path(__file__).resolve().parents[1] / "register.json"
            original = json.loads(source.read_text())
            path.write_text(json.dumps(original))
            args = dict(kind="requests", value=12, window="week", reset_rule="rolling")
            with self.assertRaises(PermissionError):
                write_owner_limit(path, "codex", approved_by="panel", **args)
            write_owner_limit(path, "codex", approved_by="micah", **args)
            current = json.loads(path.read_text())
            before = next(l for l in original["lanes"] if l["name"] == "codex")
            after = next(l for l in current["lanes"] if l["name"] == "codex")
            self.assertEqual(after["limits"], before["limits"])
            self.assertEqual(after["limits_v2"][0]["value"], 12)
            self.assertEqual([l for l in current["lanes"] if l["name"] != "codex"],
                             [l for l in original["lanes"] if l["name"] != "codex"])
