"""Tests for the Hermes pickup. No network, no GitHub, no Hermes: everything is faked."""

import json
import os
import re
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pickup  # noqa: E402

NOW = datetime(2026, 12, 27, 18, 0, tzinfo=timezone.utc)
REPO = pickup.OWNER_REPO


def issue(number, labels=(), title="Build a thing", body="Do the work.", author="micah",
          created="2026-12-25T00:00:00Z"):
    return {"number": number, "state": "open", "title": title, "body": body,
            "user": {"login": author}, "labels": [{"name": l} for l in labels],
            "created_at": created, "html_url": "https://github.com/%s/issues/%d" % (REPO, number)}


class FakeGitHub(pickup.GitHub):
    def __init__(self, issues, comments=None, branches=(), pr_bodies=None, pulls=None):
        super().__init__(runner=self.fake)
        self.issues = issues
        self.comments = comments or {}
        self.branches = set(branches)
        self.pr_bodies = pr_bodies or {}
        self.pulls = pulls or {}
        self.posts = []

    def fake(self, args, stdin=None):
        method = "GET"
        if args[0] == "-X":
            method, args = args[1], args[2:]
        path = args[0]
        if method == "POST":
            self.posts.append((path, json.loads(stdin)))
            return 0, "{}", ""
        if path == "/user":
            return 0, json.dumps({"login": "micah"}), ""
        m = re.match(r"/repos/[^/]+/[^/]+/git/ref/heads/chatgpt/job-(\d+)$", path)
        if m:
            if int(m.group(1)) in self.branches:
                return 0, json.dumps({"ref": "x"}), ""
            return 1, "", "gh: Not Found (HTTP 404)"
        m = re.match(r"/repos/[^/]+/[^/]+/issues/(\d+)/comments", path)
        if m:
            return 0, json.dumps(self.comments.get(int(m.group(1)), []) if "page=1" in path else []), ""
        if path.startswith("/search/issues"):
            n = int(re.search(r"%23(\d+)", path).group(1))
            items = [{"body": b} for b in self.pr_bodies.get(n, [])]
            return 0, json.dumps({"items": items}), ""
        m = re.match(r"/repos/[^/]+/[^/]+/pulls\?state=all&head=[^:]+:hermes/job-(\d+)", path)
        if m:
            pull = self.pulls.get(int(m.group(1)))
            return 0, json.dumps([pull] if pull else []), ""
        if path.startswith("/repos/%s/issues?" % REPO):
            if "page=1" not in path:
                return 0, "[]", ""
            label = re.search(r"labels=([^&]+)", path)
            if label:
                found = [i for i in self.issues if label.group(1) in {l["name"] for l in i["labels"]}]
            else:
                found = list(self.issues)
            return 0, json.dumps(found), ""
        return 1, "", "unexpected %s %s" % (method, path)


