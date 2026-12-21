"""Tests for the harvest night guard, the download caps and the checkpoint.

Offline: every reading is given to the guard, nothing is asked of the phone.
"""

import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

HARVEST_DIR = Path(__file__).resolve().parents[1]
if str(HARVEST_DIR) not in sys.path:
    sys.path.insert(0, str(HARVEST_DIR))

import harvest  # noqa: E402

UTC = dt.timezone.utc


def moment(text):
    return dt.datetime.fromisoformat(text).replace(tzinfo=UTC)


class VancouverTimeTest(unittest.TestCase):
    def test_winter_time_is_eight_hours_behind_utc(self):
        local = harvest.local_now(moment("2026-12-06T09:00:00"))
        self.assertEqual(local.isoformat(), "2026-12-06T01:00:00")

    def test_summer_time_is_seven_hours_behind_utc(self):
        local = harvest.local_now(moment("2026-07-06T08:00:00"))
        self.assertEqual(local.isoformat(), "2026-07-06T01:00:00")

    def test_the_night_window_opens_at_one_in_the_morning(self):
        self.assertTrue(harvest.in_night_window(moment("2026-12-06T09:00:00")))
        self.assertTrue(harvest.in_night_window(moment("2026-12-06T13:59:00")))

    def test_the_night_window_closes_at_six_in_the_morning(self):
        self.assertFalse(harvest.in_night_window(moment("2026-12-06T08:59:00")))
        self.assertFalse(harvest.in_night_window(moment("2026-12-06T14:00:00")))

    def test_the_night_is_named_after_the_vancouver_date(self):
        self.assertEqual(harvest.night_name(moment("2026-12-06T09:00:00")), "2026-12-06")
        self.assertEqual(harvest.night_name(moment("2026-12-07T02:00:00")), "2026-12-06")


class BatteryGuardTest(unittest.TestCase):
    def test_a_full_battery_does_not_stop_the_run(self):
        self.assertIsNone(harvest.battery_stop_reason({"percent": 90, "charging": True}))

    def test_a_low_battery_that_is_charging_does_not_stop_the_run(self):
        self.assertIsNone(harvest.battery_stop_reason({"percent": 20, "charging": True}))

    def test_a_low_battery_that_is_not_charging_stops_the_run(self):
        reason = harvest.battery_stop_reason({"percent": 20, "charging": False})
        self.assertIsNotNone(reason)
        self.assertIn("20%", reason)

    def test_a_battery_at_the_floor_still_runs(self):
        self.assertIsNone(harvest.battery_stop_reason({"percent": 30, "charging": False}))

    def test_an_unknown_battery_does_not_stop_the_run(self):
        self.assertIsNone(harvest.battery_stop_reason({"percent": None, "charging": None}))


class GuardLineTest(unittest.TestCase):
    def test_the_line_says_when_the_readings_are_unknown(self):
        line = harvest.guard_line({"percent": None, "charging": None}, "unknown")
        self.assertIn("battery/network unknown", line)

    def test_the_line_says_the_readings_when_they_are_known(self):
        line = harvest.guard_line({"percent": 85, "charging": True}, "wifi")
        self.assertIn("85%", line)
        self.assertIn("charging", line)
        self.assertIn("wifi", line)


class GuardTest(unittest.TestCase):
    def battery(self, percent=80, charging=True):
        return {"percent": percent, "charging": charging}

    def test_the_run_goes_ahead_at_any_time_when_charging_and_on_wifi(self):
        reason = harvest.guard_stop_reason(
            moment("2026-12-06T18:00:00"), self.battery(), network="wifi"
        )
        self.assertIsNone(reason)

    def test_the_run_stops_when_not_charging(self):
        reason = harvest.guard_stop_reason(
            moment("2026-12-06T10:00:00"),
            self.battery(charging=False),
            network="wifi",
        )
        self.assertIsNotNone(reason)
        self.assertIn("charging", reason)

    def test_the_run_stops_off_wifi(self):
        reason = harvest.guard_stop_reason(
            moment("2026-12-06T10:00:00"), self.battery(), network="mobile"
        )
        self.assertIsNotNone(reason)
        self.assertIn("Wi-Fi", reason)

    def test_unknown_network_does_not_allow_the_run(self):
        reason = harvest.guard_stop_reason(
            moment("2026-12-06T10:00:00"), self.battery(), network="unknown"
        )
        self.assertIn("Wi-Fi", reason)

    def test_force_does_not_bypass_charging_or_wifi_requirements(self):
        reason = harvest.guard_stop_reason(
            moment("2026-12-06T18:00:00"),
            self.battery(charging=False),
            force=True,
            network="mobile",
        )
        self.assertIsNotNone(reason)

    def test_fetcher_checks_conditions_before_making_a_request(self):
        fetcher = harvest.Fetcher(opener=lambda *_args, **_kwargs: self.fail("requested"))
        fetcher.stop_check = lambda: "the phone is not on Wi-Fi"
        with self.assertRaisesRegex(harvest.HarvestStopped, "Wi-Fi"):
            fetcher.get("https://example.test/feed")


