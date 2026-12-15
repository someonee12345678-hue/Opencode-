import csv
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import triage


MODEL = "gemini-2.5-flash-lite"


def quota(period, delay="23s"):
    return {"error": {"status": "RESOURCE_EXHAUSTED", "details": [
        {"violations": [{"quotaId": f"GenerateRequestsPer{period}PerProjectPerModel"}]},
        {"retryDelay": delay},
    ]}}


class FakeHTTP:
    def __init__(self, replies=()):
        self.replies = iter(replies)
        self.requests = []
        self.batches = []

    def __call__(self, request, timeout):
        self.requests.append(request)
        if request.data is None:
            return self.response({"models": [
                {"name": f"models/{name}", "supportedGenerationMethods": ["generateContent"]}
                for name in ("gemini-2.5-pro", MODEL, "gemma-3-27b-it")
            ]})
        body = json.loads(request.data)
        openai = "messages" in body
        prompt = body["messages"][0]["content"] if openai else body["contents"][0]["parts"][0]["text"]
        listings = prompt.split("\nListings:\n")[1].splitlines()[0]
        batch = json.loads(listings)
        self.batches.append(batch)
        reply = next(self.replies, None)
        if isinstance(reply, int):
            raise HTTPError(request.full_url, reply, "test error", {}, self.response(quota("Day")))
        if isinstance(reply, dict):
            raise HTTPError(request.full_url, 429, "test error", {}, self.response(reply))
        if reply == "gone":
            raise HTTPError(request.full_url, 404, "test error", {},
                            self.response({"error": {"code": 404, "status": "NOT_FOUND"}}))
        if reply == "server":
            raise HTTPError(request.full_url, 500, "test error", {},
                            self.response({"error": {"code": 500, "status": "INTERNAL"}}))
        if reply == "fix":
            assert "Fix the JSON" in prompt
        rows = [dict(id=row["id"], fit=3, category="Search", disposition="complements",
                     license="MIT", reason="Matches the public requirement.") for row in batch]
        text = "broken {" if reply == "bad" else json.dumps(rows)
        if openai:
            return self.response({"choices": [{"message": {"content": text}}]})
        return self.response({"candidates": [{"content": {"parts": [{"text": text}]}}]})

    @staticmethod
    def response(value):
        return io.BytesIO(json.dumps(value).encode())


class TriageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.directory = self.root / "research/tools/inventory"
        self.solutions = self.root / "research/solutions"
        self.directory.mkdir(parents=True)
        self.solutions.mkdir()
        (self.solutions / "R0_inputs_test.md").write_text(
            "# Requirements\n- **P1** Public search\n- D2 Citations\n- N3 Hosted only\n"
            "Unrelated line\n", encoding="utf-8",
        )
        self.state = self.directory / "triage_state.jsonl"

    def listings(self, count):
        with (self.directory / "a.csv").open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["name", "url", "description", "private_test_field"])
            for index in range(count):
                writer.writerow([f"Tool {index}", f"https://example.org/{index}",
                                 "Licensed MIT.", "Not in request"])

    def run_triage(self, fake, cap=300, preferences=None, rpm=8, key="fake", extra_lanes=(), minutes=None):
        sleeps = []
        if preferences is None:
            preferences = ["gemini-2.5-pro", MODEL]
        with patch.object(triage, "urlopen", fake), patch.object(triage.time, "monotonic", lambda: sum(sleeps)):
            triage.run(self.root, key, preferences, cap, rpm, sleep=sleeps.append, extra_lanes=extra_lanes,
                       minutes=minutes)
        return sleeps

    def test_model_discovery_skips_pro(self):
        fake = FakeHTTP()
        with patch.object(triage, "urlopen", fake):
            self.assertEqual(
                triage.select_model(lambda path: triage.api_call("fake", path),
                                    ["gemini-2.5-pro", MODEL]), MODEL,
            )
        self.assertTrue(fake.requests[0].full_url.endswith("models?pageSize=100"))
        self.assertNotIn("fake", fake.requests[0].full_url)

    def test_batches_outputs_dedupe_and_resume(self):
        self.listings(42)
        (self.directory / "b.csv").write_text(
            "name,url,description\nDuplicate,http://EXAMPLE.ORG/41/?utm_source=test,MIT\n"
            "Extra,https://example.org/42,Licensed MIT. Contact owner@example.org\n",
            encoding="utf-8",
        )
        self.state.write_text(json.dumps(dict(
            name="Existing", url="https://example.org/0", fit=2, category="Other",
            disposition="skip", license="", reason="Previously scored",
        )) + "\n")
        fake = FakeHTTP()
        self.run_triage(fake)
        self.assertEqual([len(batch) for batch in fake.batches], [20, 20, 2])
        self.assertEqual(set(fake.batches[0][0]), {"id", "name", "url", "description"})
        self.assertEqual(fake.batches[0][0]["name"], "Tool 1")
        self.assertEqual(fake.batches[-1][-1]["description"], "Licensed MIT. Contact [redacted]")
        with (self.solutions / "TRIAGE_inventory_2026-12.csv").open(newline="") as stream:
            self.assertEqual(len(list(csv.DictReader(stream))), 43)
        top = (self.solutions / "TRIAGE_top50_2026-12.md").read_text()
        self.assertIn("## Search", top)
        self.assertIn("## Other", top)
        self.assertEqual(top.count("\n- "), 43)
        again = FakeHTTP()
        self.run_triage(again)
        self.assertEqual(again.requests, [])

    def test_quota_saves_completed_batches_and_pauses_same_day(self):
        for code in (429, 403):
            with self.subTest(code=code):
                self.state.unlink(missing_ok=True)
                self.listings(41)
                fake = FakeHTTP([None, code])
                self.run_triage(fake)
                self.assertEqual(len(fake.batches), 2)
                events = [json.loads(line) for line in self.state.read_text().splitlines()]
                self.assertEqual(len(next(event["scores"] for event in events if "scores" in event)), 20)
                self.assertEqual(events[-1], {
                    "day": events[0]["day"], "quota": True, "kind": "perday", "model": MODEL,
                })
                same_day = FakeHTTP()
                self.run_triage(same_day)
                self.assertEqual(same_day.requests, [])

    def test_per_minute_retry_reuses_batch_and_counts_only_successes(self):
        self.listings(1)
        fake = FakeHTTP([quota("Minute"), None])
        self.assertEqual(self.run_triage(fake, cap=2), [7.5, 23])
        self.assertEqual(fake.batches, [fake.batches[0]] * 2)
        events = [json.loads(line) for line in self.state.read_text().splitlines()]
        self.assertEqual(sum(event.get("call", 0) for event in events), 2)
        self.assertEqual(len(events[-1]["scores"]), 1)

    def test_ten_rate_limits_stop_this_run_only(self):
        self.listings(1)
        fake = FakeHTTP([quota("Minute")] * 10)
        with patch("sys.stdout", new_callable=io.StringIO) as stdout:
            self.run_triage(fake)
        self.assertEqual(stdout.getvalue().count("stopped after 10 consecutive Gemini rate limits"), 1)
        self.assertEqual(len(fake.batches), 10)
        events = [json.loads(line) for line in self.state.read_text().splitlines()]
        self.assertFalse(any(event.get("quota") for event in events))
        same_day = FakeHTTP()
        self.run_triage(same_day)
        self.assertEqual(len(same_day.batches), 1)

    def test_legacy_quota_is_ignored(self):
        self.listings(1)
        day = triage.dt.datetime.now(triage.dt.timezone.utc).date().isoformat()
        self.state.write_text(json.dumps({"day": day, "quota": True}) + "\n")
        fake = FakeHTTP()
        self.run_triage(fake)
        self.assertEqual(len(fake.batches), 1)

    def test_per_day_quota_switches_models_and_reuses_batch(self):
        self.listings(41)
        fake = FakeHTTP([None, quota("Day")])
        self.run_triage(fake, preferences=[MODEL, "gemma-3-27b-it"])
        self.assertEqual([len(batch) for batch in fake.batches], [20, 20, 20, 1])
        self.assertEqual(fake.batches[1], fake.batches[2])
        self.assertTrue(fake.requests[2].full_url.endswith("gemma-3-27b-it:generateContent"))
        self.assertTrue(fake.requests[3].full_url.endswith(f"{MODEL}:generateContent"))
        events = [json.loads(line) for line in self.state.read_text().splitlines()]
        self.assertFalse(any(event.get("quota") for event in events))

    def test_default_rpm_depends_on_model(self):
        for model, delay in ((MODEL, 15), ("gemma-3-27b-it", 7.5)):
            with self.subTest(model=model):
                self.state.unlink(missing_ok=True)
                self.listings(21)
                self.assertEqual(self.run_triage(FakeHTTP(), preferences=[model], rpm=None),
                                 [delay, delay])

    def test_rate_limit_lowers_rpm_for_later_batches(self):
        self.listings(21)
        fake = FakeHTTP([quota("Minute")])
        self.assertEqual(self.run_triage(fake), [7.5, 23, 11.25])

    def test_unknown_429_retries_with_default_delay(self):
        self.listings(1)
        fake = FakeHTTP([{}])
        self.assertEqual(self.run_triage(fake), [7.5, 60])
        self.assertEqual(len(fake.batches), 2)

    def test_retry_delay_is_clamped(self):
        for raw, expected in (("1.5s", 10), ("360s", 120), ("invalid", 60)):
            with self.subTest(raw=raw), self.assertRaises(triage.RateLimited) as error:
                triage.check_rate_limit(quota("Minute", raw), 429)
            self.assertEqual(error.exception.delay, expected)

    def test_bulk_scoring_prefers_gemma_and_logs_reason(self):
        self.listings(1)
        fake = FakeHTTP()
        with patch("sys.stdout", new_callable=io.StringIO) as stdout:
            self.run_triage(fake, preferences=[MODEL, "gemma-3-27b-it"])
        self.assertTrue(fake.requests[-1].full_url.endswith("gemma-3-27b-it:generateContent"))
        self.assertIn("daily free-tier volume", stdout.getvalue())

    def test_bad_json_gets_one_fix_attempt(self):
        self.listings(2)
        fake = FakeHTTP(["bad", "fix"])
        self.run_triage(fake)
        self.assertEqual(len(fake.batches), 2)
        self.state.unlink()
        fake = FakeHTTP(["bad", "bad"])
        self.run_triage(fake)  # never crashes: the batch is skipped and retried next run
        self.assertEqual(len(fake.batches), 2)
        events = [json.loads(line) for line in self.state.read_text().splitlines()]
        self.assertFalse(any("scores" in event for event in events))
        again = FakeHTTP()
        self.run_triage(again)
        self.assertEqual(len(again.batches), 1)

    def test_daily_cap_includes_discovery_and_retry(self):
        self.listings(21)
        fake = FakeHTTP(["bad", "fix"])
        self.run_triage(fake, cap=3)
        self.assertEqual(len(fake.requests), 3)
        self.assertEqual(len(fake.batches), 2)
        same_day = FakeHTTP()
        self.run_triage(same_day, cap=3)
        self.assertEqual(same_day.requests, [])

    def test_server_error_is_retried_not_fatal(self):
        self.listings(21)
        fake = FakeHTTP(["server", None, None])
        sleeps = self.run_triage(fake)
        self.assertIn(30, sleeps)
        with (self.solutions / "TRIAGE_inventory_2026-12.csv").open(newline="") as stream:
            self.assertEqual(len(list(csv.DictReader(stream))), 21)

    def test_repeated_server_errors_switch_to_next_model(self):
        self.listings(1)
        fake = FakeHTTP(["server"] * 3)
        self.run_triage(fake, preferences=[MODEL, "gemma-3-27b-it"])
        self.assertTrue(fake.requests[-1].full_url.endswith(f"{MODEL}:generateContent"))
        self.assertTrue(fake.requests[1].full_url.endswith("gemma-3-27b-it:generateContent"))
        events = [json.loads(line) for line in self.state.read_text().splitlines()]
        self.assertEqual(len(events[-1]["scores"]), 1)

    def test_other_free_lane_scores_when_gemini_fails(self):
        self.listings(21)
        lane = ("nvidia", "https://lane.example/v1/chat/completions", "lane-model", "lane-key", 4)
        fake = FakeHTTP(["server"] * 3)
        self.run_triage(fake, preferences=[MODEL], extra_lanes=[lane])
        lane_requests = [request for request in fake.requests if request.full_url.startswith("https://lane.example")]
        self.assertEqual(len(lane_requests), 2)
        self.assertEqual(lane_requests[0].get_header("Authorization"), "Bearer lane-key")
        with (self.solutions / "TRIAGE_inventory_2026-12.csv").open(newline="") as stream:
            self.assertEqual(len(list(csv.DictReader(stream))), 21)

    def test_time_budget_saves_scores_before_the_job_limit(self):
        self.listings(60)
        fake = FakeHTTP()
        self.run_triage(fake, preferences=[MODEL], minutes=0.1)
        with (self.solutions / "TRIAGE_inventory_2026-12.csv").open(newline="") as stream:
            self.assertEqual(len(list(csv.DictReader(stream))), 20)
        saved = [json.loads(line) for line in self.state.read_text().splitlines()]
        self.assertEqual(sum(len(entry.get("scores", [])) for entry in saved), 20)
        resumed = FakeHTTP()
        self.run_triage(resumed, preferences=[MODEL])
        with (self.solutions / "TRIAGE_inventory_2026-12.csv").open(newline="") as stream:
            self.assertEqual(len(list(csv.DictReader(stream))), 60)

    def test_one_bad_batch_does_not_leave_the_fast_lane(self):
        self.listings(60)
        lane = ("nvidia", "https://lane.example/v1/chat/completions", "lane-model", "lane-key", 4)
        fake = FakeHTTP([None, "bad", "bad", None, None])
        self.run_triage(fake, preferences=[MODEL], extra_lanes=[lane])
        lane_requests = [request for request in fake.requests if request.full_url.startswith("https://lane.example")]
        self.assertEqual(len(lane_requests), 1)
        self.assertEqual(len(fake.batches), 5)
        self.assertNotIn("lane.example", fake.requests[-1].full_url)
        with (self.solutions / "TRIAGE_inventory_2026-12.csv").open(newline="") as stream:
            self.assertEqual(len(list(csv.DictReader(stream))), 60)

    def test_model_that_cannot_generate_is_left_at_once(self):
        self.listings(1)
        lane = ("groq", "https://lane.example/v1/chat/completions", "lane-model", "lane-key", 2)
        fake = FakeHTTP(["gone"])
        sleeps = self.run_triage(fake, preferences=[MODEL], extra_lanes=[lane])
        self.assertEqual(len(fake.batches), 2)
        self.assertNotIn(30, sleeps)
        self.assertTrue(fake.requests[-1].full_url.startswith("https://lane.example"))

    def test_scores_merged_on_main_count_as_done_and_win(self):
        self.listings(3)
        known = self.root / "main_scores.csv"
        known.write_text("name,url,fit,category,disposition,license,reason\n"
                         "Tool 0,https://example.org/0,1,Search,complements,MIT,Scored by Muse.\n"
                         "Bad,https://example.org/1,high,Search,complements,MIT,Not a number.\n", encoding="utf-8")
        fake = FakeHTTP()
        with patch.object(triage, "urlopen", fake):
            triage.run(self.root, "fake", [MODEL], 300, 8, sleep=lambda delay: None, known=[known, self.root / "missing.csv"])
        self.assertEqual(len(fake.batches[0]), 2)
        muse = self.root / "muse"
        muse.mkdir()
        (muse / "tools_T1.csv").write_text("name,url,fit,category,disposition,license,reason\n"
                                           "Tool 2,https://example.org/2,3,Search,complements,MIT,Muse batch.\n",
                                           encoding="utf-8")
        found = {row["url"]: row for row in triage.known_scores([known, str(muse / "tools_*.csv")])}
        self.assertEqual(found["https://example.org/2"]["reason"], "Muse batch.")
        with (self.solutions / "TRIAGE_inventory_2026-12.csv").open(newline="") as stream:
            rows = {row["url"]: row for row in csv.DictReader(stream)}
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows["https://example.org/0"]["reason"], "Scored by Muse.")

    def test_other_lanes_run_without_a_gemini_key(self):
        self.listings(1)
        lane = ("groq", "https://lane.example/v1/chat/completions", "lane-model", "lane-key", 2)
        fake = FakeHTTP()
        self.run_triage(fake, key=None, extra_lanes=[lane])
        self.assertEqual(len(fake.requests), 1)
        self.assertTrue(fake.requests[0].full_url.startswith("https://lane.example"))

    def test_lane_keys_come_only_from_named_secrets(self):
        lanes = triage.openai_lanes({"CLAUDE": "n-key", "GROQ_API_KEY": "", "OTHER": "x"})
        self.assertEqual([lane[0] for lane in lanes], ["nvidia"])
        self.assertEqual(lanes[0][3], "n-key")

    def test_missing_key_message(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(sys, "argv", ["triage.py"]):
            with patch("sys.stdout", new_callable=io.StringIO) as stdout:
                self.assertEqual(triage.main(), 0)
                self.assertEqual(stdout.getvalue().strip(), triage.MISSING_KEY)

    def test_missing_requirements_never_sends_listings(self):
        self.listings(1)
        (self.solutions / "R0_inputs_test.md").unlink()
        fake = FakeHTTP()
        with self.assertRaises(triage.TriageError):
            self.run_triage(fake)
        self.assertEqual(fake.requests, [])


if __name__ == "__main__":
    unittest.main()