class Home(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = mock.patch.dict(os.environ, {"HERMES_PICKUP_HOME": self.tmp.name}, clear=False)
        self.env.start()
        os.environ.pop("HERMES_PICKUP_MODEL", None)

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()


class PickTests(Home):
    def test_hermes_job_comes_before_a_takeover(self):
        gh = FakeGitHub([issue(5, ["chatgpt-job"]), issue(9, ["hermes-job"], created="2026-12-27T17:00:00Z")])
        repo, item, _, reason = pickup.pick(gh, "micah", now=NOW)
        self.assertEqual((item["number"], reason), (9, "hermes-job"))

    def test_title_starting_hermes_is_a_job(self):
        gh = FakeGitHub([issue(4, title="Hermes: pickup test")])
        self.assertEqual(pickup.pick(gh, "micah", now=NOW)[1]["number"], 4)

    def test_chatgpt_job_older_than_a_day_with_no_progress_is_taken_over(self):
        gh = FakeGitHub([issue(5, ["chatgpt-job"])])
        self.assertEqual(pickup.pick(gh, "micah", now=NOW)[3], "takeover")

    def test_young_chatgpt_job_is_left_to_chatgpt(self):
        gh = FakeGitHub([issue(5, ["chatgpt-job"], created="2026-12-27T00:00:00Z")])
        self.assertIsNone(pickup.pick(gh, "micah", now=NOW))

    def test_chatgpt_branch_pr_or_result_counts_as_progress(self):
        marker = "done <!-- chatgpt-result:5:0123456789abcdef -->"
        for gh in (FakeGitHub([issue(5, ["chatgpt-job"])], branches={5}),
                   FakeGitHub([issue(5, ["chatgpt-job"])], pr_bodies={5: ["Continues #5\nstuff"]}),
                   FakeGitHub([issue(5, ["chatgpt-job"])], comments={5: [{"body": marker}]})):
            self.assertIsNone(pickup.pick(gh, "micah", now=NOW))

    def test_a_pr_for_another_job_is_not_progress(self):
        gh = FakeGitHub([issue(5, ["chatgpt-job"])], pr_bodies={5: ["Continues #55"]})
        self.assertIsNotNone(pickup.pick(gh, "micah", now=NOW))

    def test_held_legal_and_other_peoples_issues_are_never_taken(self):
        gh = FakeGitHub([issue(1, ["hermes-job", "hold"]), issue(2, ["hermes-job", "hold-legal"]),
                         issue(3, ["hermes-job"], body="Work on uclrcde"),
                         issue(4, ["hermes-job"], author="someone-else"),
                         issue(6, ["chatgpt-job", "legal"])])
        self.assertIsNone(pickup.pick(gh, "micah", now=NOW))

    def test_apccs_panel_job_is_taken_but_apccs_legal_work_is_not(self):
        gh = FakeGitHub([issue(3, ["hermes-job"], body="Fix the apccs Conductor. Never send legal text.")])
        self.assertEqual(pickup.pick(gh, "micah", now=NOW)[1]["number"], 3)
        gh = FakeGitHub([issue(3, ["hermes-job"], body="apccs: add the case law search")])
        self.assertIsNone(pickup.pick(gh, "micah", now=NOW))

    def test_claimed_job_is_skipped_until_micah_says_retry(self):
        claim = {"body": "taking it " + pickup.CLAIM_MARK.format(n=9)}
        gh = FakeGitHub([issue(9, ["hermes-job"])], comments={9: [claim]})
        self.assertIsNone(pickup.pick(gh, "micah", now=NOW))
        gh = FakeGitHub([issue(9, ["hermes-job"])], comments={9: [claim, {"body": "hermes retry"}]})
        self.assertEqual(pickup.pick(gh, "micah", now=NOW)[1]["number"], 9)


class ReadyTests(unittest.TestCase):
    wifi = {"supplicant_state": "COMPLETED"}

    def test_takeover_waits_for_charging_on_wifi(self):
        self.assertEqual(pickup.phone_ready(True, {"plugged": "UNPLUGGED"}, self.wifi), (False, "not charging"))
        self.assertTrue(pickup.phone_ready(True, {"plugged": "PLUGGED_AC"}, self.wifi)[0])
        self.assertFalse(pickup.phone_ready(True, {"plugged": "PLUGGED_AC"}, {"supplicant_state": "SCANNING"})[0])

    def test_explicit_job_runs_on_wifi_without_charging(self):
        self.assertTrue(pickup.phone_ready(False, {"plugged": "UNPLUGGED"}, self.wifi)[0])

    def test_unknown_wifi_fails_closed(self):
        with mock.patch.object(pickup, "_termux_json", return_value=None):
            self.assertFalse(pickup.phone_ready(False)[0])


class ModelTests(Home):
    def test_no_model_flag_when_using_hermes_own_setting(self):
        argv, env = pickup.hermes_call("do it", pickup.hermes_flags(run=fake_run()))
        self.assertEqual(argv, ["hermes", "-s", "micah-autopilot", "-z", "do it"]
                         if Path("~/.hermes/skills/micah-autopilot/SKILL.md").expanduser().exists()
                         else ["hermes", "-z", "do it"])
        self.assertEqual(env, {})

    def test_default_model_is_hermes_own_and_deepseek_is_refused(self):
        self.assertEqual(pickup.model(), "")
        os.environ["HERMES_PICKUP_MODEL"] = "deepseek-v4.1-flash"
        with self.assertRaises(ValueError):
            pickup.model()

    def test_call_passes_only_flags_this_hermes_lists(self):
        os.environ["HERMES_PICKUP_MODEL"] = "glm-5.3"
        flags = pickup.hermes_flags(run=fake_run(help_text=HELP_0236))
        argv, env = pickup.hermes_call("do it", flags, "/tmp/u.json")
        self.assertEqual(argv[:3], ["hermes", "--model", "glm-5.3"])
        self.assertEqual(argv[-2:], ["-z", "do it"])
        self.assertNotIn("--max-turns", argv)   # 0.23.6 read the 1 after it as a command
        self.assertNotIn("--usage-file", argv)
        self.assertEqual(env["HERMES_INFERENCE_MODEL"], "glm-5.3")

    def test_newer_hermes_gets_turn_cap_and_usage_file(self):
        os.environ["HERMES_PICKUP_MODEL"] = "glm-5.3"
        flags = pickup.hermes_flags(run=fake_run(help_text=HELP_0236 + "\n  --max-turns N\n  --usage-file PATH\n"))
        argv, _ = pickup.hermes_call("do it", flags, "/tmp/u.json")
        self.assertIn("--max-turns", argv)
        self.assertIn("--usage-file", argv)

    def test_unreadable_help_falls_back_to_one_shot_and_the_model_setting(self):
        os.environ["HERMES_PICKUP_MODEL"] = "glm-5.3"
        argv, env = pickup.hermes_call("do it", pickup.hermes_flags(run=fake_run(help_text="")))
        self.assertEqual(argv, ["hermes", "-z", "do it"])
        self.assertEqual(env["HERMES_INFERENCE_MODEL"], "glm-5.3")

    def test_check_model_uses_the_job_call(self):
        os.environ["HERMES_PICKUP_MODEL"] = "glm-5.3"
        made = []
        ok, detail = pickup.check_model(run=fake_run(stdout="OK", made=made))
        self.assertTrue(ok, detail)
        self.assertEqual(made[0][:3], ["hermes", "--model", "glm-5.3"])
        ok, detail = pickup.check_model(run=fake_run(stdout="", code=2, stderr="hermes: '1' is not a `hermes` command"))
        self.assertFalse(ok)
        self.assertIn("not a", detail)


HELP_0236 = """usage: hermes [-h] [-m MODEL] [-s SKILLS] [-z PROMPT] {chat,cron,config,dashboard,gateway} ...
options:
  -m MODEL, --model MODEL   model for this run
  -s SKILLS, --skills SKILLS
  -z PROMPT                 one-shot
"""


def fake_run(stdout="RESULT: PASS - opened the pull request", code=0, made=None, help_text=None,
             stderr="boom"):
    help_text = HELP_0236 if help_text is None else help_text

    def run(cmd, **kwargs):
        if cmd == ["hermes", "--help"]:
            return SimpleNamespace(returncode=0, stdout=help_text, stderr="")
        if cmd[:2] == ["git", "clone"]:
            Path(cmd[-1], ".git", "info").mkdir(parents=True)
        if cmd and cmd[0] == "hermes" and made is not None:
            made.append(cmd)
        return SimpleNamespace(returncode=code if cmd[0] == "hermes" else 0,
                               stdout=stdout if cmd[0] == "hermes" else "", stderr=stderr)
    return run


class JobTests(Home):
    def ready(self, need_charging):
        return True, ""

    def test_takeover_claims_labels_runs_and_reports_the_pull_request(self):
        pull = {"html_url": "https://github.com/%s/pull/77" % REPO}
        gh = FakeGitHub([issue(5, ["chatgpt-job"])], pulls={5: pull})
        made = []
        self.assertEqual(pickup.run_once(gh, now=NOW, ready=self.ready, run=fake_run(made=made)), "done")
        bodies = [body for path, body in gh.posts]
        self.assertIn(pickup.CLAIM_MARK.format(n=5), bodies[0]["body"])
        self.assertEqual(bodies[1], {"labels": ["hermes-job"]})
        self.assertIn(pull["html_url"], bodies[2]["body"])
        self.assertIn(pickup.RESULT_MARK.format(n=5, status="done"), bodies[2]["body"])
        self.assertEqual(len(made), 1)
        self.assertNotIn("--model", made[0])  # Hermes's own model setting

    def test_job_text_goes_in_a_file_kept_out_of_git(self):
        gh = FakeGitHub([issue(9, ["hermes-job"], body="the details")])
        pickup.run_once(gh, now=NOW, ready=self.ready, run=fake_run())
        work = Path(self.tmp.name, "work", "opencode-9")
        self.assertIn("the details", (work / "JOB.md").read_text())
        self.assertIn("JOB.md", (work / ".git" / "info" / "exclude").read_text())

    def test_stop_is_reported_on_the_issue_and_on_the_phone(self):
        gh = FakeGitHub([issue(9, ["hermes-job"])])
        with mock.patch.object(pickup, "notify") as notify:
            status = pickup.run_once(gh, now=NOW, ready=self.ready,
                                     run=fake_run("RESULT: FAIL - tests failed", code=2))
        self.assertEqual(status, "stopped")
        self.assertIn("hermes retry", gh.posts[-1][1]["body"])
        self.assertIn("tests failed", gh.posts[-1][1]["body"])
        notify.assert_called_once()

    def test_waiting_phone_makes_no_github_writes(self):
        gh = FakeGitHub([issue(5, ["chatgpt-job"])])
        self.assertEqual(pickup.run_once(gh, now=NOW, ready=lambda n: (False, "not charging"),
                                         run=fake_run()), "waiting")
        self.assertEqual(gh.posts, [])
        self.assertIn("not charging", Path(self.tmp.name, "STATUS.md").read_text())

    def test_daily_cap_stops_new_jobs(self):
        os.environ["HERMES_PICKUP_DAILY_CAP"] = "1"
        try:
            gh = FakeGitHub([issue(9, ["hermes-job"]), issue(10, ["hermes-job"])])
            pickup.run_once(gh, now=NOW, ready=self.ready, run=fake_run())
            self.assertEqual(pickup.run_once(gh, now=NOW, ready=self.ready, run=fake_run()), "capped")
        finally:
            os.environ.pop("HERMES_PICKUP_DAILY_CAP")

    def test_nothing_waiting_is_idle(self):
        self.assertEqual(pickup.run_once(FakeGitHub([]), now=NOW, ready=self.ready, run=fake_run()), "idle")

    def test_github_failure_notifies(self):
        gh = FakeGitHub([])
        gh.runner = lambda args, stdin=None: (1, "", "HTTP 401")
        with mock.patch.object(pickup, "notify") as notify:
            self.assertEqual(pickup.run_once(gh, now=NOW, ready=self.ready, run=fake_run()), "error")
        notify.assert_called_once()


if __name__ == "__main__":
    unittest.main()
