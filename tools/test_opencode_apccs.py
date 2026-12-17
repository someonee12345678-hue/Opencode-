"""Tests for tools/opencode_apccs.py. Fakes only, no network.

Inputs: none. Outputs: unittest results. Errors: failures are reported by unittest.
"""
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import opencode_apccs as oa  # noqa: E402

BODY = "Repository: someonee12345678-hue/apccs\n\nDo a thing.\n\n## Pull request\nOpen a pull request (not a draft) titled \"Do the thing\".\n\n---\nfooter"


def job(n, names, body=BODY):
    return {"number": n, "title": f"Job {n}", "body": body, "labels": [{"name": x} for x in names]}


class FakeGitHub:
    def __init__(self, issues=()):
        self.issues, self.comments, self.added, self.removed, self.pulls = list(issues), [], [], [], []

    def open_issues(self):
        return self.issues

    def comment(self, n, text):
        self.comments.append((n, text))

    def add_label(self, n, name):
        self.added.append((n, name))

    def remove_label(self, n, name):
        self.removed.append((n, name))

    def call(self, path, method="GET", payload=None):
        self.pulls.append(payload)
        return {"number": 900}


class Pick(unittest.TestCase):
    def test_only_handed_off_public_apccs_jobs_oldest_first(self):
        issues = [job(9, ["muse-lane"]), job(5, ["muse-lane"]), job(6, ["muse-lane", "oc-taken"]),
                  job(7, ["muse-lane", "oc-failed"]), job(8, ["codex-ci"]),
                  job(4, ["muse-lane"], "Repository: someonee12345678-hue/uclrcde\nprivate"),
                  dict(job(3, ["muse-lane"]), pull_request={})]
        self.assertEqual([i["number"] for i in oa.eligible(issues)], [5, 9])

    def test_two_repository_lines_are_refused(self):
        body = "Repository: someonee12345678-hue/apccs\nRepository: someonee12345678-hue/uclrcde\n"
        self.assertIsNone(oa.target_of(body))

    def test_task_stops_at_footer(self):
        self.assertNotIn("footer", oa.task_of(BODY))


class Lanes(unittest.TestCase):
    env = {"NVIDIA_API_KEY": "n", "GROQ_API_KEY": "g", "OPENCODE_API_KEY": "z"}

    def test_legal_work_never_goes_to_zen(self):
        self.assertEqual(oa.lanes_for("Fix the case law search for a court form", self.env), ["nvidia", "groq"])

    def test_other_work_uses_zen_after_nvidia(self):
        self.assertEqual(oa.lanes_for("Fix the usage view", self.env), ["nvidia", "zen"])

    def test_lanes_without_a_key_are_skipped(self):
        self.assertEqual(oa.lanes_for("Fix the usage view", {"OPENCODE_API_KEY": "z"}), ["zen"])


class Words(unittest.TestCase):
    def test_title_and_draft_follow_the_job(self):
        issue = job(1, ["muse-lane"])
        self.assertEqual(oa.pr_title(issue), "Do the thing")
        self.assertTrue(oa.wants_ready(issue))
        self.assertFalse(oa.wants_ready(job(1, [], "Repository: someonee12345678-hue/apccs\nOpen a draft.")))

    def test_secrets_are_redacted(self):
        self.assertEqual(oa.redact("push to https://x:tok123@github", ["tok123", ""]), "push to https://x:***@github")


class LaneRun(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.work = self.tmp.name
        for args in (["git", "init", "-q"], ["git", "config", "user.email", "t@t"], ["git", "config", "user.name", "t"]):
            subprocess.run(args, cwd=self.work, check=True)
        os.makedirs(os.path.join(self.work, "tools"))
        with open(os.path.join(self.work, "tools", "run_all_tests.py"), "w") as f:
            f.write("import os\nprint('SAFE TO MERGE' if os.path.exists('ok.txt') else 'FAILED')\n")
        subprocess.run(["git", "add", "-A"], cwd=self.work, check=True)
        subprocess.run(["git", "commit", "-qm", "base"], cwd=self.work, check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def fake(self, writes, seen):
        def runner(args, cwd, env, timeout):
            seen.append(env)
            name = writes.pop(0) if writes else None
            if name:
                with open(os.path.join(cwd, name), "w") as f:
                    f.write("x")
            return subprocess.CompletedProcess(args, 0, "", "")
        return runner

    def test_success_and_model_gets_only_its_own_key(self):
        seen = []
        env = {"NVIDIA_API_KEY": "n", "OPENCODE_API_KEY": "z", "QUEUE_TOKEN": "q", "PATH": os.environ["PATH"]}
        self.assertEqual(oa.run_lane("nvidia", "p", self.work, env, self.fake(["ok.txt"], seen)), "")
        self.assertEqual(seen[0].get("NVIDIA_API_KEY"), "n")
        self.assertNotIn("QUEUE_TOKEN", seen[0])
        self.assertNotIn("OPENCODE_API_KEY", seen[0])

    def test_no_changes_is_a_failure(self):
        self.assertEqual(oa.run_lane("nvidia", "p", self.work, {"NVIDIA_API_KEY": "n"}, self.fake([None], [])),
                         "made no changes")

    def test_one_repair_round(self):
        self.assertEqual(oa.run_lane("nvidia", "p", self.work, {"NVIDIA_API_KEY": "n"},
                                     self.fake(["a.txt", "ok.txt"], [])), "")
        self.assertEqual(oa.run_lane("nvidia", "p", self.work, {"NVIDIA_API_KEY": "n"},
                                     self.fake(["a.txt", "b.txt"], [])), "tests still fail after one repair round")


class Main(unittest.TestCase):
    def test_missing_token_stops(self):
        gh = FakeGitHub([job(1, ["muse-lane"])])
        self.assertEqual(oa.main({}, gh), 0)
        self.assertEqual((gh.added, gh.comments), ([], []))

    def test_nothing_waiting(self):
        gh = FakeGitHub([job(1, ["codex-ci"])])
        self.assertEqual(oa.main({"QUEUE_TOKEN": "q"}, gh), 0)
        self.assertEqual(gh.added, [])

    def test_no_model_key_marks_failed(self):
        gh = FakeGitHub()
        self.assertEqual(oa.build(gh, job(2, ["muse-lane"]), {"QUEUE_TOKEN": "q"}, "/nonexistent/x"), "no model key")
        self.assertIn((2, "oc-failed"), gh.added)

    def test_crash_releases_the_job(self):
        gh = FakeGitHub([job(3, ["muse-lane"])])
        original = oa.build
        oa.build = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom q-secret"))
        try:
            self.assertEqual(oa.main({"QUEUE_TOKEN": "q-secret"}, gh), 0)
        finally:
            oa.build = original
        self.assertIn((3, "oc-failed"), gh.added)
        self.assertIn((3, "oc-taken"), gh.removed)
        self.assertNotIn("q-secret", gh.comments[-1][1])


if __name__ == "__main__":
    unittest.main()
