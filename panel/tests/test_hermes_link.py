import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from panel.jobs import JobStore


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        os.chmod(self.root, 0o700)
        jobs = self.root / "hermes-jobs"
        env = {"HERMES_JOBS_DIR": str(jobs), "OPENCODE_JOBS_DB": str(self.root / "db" / "jobs.sqlite3"),
               "PANEL_LANE_SCORE_PATH": str(self.root / "scores.sqlite3")}
        patcher = patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.store = JobStore(self.root / "db" / "jobs.sqlite3")
        self.addCleanup(self.store.close)

    def job(self, steps, **extra):
        job = {"id": "h-test", "title": "test", "text": "public example", "privacy": "public",
               "steps": steps}
        job.update(extra)
        self.store.create(job)
        return job["id"]


def answer(text):
    return lambda prompt: (0, text)


class WorkerTests(Base):
    def test_job_goes_hermes_backup_factory_and_back(self):
        from panel.hermes_link import worker
        hello = Path(os.environ["HERMES_JOBS_DIR"]) / "interop" / "hello.py"

        def write_hello(prompt):
            hello.parent.mkdir(parents=True, exist_ok=True)
            hello.write_text("print('two-way ok')\n")
            return 0, "wrote it\nRESULT: PASS - wrote hello.py"

        job_id = self.job(
            [{"name": "plan", "lane": "hermes"}, {"name": "review", "lane": "hermes-backup"},
             {"name": worker.CHECK_STEP, "lane": "factory"}, {"name": "finish", "lane": "hermes"}],
            checks=[{"argv": ["python3", str(hello)], "expect": "two-way ok"}])
        runners = {"hermes": write_hello, "hermes-backup": answer("ok\nRESULT: PASS - prints it")}
        for _ in range(4):
            worker.run_once(self.store, runners=runners)
            runners["hermes"] = answer("RESULT: PASS - went both ways")
        record = self.store.get(job_id)
        self.assertEqual(record["status"], "done")
        self.assertEqual([r["lane"] for r in record["results"]],
                         ["hermes", "hermes-backup", "factory", "hermes"])
        self.assertTrue(all(r["result"]["passed"] for r in record["results"]))
        self.assertIn("RESULT: PASS", "".join(p.read_text() for p in (
            Path(os.environ["HERMES_JOBS_DIR"]) / job_id).glob("*factory*")))

    def test_handoff_moves_step_to_another_open_lane(self):
        from panel.hermes_link import worker
        job_id = self.job([{"name": "code", "lane": "hermes"}])
        worker.run_once(self.store, runners={"hermes": answer("HANDOFF: hermes-backup - needs a retry"),
                                             "hermes-backup": answer("RESULT: PASS - done")})
        record = self.store.get(job_id)
        self.assertEqual(record["step_lanes"]["0"], "hermes-backup")
        self.assertEqual(record["status"], "done")
        self.assertEqual([r["lane"] for r in record["results"]], ["hermes-backup"])

    def test_handoff_to_an_off_lane_is_refused(self):
        from panel.hermes_link import worker
        job_id = self.job([{"name": "code", "lane": "hermes"}])
        worker.run_once(self.store, runners={"hermes": answer("HANDOFF: gemini - try gemini")})
        record = self.store.get(job_id)
        self.assertNotEqual(record["step_lanes"]["0"], "gemini")

    def test_failure_goes_to_backup_then_stalls_and_tells_micah(self):
        from panel.hermes_link import worker
        job_id = self.job([{"name": "code", "lane": "hermes"}])
        fail = answer("RESULT: FAIL - no network")
        worker.run_once(self.store, runners={"hermes": fail, "hermes-backup": fail})
        self.assertEqual(self.store.get(job_id)["step_lanes"]["0"], "hermes-backup")
        worker.run_once(self.store, runners={"hermes": fail, "hermes-backup": fail})
        self.assertEqual(self.store.get(job_id)["status"], "stalled")
        log = Path(os.environ["HERMES_JOBS_DIR"]) / "STALLED.log"
        self.assertIn("no network", log.read_text())

    def test_missing_result_line_counts_as_failure(self):
        from panel.hermes_link import worker
        self.assertEqual(worker.parse_tail("I think it's fine")[0], "fail")
        self.assertEqual(worker.parse_tail("x\nRESULT: PASS - ok")[:2], ("pass", None))
        self.assertEqual(worker.parse_tail("HANDOFF: muse - review")[:2], ("handoff", "muse"))

    def test_factory_checks_allow_list(self):
        from panel.hermes_link import worker
        jobs = os.environ["HERMES_JOBS_DIR"]
        self.assertTrue(worker._check_allowed(["python", "-m", "pytest", "-q"]))
        self.assertTrue(worker._check_allowed(["python", os.path.join(jobs, "a", "x.py")]))
        self.assertFalse(worker._check_allowed(["python", "-c", "print(1)"]))
        self.assertFalse(worker._check_allowed(["rm", "-rf", "/"]))
        self.assertFalse(worker._check_allowed(["python", "/etc/x.py"]))
        self.assertFalse(worker._check_allowed(["bash", "-c", "ls"]))

    def test_factory_check_catches_a_key_in_touched_files(self):
        from panel.hermes_link import worker
        jobs = Path(os.environ["HERMES_JOBS_DIR"])
        ok_file = jobs / "ok.py"
        jobs.mkdir(parents=True, exist_ok=True)
        ok_file.write_text("print('hi')\n")
        job_id = self.job([{"name": "plan", "lane": "hermes"}, {"name": worker.CHECK_STEP, "lane": "factory"}],
                          checks=[{"argv": ["python3", str(ok_file)], "expect": "hi"}])
        worker.run_once(self.store, runners={"hermes": answer(
            "api_key = sk-abcdefghijklmnopqrstuvwxyz\nRESULT: PASS - done")})
        worker.run_once(self.store, runners={})
        record = self.store.get(job_id)
        self.assertNotEqual(record["status"], "done")
        self.assertIn("key-looking", (jobs / job_id).joinpath(
            next(p.name for p in (jobs / job_id).iterdir() if "factory" in p.name)).read_text())


