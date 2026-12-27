"""Bugs from the outside system audit Micah pasted on 25 Dec 2026, reproduced against this branch.

Each test states the behaviour we want. They were marked expectedFailure while the bugs were
there; batch B22 (issue #715) fixed the bugs and removed the markers, so they now run as
ordinary tests that must pass.
"""

import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from panel.tests.test_hermes_link import Base, FakeGitHub, answer


class ReportedBugTests(Base):
    def test_a_model_saying_pass_does_not_set_the_passing_test_flag(self):
        """Bug 1: a lane's own 'RESULT: PASS' records last_test_result=True with no test run."""
        from panel.hermes_link import worker
        job_id = self.job([{"name": "code", "lane": "hermes"}, {"name": "next", "lane": "hermes"}])
        worker.run_once(self.store, runners={"hermes": answer("RESULT: PASS - all good, trust me")})
        context = self.store.public_context(job_id)
        self.assertNotEqual(context["last_test_result"], True)

    def test_a_closed_issue_without_a_result_is_not_a_pass(self):
        """Bug 2: closing a relay issue with no result comment counts as a passed step."""
        from panel.hermes_link import github_relay
        gh = FakeGitHub()
        number = gh.create_issue("job", "body", "chatgpt-job")
        gh.issues[number].update(state="closed", state_reason="completed")
        found = github_relay.find_result(gh, "micah", number, "h-test", 1)
        self.assertFalse(found and found[0], found)

    def test_a_step_cannot_be_planned_onto_a_lane_that_is_off(self):
        """Bug 3: the job record accepts a step on a lane that is switched off (codex is off)."""
        from panel.register import load_register
        lanes = {lane["name"]: lane for lane in load_register()}
        off = next(name for name, lane in lanes.items() if not lane["on"])
        with self.assertRaises(ValueError):
            self.job([{"name": "code", "lane": off}])

    def test_a_corrupted_pause_file_keeps_lanes_paused(self):
        """Bug 4: an unreadable lane-overrides file is ignored, so every paused lane comes back on."""
        from panel.register import apply_lane_overrides
        path = self.root / "lane-overrides.json"
        path.write_text(json.dumps({"paused": {"hermes": {"why": "test", "source": "micah"}}}))
        lanes = [{"name": "hermes", "on": True}, {"name": "muse", "on": True}]
        self.assertFalse(apply_lane_overrides([dict(l) for l in lanes], path=path)[0]["on"])
        path.write_text('{"paused": {"hermes": ')  # cut off mid-write
        result = apply_lane_overrides([dict(l) for l in lanes], path=path)
        self.assertFalse(result[0]["on"], "a damaged pause file switched a paused lane back on")

    def test_long_job_instructions_reach_the_worker_whole(self):
        """Bug 5: the worker prompt keeps only the first 6,000 characters of the job text."""
        from panel.hermes_link import worker
        text = "x" * 7000 + " FINAL RULE: run the tests."
        job_id = self.job([{"name": "code", "lane": "hermes"}], text=text)
        seen = []
        worker.run_once(self.store, runners={"hermes": lambda p: (seen.append(p), (0, "RESULT: PASS - ok"))[1]})
        self.assertTrue(seen)
        self.assertIn("FINAL RULE", seen[0])

    def test_usage_view_counts_auxiliary_model_use(self):
        """Bug 6: hermes-usage adds total_tokens only, missing compression/vision/title calls."""
        from panel.hermes_link import usage_view
        usage = Path(os.environ["HERMES_JOBS_DIR"]) / ".usage"
        usage.mkdir(parents=True)
        (usage / "1-1.json").write_text(json.dumps({  # the shape Hermes 0.23.6 -z --usage-file writes
            "total_tokens": 1000, "api_calls": 2, "input_tokens": 900, "cache_read_tokens": 0,
            "auxiliary": {"api_calls": 1, "input_tokens": 5000, "output_tokens": 500, "total_tokens": 5500,
                          "by_task": {"compression": {"input_tokens": 5000, "output_tokens": 500}}},
            "total_including_auxiliary": {"total_tokens": 6500, "api_calls": 3}}))
        totals = usage_view.hermes_totals()
        self.assertEqual(totals["month"]["tokens"], 6500)


if __name__ == "__main__":
    unittest.main()


class HealthCheckProcessNames(unittest.TestCase):
    """26 Dec check: the 30-minute health check looks for processes that no longer exist."""

    def test_check_loops_sees_supervisor_and_gateway(self):
        from panel.hermes_link import watch
        # What `ps` shows on Micah's phone since the one-process supervisor (25 Dec):
        cmdlines = ["/data/data/com.termux/files/usr/bin/python -m panel.hermes_link.supervisor",
                    "python -c from hermes_cli.main import main; sys.exit(main()) gateway run"]
        import re
        old = watch.running
        watch.running = lambda pattern: any(re.search(pattern, c) for c in cmdlines)
        try:
            self.assertEqual(watch.check_loops(heal=False), [])
        finally:
            watch.running = old

    def test_check_loops_needs_no_job_loop_once_hermes_takes_no_jobs(self):
        import re
        import tempfile
        from panel.hermes_link import watch
        cmdlines = ["python -c from hermes_cli.main import main; sys.exit(main()) gateway run"]
        old_running, old_home = watch.running, watch.HOME
        watch.running = lambda pattern: any(re.search(pattern, c) for c in cmdlines)
        try:
            with tempfile.TemporaryDirectory() as home:
                watch.HOME = home  # no ~/.termux/boot/hermes-link: the job loops are off on purpose
                self.assertEqual(watch.check_loops(heal=False), [])
                cmdlines.clear()
                self.assertEqual([k for k, _, _ in watch.check_loops(heal=False)],
                                 ["loop:Hermes gateway (runs the scheduler)"])
        finally:
            watch.running, watch.HOME = old_running, old_home
