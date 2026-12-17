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


HANDED = [{"body": "Taken by Codex CI"}, {"body": "USAGE: Codex OUT · resets Dec 20th. Handed to the Muse lane"}]


class FakeGitHub:
    def __init__(self, issues=(), threads=None):
        self.issues, self.posted, self.added, self.removed, self.pulls = list(issues), [], [], [], []
        self.threads = threads or {}

    def open_issues(self):
        return self.issues

    def comments(self, n):
        return self.threads.get(n, HANDED)

    def comment(self, n, text):
        self.posted.append((n, text))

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

    def test_held_jobs_are_left_alone(self):
        self.assertEqual(oa.eligible([job(5, ["muse-lane", "hold"])]), [])

    def test_only_jobs_codex_handed_off_and_not_built_since(self):
        self.assertTrue(oa.handed_off(HANDED))
        self.assertFalse(oa.handed_off([{"body": "Moved to Muse"}]))
        built = HANDED + [{"body": "Done: draft PR https://github.com/someonee12345678-hue/apccs/pull/451"}]
        self.assertFalse(oa.handed_off(built))
        self.assertTrue(oa.handed_off(built + HANDED[1:]))

    def test_job_another_lane_built_is_skipped(self):
        gh = FakeGitHub([job(416, ["muse-lane"]), job(533, ["muse-lane"])], {416: [{"body": "Moved to Muse"}]})
        self.assertEqual(oa.pick(gh, None, 0)["number"], 533)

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
        self.assertEqual((gh.added, gh.posted), ([], []))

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
        self.assertNotIn("q-secret", gh.posted[-1][1])


class FakeStore:
    def __init__(self, records=None):
        self.records, self.patches = dict(records or {}), {}

    def read(self, n):
        return self.records.get(n)

    def save(self, n, record, patch=None):
        self.records[n] = record
        if patch is not None:
            self.patches[n] = patch


class Handoff(unittest.TestCase):
    """The no-new-key route: builds are saved in this repository for the apccs intake."""

    def test_records_decide_what_is_built(self):
        issue = job(7, ["muse-lane"])
        self.assertTrue(oa.record_allows(None, issue, 0))
        self.assertFalse(oa.record_allows({"status": "taken", "at": 0}, issue, 10))
        self.assertFalse(oa.record_allows({"status": "built", "at": 0}, issue, 10 ** 6))
        self.assertFalse(oa.record_allows({"status": "failed", "at": 0}, issue, 60))
        self.assertTrue(oa.record_allows({"status": "failed", "at": 0}, issue, oa.RETRY_AFTER + 1))
        self.assertFalse(oa.record_allows({"status": "failed", "at": 0}, job(7, ["muse-lane", "oc-failed"]),
                                          oa.RETRY_AFTER + 1))

    def test_a_dead_run_is_marked_failed_not_retried_at_once(self):
        store = FakeStore({7: {"status": "taken", "at": 0}})
        self.assertIsNone(oa.pick(FakeGitHub([job(7, ["muse-lane"])]), store, oa.STALE_TAKEN + 1))
        self.assertEqual(store.records[7]["status"], "failed")

    def test_without_queue_token_the_build_is_saved_not_pushed(self):
        gh, store = FakeGitHub([job(8, ["muse-lane"])]), FakeStore()
        original = oa.handoff_build
        oa.handoff_build = lambda st, issue, env, work, now: st.save(issue["number"], {"status": "built"}, b"p") or "ok"
        try:
            self.assertEqual(oa.main({"GITHUB_TOKEN": "g"}, gh, store, now=lambda: 5), 0)
        finally:
            oa.handoff_build = original
        self.assertEqual((store.records[8]["status"], store.patches[8]), ("built", b"p"))
        self.assertEqual((gh.added, gh.posted, gh.pulls), ([], [], []))

    def test_no_model_key_is_recorded_as_failed(self):
        store = FakeStore()
        self.assertEqual(oa.handoff_build(store, job(9, ["muse-lane"]), {"GITHUB_TOKEN": "g"}, "/nonexistent/x",
                                          now=lambda: 1), "failed")
        self.assertEqual(store.records[9]["why"], ["no model key is set"])

    def test_crash_is_recorded_without_the_token(self):
        gh, store = FakeGitHub([job(3, ["muse-lane"])]), FakeStore()
        original = oa.handoff_build
        oa.handoff_build = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom g-secret"))
        try:
            self.assertEqual(oa.main({"GITHUB_TOKEN": "g-secret"}, gh, store, now=lambda: 5), 0)
        finally:
            oa.handoff_build = original
        self.assertEqual(store.records[3]["status"], "failed")
        self.assertNotIn("g-secret", store.records[3]["why"][0])

    def test_built_record_holds_patch_base_and_workflow_flag(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        src = os.path.join(tmp.name, "src")
        os.makedirs(os.path.join(src, "tools"))
        with open(os.path.join(src, "tools", "run_all_tests.py"), "w") as f:
            f.write("import os\nprint('SAFE TO MERGE' if os.path.exists('ok.txt') else 'FAILED')\n")
        for args in (["git", "init", "-q"], ["git", "config", "user.email", "t@t"], ["git", "config", "user.name", "t"],
                     ["git", "add", "-A"], ["git", "commit", "-qm", "base"]):
            subprocess.run(args, cwd=src, check=True)
        original = oa.sh
        oa.sh = lambda args, cwd, env=None, timeout=None: original(
            [src if a.startswith("https://github.com/") else a for a in args], cwd, env, timeout)
        def runner(args, cwd, env, timeout):
            with open(os.path.join(cwd, "ok.txt"), "w") as f:
                f.write("x")
            return subprocess.CompletedProcess(args, 0, "", "")
        store = FakeStore()
        try:
            result = oa.handoff_build(store, job(4, ["muse-lane"]), {"NVIDIA_API_KEY": "n", "PATH": os.environ["PATH"]},
                                      os.path.join(tmp.name, "work"), runner, now=lambda: 1)
        finally:
            oa.sh = original
        self.assertIn("saved the build of #4", result)
        record = store.records[4]
        self.assertEqual((record["status"], record["lane"], record["files"], record["workflow_files"]),
                         ("built", "nvidia", ["ok.txt"], False))
        self.assertEqual(len(record["base"]), 40)
        self.assertIn(b"ok.txt", store.patches[4])


if __name__ == "__main__":
    unittest.main()