class McpTests(Base):
    def call(self, *messages):
        from panel.hermes_link import mcp_server
        out = io.StringIO()
        mcp_server.main(io.StringIO("".join(json.dumps(m) + "\n" for m in messages)), out, self.store)
        return [json.loads(line) for line in out.getvalue().splitlines()]

    def tool(self, name, **args):
        reply = self.call({"jsonrpc": "2.0", "id": 9, "method": "tools/call",
                           "params": {"name": name, "arguments": args}})[0]["result"]
        return reply, (None if reply.get("isError") else json.loads(reply["content"][0]["text"]))

    def test_initialize_and_tools(self):
        replies = self.call({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                            {"jsonrpc": "2.0", "method": "notifications/initialized"},
                            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertEqual(len(replies), 2)
        self.assertEqual(len(replies[1]["result"]["tools"]), 8)

    def test_create_claim_handoff_and_result(self):
        _, made = self.tool("jobs_create", title="t", text="public example", kind="report",
                            steps=[{"name": "plan", "lane": "hermes"}, {"name": "review", "lane": "muse"}])
        _, claim = self.tool("jobs_claim")
        self.assertEqual(claim["lane"], "hermes")
        _, saved = self.tool("jobs_result", job_id=made["id"], lease_token=claim["lease_token"],
                             reason="planned", passed=True)
        self.assertTrue(saved["saved"])
        _, listed = self.tool("jobs_list")
        self.assertEqual(listed[0]["step_lane"], "muse")

    def test_refuses_secrets_off_lanes_and_other_lanes(self):
        reply, _ = self.tool("jobs_create", title="t", text="token = abcdefghijkl123",
                             steps=[{"name": "code", "lane": "hermes"}])
        self.assertTrue(reply["isError"])
        reply, _ = self.tool("jobs_create", title="t", text="x", steps=[{"name": "code", "lane": "gemini"}])
        self.assertTrue(reply["isError"])
        reply, _ = self.tool("jobs_claim", lane="codex")
        self.assertTrue(reply["isError"])

    def test_refuses_a_lane_that_cannot_do_this_kind_of_job(self):
        # glm-5.3 is on but has no measured code ability (Muse can code since PR #704).
        reply, _ = self.tool("jobs_create", title="t", text="x", kind="code",
                             steps=[{"name": "review", "lane": "glm-5.3"}])
        self.assertTrue(reply["isError"])
        self.assertIn("glm-5.3", reply["content"][0]["text"])
        _, made = self.tool("jobs_create", title="t", text="x", kind="report",
                            steps=[{"name": "review", "lane": "muse"}])
        self.assertEqual(made["step_lane"], "muse")

    def test_deepseek_never_gets_a_job_made_here(self):
        reply, _ = self.tool("jobs_create", title="t", text="x", steps=[{"name": "code", "lane": "zen-deepseek"}])
        self.assertTrue(reply["isError"])  # off lane; and every job made here is marked legal
        _, made = self.tool("jobs_create", title="t", text="x", steps=[{"name": "code", "lane": "hermes"}])
        self.assertTrue(self.store.get(made["id"])["legal"])


class FakeGitHub:
    def __init__(self):
        self.issues, self.comment_list = {}, {}

    def owner(self):
        return "micah"

    def create_issue(self, title, body, label):
        number = len(self.issues) + 1
        self.issues[number] = {"title": title, "body": body, "label": label, "state": "open"}
        self.comment_list[number] = []
        return number

    def issue(self, number):
        return self.issues[number]

    def comments(self, number):
        return self.comment_list[number]


class RelayTests(Base):
    def test_step_goes_out_to_github_and_comes_back_to_hermes(self):
        from panel.hermes_link import github_relay, worker
        job_id = self.job([{"name": "plan", "lane": "hermes"}, {"name": "review", "lane": "muse"},
                           {"name": "finish", "lane": "hermes"}], kind="report")
        worker.run_once(self.store, runners={"hermes": answer("RESULT: PASS - planned")})
        gh = FakeGitHub()
        events = github_relay.run_once(self.store, gh)
        self.assertEqual(events, ["opened:%s/1#1" % job_id])
        issue = gh.issues[1]
        self.assertEqual(issue["label"], "for-muse")
        self.assertIn("job-result: %s/2 PASS" % job_id, issue["body"])
        self.assertNotIn("bot", issue["body"].lower())
        self.assertEqual(github_relay.run_once(self.store, gh), [])  # nothing yet, no second issue
        self.assertEqual(len(gh.issues), 1)
        gh.comment_list[1].append({"user": {"login": "someone-else"}, "body": "job-result: %s/2 PASS" % job_id})
        self.assertEqual(github_relay.run_once(self.store, gh), [])  # only Micah's account counts
        gh.comment_list[1].append({"user": {"login": "Micah"}, "body": "Looks good.\njob-result: %s/2 PASS - reviewed" % job_id})
        self.assertEqual(github_relay.run_once(self.store, gh), ["returned:%s/1" % job_id])
        worker.run_once(self.store, runners={"hermes": answer("RESULT: PASS - wrapped up")})
        record = self.store.get(job_id)
        self.assertEqual(record["status"], "done")
        self.assertEqual([r["lane"] for r in record["results"]], ["hermes", "muse", "hermes"])

    def test_legal_steps_never_go_to_public_github(self):
        from panel.hermes_link import github_relay
        job_id = self.job([{"name": "review", "lane": "chatgpt"}], text="check the uclrcde quote checker")
        gh = FakeGitHub()
        events = github_relay.run_once(self.store, gh)
        self.assertEqual(gh.issues, {})
        self.assertEqual(events, ["kept-local:%s/0" % job_id])
        self.assertEqual(self.store.get(job_id)["step_lanes"]["0"], "hermes")


class RulesTests(unittest.TestCase):
    def test_sync_replaces_only_the_rules_section(self):
        from panel.hermes_link import rules_sync
        with tempfile.TemporaryDirectory() as tmp:
            soul = Path(tmp) / "SOUL.md"
            soul.write_text("# Who you are\n\nMicah's brain.\n\n# Hard rules (Micah's)\n\n- old rule\n\n# What's going on\n\nrepos\n")
            self.assertTrue(rules_sync.sync(str(soul)))
            text = soul.read_text()
            self.assertNotIn("old rule", text)
            self.assertIn("Qwen4-Max", text)
            self.assertIn("# Who you are", text)
            self.assertIn("# What's going on\n\nrepos", text)
            self.assertFalse(rules_sync.sync(str(soul)))

    def test_every_agent_points_at_the_one_rules_file(self):
        from panel.hermes_link.common import REPO
        for path in ("AGENTS.md", ".clinerules/micah-rules.md", ".openhands/microagents/repo.md"):
            self.assertIn("rules/HARD_RULES.md", (REPO / path).read_text())


if __name__ == "__main__":
    unittest.main()
