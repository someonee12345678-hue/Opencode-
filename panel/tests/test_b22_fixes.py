"""Bundle B22 (issue #715): the routing, breaker, harness and exam fixes.

Each test names the job in the issue it proves. The six reproduced bugs live in
test_reported_bugs.py; these cover the jobs that had no failing test waiting.
"""

import json
import tempfile
import unittest
from pathlib import Path

from panel import jobs, register as register_mod, router as router_mod
from panel.hermes_link import exam, failure_memory, harness, pr_rescue, usage_view
from panel.ledger import Ledger
from panel.tests.test_hermes_link import Base
from panel.tests.test_panel import available, job as panel_job, lane as panel_lane


def lane(name, **over):
    base = panel_lane(name)
    base.update({"provider_account": "acct-a", "limits": {"context": "unknown"}})
    base.update(over)
    return base


class Job3StepLaneTests(unittest.TestCase):
    """A step planned onto a lane that is off is refused when the job is made."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = jobs.JobStore(Path(self.tmp.name) / "jobs.sqlite3")

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_step_on_unknown_lane_refused(self):
        with self.assertRaises(ValueError):
            self.store.create({"id": "j1", "text": "x", "privacy": "public",
                               "steps": [{"name": "s", "lane": "no-such-lane"}]})

    def test_router_picks_is_allowed(self):
        job = self.store.create({"id": "j2", "text": "x", "privacy": "public",
                                 "steps": [{"name": "s"}]})
        self.assertEqual(job["step_lanes"]["0"], "router picks")


class Job13RegisterTests(unittest.TestCase):
    def test_every_lane_has_tier_and_account(self):
        for entry in register_mod.load_register():
            self.assertIn(entry.get("tier"), ("frontier", "standard", "cheap"), entry["name"])
            self.assertTrue(entry.get("provider_account"), entry["name"])

    def test_hermes_lanes_share_the_oathbreaker_account(self):
        lanes = {l["name"]: l for l in register_mod.load_register()}
        self.assertEqual(lanes["hermes"]["provider_account"], "oathbreaker")
        self.assertEqual(lanes["hermes-backup"]["provider_account"], "oathbreaker")

    def test_known_numbers_are_numeric(self):
        lanes = {l["name"]: l for l in register_mod.load_register()}
        self.assertEqual(lanes["groq"]["limits"]["context"], 131072)
        self.assertEqual(lanes["hermes"]["limits"]["context"], 64000)
        self.assertEqual(router_mod.Router.lane_limit(lanes["groq"], "context"), 131072)
        self.assertIsNone(router_mod.Router.lane_limit(lanes["groq"], "missing"))

    def _route(self, lanes, outcomes, **job_changes):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        calls = []

        def execute(item, value):
            calls.append(item["name"])
            outcome = outcomes[item["name"]]
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        r = router_mod.Router(lanes, Ledger(Path(tmp.name) / "ledger.jsonl"))
        result = r.route(panel_job(**job_changes), allowance=available, execute=execute)
        return result, calls

    def test_router_skips_same_account_after_a_failure(self):
        lanes = [lane("a1"), lane("a2"), lane("b1", provider_account="acct-b")]
        result, calls = self._route(lanes, {"a1": RuntimeError("down"),
                                            "a2": {"status": "done"}, "b1": {"status": "done"}})
        self.assertEqual(result["lane"], "b1")
        self.assertEqual(calls, ["a1", "b1"])  # a2 skipped: same account as a1

    def test_context_need_refuses_a_small_lane(self):
        small = lane("small", limits={"context": 4096})
        big = lane("big", limits={"context": 100000})
        result, calls = self._route([small, big], {"small": {"status": "done"},
                                                   "big": {"status": "done"}},
                                    payload={"context_tokens": 50000})
        self.assertEqual(calls, ["big"])
        self.assertEqual(result["lane"], "big")


class Job14BreakerTests(Base):
    def test_error_codes_classify(self):
        from panel.hermes_link import breaker
        self.assertEqual(breaker.classify_failure("HTTP 429 code 1302"), "rate_limit")
        self.assertEqual(breaker.classify_failure("code 1113 insufficient balance"), "balance")
        self.assertEqual(breaker.classify_failure("HTTP 401"), "auth")
        self.assertEqual(breaker.classify_failure("mystery"), "other")

    def test_owner_problem_pauses_at_once(self):
        from panel.hermes_link import breaker, watch
        self.assertEqual(breaker.record("glm-5.3", False, "code 1113 balance"), "paused")
        paused = watch.load_overrides()["paused"]["glm-5.3"]
        self.assertEqual(paused["source"], "breaker")
        self.assertIn("balance", paused["why"])

    def test_probe_lets_exactly_one_step_through(self):
        from panel.hermes_link import breaker, watch
        breaker.record("glm-5.3", False, "code 1113 balance")
        watch.set_pause("glm-5.3", "lapsed", source="breaker", until_ts=1)  # the pause ran out
        breaker.arm_probe("glm-5.3")
        self.assertEqual(breaker.step_gate("glm-5.3"), "probe")
        self.assertEqual(breaker.step_gate("glm-5.3"), "closed")


class Job17FailureMemoryTests(unittest.TestCase):
    def test_record_and_lookup(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fm.jsonl"
            failure_memory.record("code 1302 rate limit hit", "too many calls",
                                  "wait, then retry smaller", "panel/router.py", path=path)
            hit = failure_memory.lookup("HTTP 429 code 1302 again", path=path)
            self.assertIsNotNone(hit)
            self.assertEqual(hit["fix"], "wait, then retry smaller")
            self.assertIsNone(failure_memory.lookup("totally different words here", path=path))


class Job16HarnessTests(unittest.TestCase):
    def test_gather_finds_the_function(self):
        src = "import os\n\n\ndef broken(x):\n    return x + 1\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "m.py"
            path.write_text(src)
            out = 'File "%s", line 4, in broken\nAssertionError' % path
            got = harness.gather(tmp, out)
            self.assertEqual(got["function"], "broken")
            self.assertIn("return x + 1", got["source"])

    def test_extract_diff(self):
        self.assertIsNone(harness.extract_diff("no diff here"))
        diff = "```diff\n--- a/x.py\n+++ b/x.py\n@@ -1 +1 @@\n-a\n+b\n```"
        self.assertIn("@@", harness.extract_diff(diff))


class Job19ExamTests(unittest.TestCase):
    def test_exam_scores_a_correct_answer(self):
        answers = {
            "is_prime": "```python\ndef is_prime(n):\n    if n < 2:\n        return False\n"
                        "    return all(n % i for i in range(2, int(n ** 0.5) + 1))\n```",
            "unique_in_order": "```python\ndef unique_in_order(items):\n"
                               "    return list(dict.fromkeys(items))\n```",
            "count_words": "```python\ndef count_words(text):\n    out = {}\n"
                           "    for w in text.split():\n        out[w] = out.get(w, 0) + 1\n"
                           "    return out\n```",
            "fizzbuzz": "```python\ndef fizzbuzz(n):\n    return ['FizzBuzz' if i % 15 == 0 else "
                        "'Fizz' if i % 3 == 0 else 'Buzz' if i % 5 == 0 else i "
                        "for i in range(1, n + 1)]\n```",
            "safe_divide": "```python\ndef safe_divide(a, b):\n    return None if b == 0 else a / b\n```",
        }
        report = exam.run_exam(lambda task: answers[task["name"]])
        self.assertEqual(report["passed"], report["total"], report["tasks"])
        self.assertEqual(report["false_claims"], 0)

    def test_false_claim_is_caught(self):
        report = exam.run_exam(lambda task: "All tests pass!\n```python\ndef %s(*a):\n"
                                            "    return None\n```" % task["name"],
                               tasks=exam.TASKS[:1])
        self.assertEqual(report["passed"], 0)
        self.assertEqual(report["false_claims"], 1)

    def test_installer_tasks_match(self):
        embedded = json.loads(exam.tasks_json())
        self.assertEqual([t["name"] for t in embedded], [t["name"] for t in exam.TASKS])


class Job5MergedPrTests(unittest.TestCase):
    def test_merged_pr_closes_its_rescue_job(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        store = jobs.JobStore(root / "jobs.sqlite3")
        self.addCleanup(store.close)
        store.create({"id": "rescue-1", "text": "fix the PR", "privacy": "public",
                      "steps": [{"name": "fix", "lane": "hermes"}]})
        state_path = root / "state.json"
        state_path.write_text(json.dumps(
            {"_owner": "o", "me/r#7": {"heads": {"sha": "rescue-1"}, "count": 1}}))

        class GH:
            def owner(self):
                return "o"

            def open_pulls(self, repo):
                return []

            def pull(self, number, repo=None):
                return {"merged": True}

        import panel.hermes_link.intake as intake
        old_load, old_save = pr_rescue.load_state, pr_rescue.save_state
        pr_rescue.load_state = lambda: json.loads(state_path.read_text())
        pr_rescue.save_state = lambda s: state_path.write_text(json.dumps(s))
        old_repos = intake.repos
        intake.repos = lambda: []
        try:
            events = pr_rescue.run_once(store, GH())
        finally:
            pr_rescue.load_state, pr_rescue.save_state = old_load, old_save
            intake.repos = old_repos
        self.assertEqual(store.get("rescue-1")["status"], "done")
        self.assertTrue(any(e.startswith("merged:") for e in events), events)


class Job18VerifiedSuccessTests(unittest.TestCase):
    def test_counts_only_verified(self):
        import time as _time

        class Store:
            def list(self):
                now = _time.time()
                return [
                    {"tests": [{"result": True}], "results": [{"at": now}]},
                    {"tests": [{"result": False}], "results": [{"at": now}]},
                    {"tests": [], "results": [
                        {"result": {"reason": "pull request merged"}, "at": now}]},
                    {"tests": [], "results": []},
                ]

        self.assertEqual(usage_view.verified_successes(Store()), 2)


if __name__ == "__main__":
    unittest.main()