class ByteBudgetTest(unittest.TestCase):
    def test_the_budget_counts_what_was_downloaded(self):
        budget = harvest.ByteBudget(limit=100)
        budget.add(40)
        self.assertEqual(budget.used, 40)
        self.assertFalse(budget.exhausted())

    def test_the_budget_is_exhausted_at_the_limit(self):
        budget = harvest.ByteBudget(limit=100)
        budget.add(100)
        self.assertTrue(budget.exhausted())
        self.assertEqual(budget.room(), 0)

    def test_the_run_cap_is_fifty_megabytes(self):
        self.assertEqual(harvest.MAX_DOWNLOAD_BYTES, 50 * 1024 * 1024)

    def test_the_run_cap_is_three_hundred_papers(self):
        self.assertEqual(harvest.MAX_NEW_PAPERS, 300)


class CheckpointTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "checkpoint.json"

    def tearDown(self):
        self.temp.cleanup()

    def test_a_saved_checkpoint_comes_back(self):
        state = harvest.fresh_state("2026-12-06")
        state["sources"]["arxiv"] = {"pages": 2, "done": False}
        state["papers"].append({"arxiv_id": "2612.02448"})
        state["bytes"] = 4096
        harvest.save_checkpoint(self.path, state)
        loaded = harvest.load_checkpoint(self.path)
        self.assertEqual(loaded["night"], "2026-12-06")
        self.assertEqual(loaded["sources"]["arxiv"]["pages"], 2)
        self.assertEqual(loaded["papers"][0]["arxiv_id"], "2612.02448")
        self.assertEqual(loaded["bytes"], 4096)

    def test_a_missing_checkpoint_is_an_empty_state(self):
        loaded = harvest.load_checkpoint(self.path)
        self.assertEqual(loaded["sources"], {})
        self.assertEqual(loaded["papers"], [])

    def test_a_broken_checkpoint_is_an_empty_state(self):
        self.path.write_text("not json at all", encoding="utf-8")
        loaded = harvest.load_checkpoint(self.path)
        self.assertEqual(loaded["papers"], [])

    def test_the_same_night_continues_where_it_stopped(self):
        state = harvest.fresh_state("2026-12-06")
        state["sources"]["arxiv"] = {"pages": 2, "done": False}
        state["papers"].append({"arxiv_id": "2612.02448"})
        resumed = harvest.resume_state(state, "2026-12-06")
        self.assertEqual(resumed["sources"]["arxiv"]["pages"], 2)
        self.assertEqual(len(resumed["papers"]), 1)

    def test_a_new_night_starts_over(self):
        state = harvest.fresh_state("2026-12-05")
        state["papers"].append({"arxiv_id": "2612.02448"})
        resumed = harvest.resume_state(state, "2026-12-06")
        self.assertEqual(resumed["night"], "2026-12-06")
        self.assertEqual(resumed["papers"], [])

    def test_a_new_night_advances_the_phrase_index(self):
        state = harvest.fresh_state("2026-12-05")
        state["phrase_index"] = 2
        resumed = harvest.resume_state(state, "2026-12-06")
        self.assertEqual(resumed["phrase_index"], 3)

    def test_the_same_night_keeps_the_phrase_index(self):
        state = harvest.fresh_state("2026-12-06")
        state["phrase_index"] = 4
        resumed = harvest.resume_state(state, "2026-12-06")
        self.assertEqual(resumed["phrase_index"], 4)

    def test_the_phrase_index_survives_a_save_and_load(self):
        state = harvest.fresh_state("2026-12-06")
        state["phrase_index"] = 5
        harvest.save_checkpoint(self.path, state)
        self.assertEqual(harvest.load_checkpoint(self.path)["phrase_index"], 5)

    def test_the_checkpoint_file_is_valid_json(self):
        harvest.save_checkpoint(self.path, harvest.fresh_state("2026-12-06"))
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data["night"], "2026-12-06")


if __name__ == "__main__":
    unittest.main()
