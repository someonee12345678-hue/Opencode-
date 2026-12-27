"""Hermes autopilot: routing, GitHub intake, lane watch, usage view, relay backups, installer."""

import io
import json
import sys
import os
import shutil
import stat
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from panel.tests.test_hermes_link import Base

REPO = Path(__file__).resolve().parents[2]
OWNER = "micah"


def lanes(**changes):
    from panel.register import load_register
    result = {lane["name"]: lane for lane in load_register(overrides=False)}
    for name, on in changes.items():
        result[name.replace("_", "-")]["on"] = on
    return result


class RegisterOverlayTests(Base):
    def write(self, data):
        path = Path(os.environ["OPENCODE_JOBS_DB"]).with_name("lane-overrides.json")
        path.write_text(json.dumps(data))
        return path

    def test_overlay_pauses_lanes_and_never_turns_one_on(self):
        from panel.register import load_register
        self.write({"paused": {"muse": {"why": "out"}, "gemini": {"why": "x"}}, "on": ["gemini"]})
        by = {l["name"]: l for l in load_register()}
        self.assertFalse(by["muse"]["on"])
        self.assertEqual(by["muse"]["paused"], "out")
        self.assertFalse(by["gemini"]["on"])
        self.assertTrue(by["chatgpt"]["on"])

    def test_dated_pause_lapses_by_itself(self):
        from panel.register import apply_lane_overrides, load_register
        path = self.write({"paused": {"muse": {"why": "out", "until": "2027-01-01"}}})
        fresh = load_register(overrides=False)
        before = apply_lane_overrides([dict(l) for l in fresh], path, now=time.mktime((2026, 12, 25, 12, 0, 0, 0, 0, -1)))
        after = apply_lane_overrides([dict(l) for l in fresh], path, now=time.mktime((2027, 1, 1, 12, 0, 0, 0, 0, -1)))
        self.assertFalse(next(l for l in before if l["name"] == "muse")["on"])
        self.assertTrue(next(l for l in after if l["name"] == "muse")["on"])

    def test_paused_lane_cannot_be_given_a_step(self):
        self.write({"paused": {"muse": {"why": "out"}}})
        self.store.create({"id": "j1", "text": "public", "kind": "report", "privacy": "public",
                           "steps": [{"name": "report", "lane": "muse"}]})
        try:
            claim = self.store.claim("muse")
        except PermissionError:
            claim = None
        self.assertIsNone(claim)


class RouteTests(unittest.TestCase):
    def plan(self, title, text="", labels=(), repo="someonee12345678-hue/Opencode-", **lane_changes):
        from panel.hermes_link import autoroute
        return autoroute.plan(title, text, labels, repo, lanes=lanes(**lane_changes))

    def test_small_code_stays_on_the_phone(self):
        p = self.plan("Fix the watchdog script")
        self.assertEqual(p["kind"], "code")
        self.assertEqual([s["lane"] for s in p["steps"]], ["hermes", "hermes", "hermes-backup", "hermes"])

    def test_big_code_goes_to_muse_as_one_batch(self):
        p = self.plan("Build the lane list screen [big]")
        self.assertEqual(p["size"], "big")
        self.assertEqual([(s["name"], s["lane"]) for s in p["steps"]],
                         [("plan", "hermes"), ("code", "muse"), ("review", "hermes"), ("report", "hermes")])

    def test_paused_muse_goes_to_its_backup_then_to_hermes(self):
        p = self.plan("Research local model limits", labels=["big"], muse=False)
        self.assertEqual(p["steps"][1]["lane"], "chatgpt")
        p = self.plan("Research local model limits", labels=["big"], muse=False, chatgpt=False)
        self.assertEqual(p["steps"][1]["lane"], "hermes")
        self.assertTrue(p["why"])

    def test_legal_work_never_leaves_the_phone(self):
        for args in (("Write the quote checker [big]", "", (), "someonee12345678-hue/uclrcde"),
                     ("Summarise the affidavit rules", "", ("big",), "someonee12345678-hue/Opencode-")):
            p = self.plan(*args)
            self.assertTrue(p["legal"])
            self.assertTrue(all(s["lane"] in ("hermes", "hermes-backup") for s in p["steps"]), p["steps"])

    def test_check_lines_add_phone_checks_after_the_code_step(self):
        p = self.plan("Fix the parser", "Check: python3 -m pytest tests -q")
        self.assertEqual([s["name"] for s in p["steps"]], ["plan", "code", "phone-checks", "review", "report"])
        self.assertEqual(p["checks"][0]["argv"], ["python3", "-m", "pytest", "tests", "-q"])

    def test_night_tag(self):
        self.assertEqual(self.plan("Hermes: big scrape [night]")["when"], "night")


class FakeGH:
    def __init__(self):
        self.issues = {}      # (repo, n) -> issue
        self.posted = []
        self.dispatched = []
        self.wake_issue = None
        self.comments_by = {}
        self.run_list = {}
        self.pull_state = "open"

    def owner(self):
        return OWNER

    def add(self, repo, number, title, body="", labels=("hermes-job",), user=OWNER,
            created="2099-01-01T00:00:00Z"):
        self.issues[(repo, number)] = {"number": number, "title": title, "body": body,
                                       "labels": [{"name": l} for l in labels], "user": {"login": user},
                                       "created_at": created, "state": "open",
                                       "html_url": "https://github.com/%s/issues/%d" % (repo, number)}

    def labelled_issues(self, label, repo=None):
        return [i for (r, n), i in sorted(self.issues.items()) if (repo is None or r == repo)
                and any(l["name"] == label for l in i["labels"])]

    def owner_issues(self, owner, repo=None):
        return [i for (r, n), i in sorted(self.issues.items()) if r == repo and i["user"]["login"] == owner]

    def comment(self, number, body, repo=None):
        self.posted.append((repo, number, body))

    def issue(self, number):
        return next(i for (r, n), i in self.issues.items() if n == number)

    def comments(self, number, repo=None):
        return self.comments_by.get(number, [])

    def file_text(self, path, ref, repo=None):
        if self.wake_issue is None:
            raise RuntimeError("no wake file")
        return json.dumps({"issue_number": self.wake_issue})

    def dispatch(self, workflow, inputs=None, repo=None, ref="main"):
        self.dispatched.append((workflow, inputs))
        self.wake_issue = int(inputs["issue"])
        return True

    def runs(self, repo=None, branch="main", per_page=30):
        return self.run_list.get(repo, [])

    def pull(self, number, repo=None):
        return {"state": self.pull_state, "html_url": "https://github.com/x/pull/%d" % number}


class IntakeTests(Base):
    def setUp(self):
        super().setUp()
        p = patch.dict(os.environ, {"HERMES_INTAKE_REPOS": "o/Opencode-,o/uclrcde"})
        p.start()
        self.addCleanup(p.stop)

    def test_owner_issue_becomes_a_routed_job_and_others_are_ignored(self):
        from panel.hermes_link import intake
        gh = FakeGH()
        gh.add("o/Opencode-", 5, "Fix the watchdog script")
        gh.add("o/Opencode-", 6, "Do my bidding", user="stranger")
        events = intake.run_once(self.store, gh)
        self.assertIn("taken:o/Opencode-#5 as gh-opencode-5", events)
        self.assertIn("ignored:o/Opencode-#6", events)
        record = self.store.get("gh-opencode-5")
        self.assertEqual(record["step_lanes"]["0"], "hermes")
        self.assertIsNone(self.store.get("gh-opencode-6"))
        self.assertEqual(intake.run_once(self.store, gh), [])  # nothing twice

    def test_title_prefix_works_without_a_label_but_only_for_new_issues(self):
        from panel.hermes_link import intake
        gh = FakeGH()
        gh.add("o/Opencode-", 7, "Hermes: tidy the logs", labels=(), created="2000-01-01T00:00:00Z")
        intake.run_once(self.store, gh)
        self.assertIsNone(self.store.get("gh-opencode-7"))
        gh.add("o/Opencode-", 8, "Hermes: tidy the logs again", labels=())
        intake.run_once(self.store, gh)
        self.assertIsNotNone(self.store.get("gh-opencode-8"))

    def test_night_jobs_wait_for_charging_wifi_and_night(self):
        from panel.hermes_link import intake
        gh = FakeGH()
        gh.add("o/Opencode-", 9, "Scrape the list [night]")
        self.assertIn("held-for-night:o/Opencode-#9", intake.run_once(self.store, gh, ready=lambda: False))
        self.assertIsNone(self.store.get("gh-opencode-9"))
        intake.run_once(self.store, gh, ready=lambda: True)
        self.assertIsNotNone(self.store.get("gh-opencode-9"))
        self.assertFalse(intake.night_ready(time.mktime((2026, 12, 25, 14, 0, 0, 0, 0, -1)),
                                            {"plugged": "PLUGGED_AC"}, {"supplicant_state": "COMPLETED"}))
        self.assertTrue(intake.night_ready(time.mktime((2026, 12, 25, 23, 0, 0, 0, 0, -1)),
                                           {"plugged": "PLUGGED_AC"}, {"supplicant_state": "COMPLETED"}))
        self.assertFalse(intake.night_ready(time.mktime((2026, 12, 25, 23, 0, 0, 0, 0, -1)),
                                            {"plugged": "UNPLUGGED"}, {"supplicant_state": "COMPLETED"}))

    def test_finished_job_gets_one_comment_and_legal_text_stays_home(self):
        from panel.hermes_link import intake, worker
        gh = FakeGH()
        gh.add("o/Opencode-", 5, "Summary of local logs")
        gh.add("o/uclrcde", 3, "Check the quote rule for the court form")
        intake.run_once(self.store, gh)
        secret_reason = "RESULT: PASS - the court rule says X about Y"
        for _ in range(4):
            worker.run_once(self.store, runners={"hermes": lambda p: (0, secret_reason),
                                                 "hermes-backup": lambda p: (0, secret_reason)})
        intake.run_once(self.store, gh)
        bodies = {(r, n): b for r, n, b in gh.posted}
        self.assertIn("Hermes finished this job.", bodies[("o/Opencode-", 5)])
        self.assertNotIn("court rule", bodies[("o/uclrcde", 3)])
        self.assertIn("stays on the phone", bodies[("o/uclrcde", 3)])
        intake.run_once(self.store, gh)
        self.assertEqual(len(gh.posted), 2)


class RelayBackupTests(Base):
    def test_quiet_github_lane_hands_its_step_to_the_backup(self):
        from panel.hermes_link import github_relay
        job_id = self.job([{"name": "report", "lane": "muse"}], kind="report")
        claim = self.store.claim("muse", lease_seconds=3600)
        state = {"%s/0" % job_id: {"issue": 12, "lane": "muse", "token": claim["lease_token"],
                                   "opened": time.time() - 40 * 3600}}
        moved = github_relay.move_if_stale(self.store, state, "%s/0" % job_id, state["%s/0" % job_id])
        self.assertEqual(moved, "moved:%s/0->chatgpt" % job_id)
        self.assertEqual(self.store.get(job_id)["step_lanes"]["0"], "chatgpt")
        self.assertEqual(state, {})

    def test_chatgpt_is_woken_for_the_next_job_only_after_an_answer(self):
        from panel.hermes_link import github_relay
        gh = FakeGH()
        gh.add("r", 697, "job 1", labels=("chatgpt-job",))
        gh.add("r", 698, "job 2", labels=("chatgpt-job",))
        gh.wake_issue = 697
        state = {}
        self.assertIsNone(github_relay.drive_chatgpt_wake(gh, state, OWNER))
        self.assertEqual(gh.dispatched, [])
        gh.comments_by[697] = [{"user": {"login": OWNER},
                                "body": "done <!-- chatgpt-result:697:0123456789abcdef -->"}]
        self.assertEqual(github_relay.drive_chatgpt_wake(gh, state, OWNER), "woke-chatgpt:#698")
        self.assertEqual(gh.dispatched, [("wake-chatgpt.yml", {"issue": "698"})])

    def test_unanswered_chatgpt_job_is_told_once(self):
        from panel.hermes_link import github_relay
        gh = FakeGH()
        gh.add("r", 697, "job 1", labels=("chatgpt-job",))
        gh.wake_issue = 697
        state = {"_wake": {"since": {"697": time.time() - 31 * 3600}}}
        self.assertEqual(github_relay.drive_chatgpt_wake(gh, state, OWNER), "chatgpt-stale:#697")
        self.assertIsNone(github_relay.drive_chatgpt_wake(gh, state, OWNER))


class WatchTests(Base):
    def test_problems_are_told_once_and_written_to_status(self):
        from panel.hermes_link import watch
        check = lambda: [("x", "Something broke.", "https://example.org")]
        out, problems = watch.run(store=self.store, gh=FakeGH(), checks=[check], notify=False)
        self.assertEqual(out, ["Something broke. https://example.org"])
        out, _ = watch.run(store=self.store, gh=FakeGH(), checks=[check], notify=False)
        self.assertEqual(out, [])
        status = (Path(os.environ["HERMES_JOBS_DIR"]) / "STATUS.md").read_text()
        self.assertIn("Something broke.", status)
        out, _ = watch.run(store=self.store, gh=FakeGH(), checks=[lambda: []], notify=False)
        self.assertIn("Nothing", (Path(os.environ["HERMES_JOBS_DIR"]) / "STATUS.md").read_text())

    def test_refused_key_pauses_hermes_and_a_good_key_unpauses_it(self):
        from panel.hermes_link import watch
        from panel.register import load_register
        env = self.root / "env"
        env.write_text("OATHBREAKER_API_KEY=abc123\n")
        problems = watch.check_key(str(env), fetch=lambda url, key: 401)
        self.assertEqual(problems[0][0], "key:refused")
        self.assertNotIn("abc123", json.dumps(problems))
        self.assertFalse(next(l for l in load_register() if l["name"] == "hermes")["on"])
        self.assertEqual(watch.check_key(str(env), fetch=lambda url, key: 200), [])
        self.assertTrue(next(l for l in load_register() if l["name"] == "hermes")["on"])

    def test_failing_main_workflow_and_closed_wake_pr_are_reported(self):
        from panel.hermes_link import watch
        gh = FakeGH()
        now = time.time()
        stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - 3600))
        gh.run_list[watch.WATCH_REPOS[0]] = [
            {"name": "Factory", "conclusion": "failure", "created_at": stamp, "html_url": "u1"},
            {"name": "PR tests", "conclusion": "success", "created_at": stamp},
        ]
        gh.pull_state = "closed"
        keys = [k for k, _, _ in watch.check_github(gh, now)]
        self.assertIn("ci:%s:Factory" % watch.WATCH_REPOS[0], keys)
        self.assertIn("wake-pr", keys)
        self.assertEqual(len(keys), 2)

    def test_stalled_job_is_reported(self):
        from panel.hermes_link import watch
        self.job([{"name": "code", "lane": "hermes"}])
        self.store.update("h-test", status="stalled", decision="stalled at step code: no network")
        problems = watch.check_jobs(self.store)
        self.assertIn("no network", problems[0][1])


class UsageTests(Base):
    def test_usage_view_sums_hermes_runs_and_shows_every_meter(self):
        from panel.hermes_link import usage_view
        folder = usage_view.usage_dir()
        (folder / "a.json").write_text(json.dumps({"total_tokens": 1200, "api_calls": 3}))
        (folder / "b.json").write_text(json.dumps({"total_tokens": 800, "api_calls": 1}))
        rows, warnings = usage_view.build(self.store, readings={
            "muse": {"used": 190_000_000, "tokens_today": 5}, "copilot": {"used": "unknown"}})
        text = usage_view.render(rows, warnings)
        self.assertIn("2,000 tokens today", text)
        self.assertIn("ChatGPT and Codex", text)
        self.assertIn("https://chatgpt.com/codex/settings/usage", text)
        self.assertTrue(warnings)


class WorkerSkillTests(Base):
    def test_worker_preloads_the_playbook_when_installed(self):
        from panel.hermes_link import worker
        with patch.dict(os.environ, {"HOME": str(self.root)}):
            self.assertNotIn("-s", worker.hermes_argv("hi"))
            skill = self.root / ".hermes" / "skills" / "micah-autopilot" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("x")
            argv = worker.hermes_argv("hi", "/tmp/u.json")
        self.assertEqual(argv[:3], ["hermes", "-s", "micah-autopilot"])
        self.assertEqual(argv[-2:], ["-z", "hi"])
        self.assertIn("--usage-file", argv)


STUB_HERMES = r'''#!/usr/bin/env bash
# Stand-in for Hermes 0.23.6 as it behaves on Micah's phone: no time-zone data (so --timezone is
# refused), and `plugins enable` fails in the package rebuild (pillow-heif needs libheif).
# Config, cron jobs and shell hooks are kept the way Hermes keeps them.
H="$HOME/.hermes"; CFG="$H/stub-config.json"; mkdir -p "$H"
exec python3 - "$CFG" "$H" "$@" <<'PY'
import json, os, shlex, subprocess, sys
cfg_path, home, args = sys.argv[1], sys.argv[2], sys.argv[3:]
try: cfg = json.load(open(cfg_path))
except Exception: cfg = {}
def save(): json.dump(cfg, open(cfg_path, "w"))
def get(key):
    node = cfg
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node: return None
        node = node[part]
    return node
if args[:2] == ["cron", "create"]:
    rest = args[2:]; sched = rest[0]; name = rest[rest.index("--name") + 1]
    if "--timezone" in rest:
        print("Failed to create job: Unknown timezone 'America/Vancouver'. Use an IANA key from "
              "`zoneinfo.available_timezones()`, e.g. 'Asia/Hong_Kong'."); sys.exit(1)
    p = os.path.join(home, "cron", "jobs.json"); os.makedirs(os.path.dirname(p), exist_ok=True)
    try: data = json.load(open(p))
    except Exception: data = {"jobs": []}
    data["jobs"].append({"name": name, "schedule": sched}); json.dump(data, open(p, "w"))
    print("created " + name); sys.exit(0)
if args[:2] == ["plugins", "enable"]:
    if os.environ.get("STUB_PLUGINS_ENABLE_WORKS"):
        cfg.setdefault("plugins", {}).setdefault("enabled", []).append(args[2]); save(); sys.exit(0)
    print("hermes_cli.plugins_admission.AdmissionRefused: venv: uv sync exited 1")
    print("The headers or library files could not be found for libheif,")
    print("hint: `pillow-heif` (v1.8.1) was included because `hermes-agent` (v0.0.0) depends on `pillow-heif`")
    sys.exit(1)
if args[:2] == ["plugins", "show"]:
    enabled = get("plugins.enabled") or []
    print("micah-guard v1.0"); print("Status: " + ("enabled" if args[2] in enabled else "not enabled")); sys.exit(0)
if args[:2] == ["config", "get"]:
    value = get(args[2])
    if value is None: print("Config key not set: " + args[2]); sys.exit(1)
    print(json.dumps(value)); sys.exit(0)
if args[:2] == ["config", "set"]:
    key, raw = args[2], args[3]
    try: value = json.loads(raw)
    except ValueError: value = raw
    node = cfg; parts = key.split(".")
    for part in parts[:-1]: node = node.setdefault(part, {})
    node[parts[-1]] = value; save(); sys.exit(0)
if args[:2] == ["hooks", "test"]:
    event = args[2]; payload = json.load(open(args[args.index("--payload-file") + 1]))
    try: allowed = json.load(open(os.path.join(home, "shell-hooks-allowlist.json")))["approvals"]
    except Exception: allowed = []
    specs = [s for s in (get("hooks." + event) or [])
             if any(a.get("event") == event and a.get("command") == s["command"] for a in allowed)]
    if not specs: print("No shell hooks configured for event: " + event); sys.exit(0)
    for spec in specs:
        wire = {"hook_event_name": event, "tool_name": payload.get("tool_name"),
                "tool_input": payload.get("args"), "session_id": payload.get("session_id", ""),
                "extra": {k: v for k, v in payload.items() if k not in ("tool_name", "args", "session_id")}}
        run = subprocess.run(shlex.split(os.path.expanduser(spec["command"])), input=json.dumps(wire),
                             capture_output=True, text=True, timeout=30)
        try: parsed = json.loads(run.stdout or "{}")
        except ValueError: parsed = {}
        print("  -> " + spec["command"])
        if parsed: print("      parsed (Hermes wire shape): " + json.dumps(parsed))
        else: print("      parsed: <none>")
    sys.exit(0)
sys.exit(0)
PY
'''
STUB_GH = r'''#!/usr/bin/env bash
case "$*" in
  "auth token") exit 0;;
  "api user") echo '{"login":"someonee12345678-hue"}';;
  *"/pulls/"*) echo '{"state":"open"}';;
  *"actions/runs"*) echo '{"workflow_runs":[]}';;
  *"contents/.wake"*) exit 1;;
  *"/issues"*) echo '[]';;
  *) echo '{}';;
esac
'''


class InstallerTests(unittest.TestCase):
    def test_installer_in_a_fake_termux_is_complete_and_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            bin_dir = Path(tmp) / "bin"
            prefix = Path(tmp) / "usr"
            for d in (home / ".hermes", bin_dir, prefix / "bin"):
                d.mkdir(parents=True)
            (home / ".hermes" / "SOUL.md").write_text("# Who you are\nMicah's brain.\n")
            for name, text in (("hermes", STUB_HERMES), ("gh", STUB_GH),
                               ("termux-notification", "#!/bin/sh\nexit 0\n")):
                path = bin_dir / name
                path.write_text(text)
                path.chmod(path.stat().st_mode | stat.S_IEXEC)
            env = {"HOME": str(home), "PREFIX": str(prefix),
                   "PATH": "%s:%s" % (bin_dir, os.environ["PATH"]), "PYTHONDONTWRITEBYTECODE": "1"}
            script = str(REPO / "phone" / "install_hermes_autopilot.sh")
            first = subprocess.run(["bash", script], env=env, capture_output=True, text=True, timeout=300)
            out = first.stdout
            self.assertIn("Scheduled job micah-watch (every 30m).", out, out + first.stderr)
            self.assertIn("Scheduled job micah-morning (30 7 * * *).", out)
            self.assertIn("GitHub intake ran", out)
            self.assertIn("Usage view ready", out)
            jobs = json.loads((home / ".hermes" / "cron" / "jobs.json").read_text())["jobs"]
            self.assertEqual(sorted(j["name"] for j in jobs),
                             ["micah-intake", "micah-morning", "micah-tidy", "micah-usage", "micah-watch"])
            self.assertTrue((home / ".hermes" / "plugins" / "micah-guard" / "__init__.py").exists())
            self.assertIn("DeepSeek legal guard is on twice over", out)
            self.assertNotIn("FAIL", out)
            cfg = json.loads((home / ".hermes" / "stub-config.json").read_text())
            self.assertEqual(cfg["plugins"]["enabled"], ["micah-guard", "micah-jobs"])
            self.assertEqual(len(cfg["hooks"]["pre_llm_call"]), 1)
            self.assertIn("Working memory:", out)
            soul = (home / ".hermes" / "SOUL.md").read_text()
            self.assertIn("# Autopilot (Micah's playbook)", soul)
            self.assertIn("# Hard rules (Micah's)", soul)
            self.assertTrue((home / ".hermes" / "skills" / "micah-autopilot" / "SKILL.md").exists())
            paused = json.loads((home / ".local/state/opencode-jobs/lane-overrides.json").read_text())["paused"]
            self.assertEqual(sorted(paused), ["codex", "copilot-agent", "folder-agent"])
            self.assertTrue(os.access(prefix / "bin" / "hermes-status", os.X_OK))
            status = subprocess.run([str(prefix / "bin" / "hermes-status")], env=env, capture_output=True,
                                    text=True, timeout=60)
            self.assertEqual(status.returncode, 0, status.stderr)
            self.assertIn("What needs attention", status.stdout)
            second = subprocess.run(["bash", script], env=env, capture_output=True, text=True, timeout=300)
            self.assertIn("Scheduled job micah-watch is already set.", second.stdout)
            self.assertIn("DeepSeek legal guard is on twice over", second.stdout)
            cfg = json.loads((home / ".hermes" / "stub-config.json").read_text())
            self.assertEqual(cfg["plugins"]["enabled"], ["micah-guard", "micah-jobs"])
            self.assertEqual([len(cfg["hooks"][e]) for e in ("pre_llm_call", "pre_tool_call")], [1, 1])
            allow = json.loads((home / ".hermes" / "shell-hooks-allowlist.json").read_text())["approvals"]
            self.assertEqual(len(allow), 2)
            jobs = json.loads((home / ".hermes" / "cron" / "jobs.json").read_text())["jobs"]
            self.assertEqual(len(jobs), 5)
            subprocess.run(["pkill", "-f", "panel.hermes_link.supervisor"], check=False)


class FixLineTests(unittest.TestCase):
    """The one line that reruns only the guard and the scheduled jobs (Micah's 25 Dec run)."""

    def _phone(self, tmp, extra_env=None):
        home = Path(tmp) / "home"
        bin_dir = Path(tmp) / "bin"
        for d in (home / ".hermes" / "scripts", bin_dir):
            d.mkdir(parents=True)
        for s in ("micah-watch.sh", "micah-intake.sh", "micah-usage.sh", "micah-morning.sh", "micah-tidy.sh"):
            path = home / ".hermes" / "scripts" / s
            path.write_text("#!/bin/sh\nexit 0\n")
            path.chmod(0o700)
        for name, text in (("hermes", STUB_HERMES), ("gh", STUB_GH)):
            stub = bin_dir / name
            stub.write_text(text)
            stub.chmod(0o755)
        env = {"HOME": str(home), "PATH": "%s:%s" % (bin_dir, os.environ["PATH"]),
               "HERMES_AUTOPILOT_LINK_DIR": str(REPO), "PYTHONDONTWRITEBYTECODE": "1"}
        env.update(extra_env or {})
        return home, bin_dir, env

    def test_fix_line_turns_the_guard_on_and_adds_the_five_jobs_without_a_timezone(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, _, env = self._phone(tmp)
            run = subprocess.run(["bash", str(REPO / "phone" / "hermes_autopilot_fix.sh")], env=env,
                                 capture_output=True, text=True, timeout=300)
            out = run.stdout
            self.assertIn("ALL FIXED", out, out + run.stderr)
            self.assertIn("DeepSeek legal guard is on twice over", out)
            jobs = json.loads((home / ".hermes" / "cron" / "jobs.json").read_text())["jobs"]
            self.assertEqual(len(jobs), 5)
            log = (home / ".hermes" / "logs" / "autopilot-install.log").read_text()
            self.assertIn("Unknown timezone", log)
            self.assertNotIn("plugins enable", log)  # the package rebuild got Termux killed
            again = subprocess.run(["bash", str(REPO / "phone" / "hermes_autopilot_fix.sh")], env=env,
                                   capture_output=True, text=True, timeout=300)
            self.assertIn("ALL FIXED", again.stdout)
            self.assertEqual(len(json.loads((home / ".hermes" / "cron" / "jobs.json").read_text())["jobs"]), 5)

    def test_fix_line_says_plainly_when_the_guard_is_not_on(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, bin_dir, env = self._phone(tmp)
            # a Hermes whose config refuses writes: neither the plugin nor the hook can be switched on
            broken = bin_dir / "hermes"
            broken.write_text(STUB_HERMES.replace('if args[:2] == ["config", "set"]:',
                                                  'if args[:2] == ["config", "set"]:\n    sys.exit(1)'))
            run = subprocess.run(["bash", str(REPO / "phone" / "hermes_autopilot_fix.sh")], env=env,
                                 capture_output=True, text=True, timeout=300)
            self.assertIn("FAIL DeepSeek legal guard is NOT on", run.stdout, run.stdout + run.stderr)
            self.assertIn("DONE WITH", run.stdout)

    def test_up_line_starts_hermes_and_the_dashboard_again_after_termux_was_killed(self):
        import socket

        def free_port():
            sock = socket.socket(); sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]; sock.close()
            return port
        with tempfile.TemporaryDirectory() as tmp:
            home, _, env = self._phone(tmp)
            dash, app = free_port(), free_port()
            boot = home / ".termux" / "boot"
            boot.mkdir(parents=True)
            marker = "micah-test-%d" % dash
            # stand-ins: the gateway (which also serves the app port) and the dashboard
            (boot / "hermes-brain").write_text(
                "#!/bin/bash\n%s -m http.server %d --bind 127.0.0.1 >/dev/null 2>&1 &\n"
                "exec -a 'hermes gateway run %s' sleep 120\n" % (sys.executable, app, marker))
            (boot / "hermes-dashboard").write_text(
                "#!/bin/bash\nexec %s -m http.server %d --bind 127.0.0.1\n" % (sys.executable, dash))
            env.update(HERMES_DASHBOARD_PORT=str(dash), HERMES_APP_PORT=str(app))
            # what an earlier setup left on: the job loop's boot script, a running job loop, the
            # job tools, the intake script and the autopilot section of SOUL.md
            (boot / "hermes-link").write_text("#!/bin/bash\nexec -a 'python -m panel.hermes_link.supervisor %s' sleep 120\n" % marker)
            loop = subprocess.Popen(["bash", str(boot / "hermes-link")], start_new_session=True)
            (home / ".hermes" / "scripts" / "micah-intake.sh").write_text("#!/bin/sh\necho intake\n")
            subprocess.run(["hermes", "config", "set", "plugins.enabled", '["micah-guard", "micah-jobs"]'],
                           env=env, check=True)
            from panel.hermes_link import rules_sync
            (home / ".hermes" / "SOUL.md").write_text("# Who you are\nMicah's brain.\n\n" + rules_sync.AUTOPILOT_BLOCK)
            try:
                run = subprocess.run(["bash", str(REPO / "phone" / "hermes_up.sh")], env=env,
                                     capture_output=True, text=True, timeout=200)
                out = run.stdout
                self.assertIn("PASS Hermes is running.", out, out + run.stderr)
                self.assertIn("PASS Browser dashboard is up", out)
                self.assertIn("Hermes Mobile's port %d is open" % app, out)
                self.assertIn("DeepSeek legal guard is on twice over", out)
                self.assertIn("PASS Hermes takes no jobs", out)
                self.assertNotIn("Shared job tools are in Hermes", out)
                self.assertIsNotNone(loop.wait(timeout=10))  # the running job loop was stopped
                for name in ("hermes-link", "hermes-autopilot", "hermes-pickup"):
                    self.assertFalse((boot / name).exists(), name)
                self.assertIn("intake is off", (home / ".hermes" / "scripts" / "micah-intake.sh").read_text())
                soul = (home / ".hermes" / "SOUL.md").read_text()
                self.assertIn("# Hermes is Micah's client (no job taking)", soul)
                self.assertNotIn("# Autopilot", soul)
                self.assertIn("Micah's brain.", soul)
                self.assertNotIn("micah-jobs", json.loads((home / ".hermes" / "stub-config.json").read_text())["plugins"]["enabled"])
                self.assertIn("ALL RUNNING.", out)
                cfg = json.loads((home / ".hermes" / "stub-config.json").read_text())
                self.assertEqual(cfg["webapp"], {"enabled": True, "host": "127.0.0.1"})
                again = subprocess.run(["bash", str(REPO / "phone" / "hermes_up.sh")], env=env,
                                       capture_output=True, text=True, timeout=200)
                self.assertNotIn("Started", again.stdout)  # nothing started twice
                self.assertIn("PASS Hermes takes no jobs", again.stdout)
                self.assertIn("ALL RUNNING.", again.stdout)
                self.assertFalse(subprocess.run(["pgrep", "-f", "panel.hermes_link.supervisor %s" % marker]).returncode == 0)
            finally:
                if loop.poll() is None:
                    loop.kill()
                subprocess.run(["pkill", "-f", "panel.hermes_link.supervisor"], check=False)
                subprocess.run(["pkill", "-f", marker], check=False)
                for port in (dash, app):
                    subprocess.run(["pkill", "-f", "http.server %d" % port], check=False)

    def test_daily_times_move_to_the_phone_clock_when_it_is_not_vancouver(self):
        script = (". %s; local_schedule '30 7 * * *'; local_schedule 'every 30m'"
                  % (REPO / "phone" / "hermes_autopilot_parts.sh"))
        env = dict(os.environ, HERMES_HOME="/tmp/x", PY=sys.executable, TZ="UTC")
        van = subprocess.run(["date", "+%z"], env=dict(env, TZ="America/Vancouver"),
                             capture_output=True, text=True).stdout.strip()
        out = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True).stdout.split("\n")
        hours = (7 - int(van[:3])) % 24
        self.assertEqual(out[0], "30 %d * * *" % hours)
        self.assertEqual(out[1], "every 30m")


def run_hook(home, event, wire):
    script = REPO / "panel" / "hermes_link" / "plugin" / "micah_guard_hook.py"
    env = dict(os.environ, HERMES_HOME=str(home))
    out = subprocess.run([sys.executable, str(script), event], input=json.dumps(wire), env=env,
                         capture_output=True, text=True, timeout=30)
    return json.loads(out.stdout)


class GuardHookTests(unittest.TestCase):
    """The backup layer: the same legal checks, run by Hermes as a shell hook."""

    def _home(self, tmp, with_plugin=True):
        home = Path(tmp)
        (home / "agent-hooks").mkdir()
        if with_plugin:
            (home / "plugins" / "micah-guard").mkdir(parents=True)
            shutil.copy(REPO / "panel" / "hermes_link" / "plugin" / "micah_guard" / "__init__.py",
                        home / "plugins" / "micah-guard" / "__init__.py")
        return home

    def test_legal_turn_on_deepseek_is_stopped_and_others_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = self._home(tmp)
            legal = {"hook_event_name": "pre_llm_call", "session_id": "a",
                     "extra": {"model": "oathbreaker-deepseek", "user_message": "summarise the court order"}}
            self.assertEqual(run_hook(home, "pre_llm_call", legal)["action"], "block")
            glm = dict(legal, session_id="b", extra=dict(legal["extra"], model="glm-5.3"))
            self.assertEqual(run_hook(home, "pre_llm_call", glm), {})
            plain = dict(legal, session_id="c", extra={"model": "oathbreaker-deepseek", "user_message": "hi",
                                                       "conversation_history": [{"content": "x" * 900000}]})
            self.assertEqual(run_hook(home, "pre_llm_call", plain), {})  # no budget nudge here

    def test_tool_calls_follow_the_model_of_their_chat(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = self._home(tmp)
            run_hook(home, "pre_llm_call", {"hook_event_name": "pre_llm_call", "session_id": "d",
                                            "extra": {"model": "deepseek-chat", "user_message": "fix the watch"}})
            run_hook(home, "pre_llm_call", {"hook_event_name": "pre_llm_call", "session_id": "g",
                                            "extra": {"model": "glm-5.3", "user_message": "hi"}})
            legal_read = {"hook_event_name": "pre_tool_call", "session_id": "d", "tool_name": "read_file",
                          "tool_input": {"path": "~/hermes-archive/legal/a.md"}}
            self.assertEqual(run_hook(home, "pre_tool_call", legal_read)["action"], "block")
            self.assertEqual(run_hook(home, "pre_tool_call", dict(legal_read, session_id="g")), {})
            search = {"hook_event_name": "pre_tool_call", "session_id": "d", "tool_name": "session_search"}
            self.assertEqual(run_hook(home, "pre_tool_call", search)["action"], "block")

    def test_deepseek_is_stopped_when_the_guard_file_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = self._home(tmp, with_plugin=False)
            wire = {"hook_event_name": "pre_llm_call", "session_id": "e",
                    "extra": {"model": "deepseek-chat", "user_message": "hello"}}
            self.assertEqual(run_hook(home, "pre_llm_call", wire)["action"], "block")
            self.assertEqual(run_hook(home, "pre_llm_call", dict(wire, extra={"model": "glm-5.3"})), {})


def load_guard():
    import importlib.util
    path = REPO / "panel" / "hermes_link" / "plugin" / "micah_guard" / "__init__.py"
    spec = importlib.util.spec_from_file_location("micah_guard_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class GuardPluginTests(unittest.TestCase):
    def test_deepseek_turn_with_legal_text_is_stopped(self):
        g = load_guard()
        out = g.pre_llm_call("s1", "summarise the affidavit", [], "oathbreaker-deepseek-v4")
        self.assertEqual(out["action"], "block")
        self.assertIsNone(g.pre_llm_call("s2", "summarise the affidavit", [], "glm-5.3-flash"))
        hist = [{"role": "tool", "content": "read ~/hermes-archive/legal/x.md"}]
        self.assertEqual(g.pre_llm_call("s3", "go on", hist, "deepseek-chat")["action"], "block")

    def test_deepseek_tools_cannot_open_legal_files_or_search_old_chats(self):
        g = load_guard()
        g.pre_llm_call("s1", "fix the folder watch", [], "oathbreaker-deepseek-v4")
        self.assertEqual(g.pre_tool_call("read_file", {"path": "~/hermes-archive/legal/a.md"}, session_id="s1")["action"], "block")
        self.assertEqual(g.pre_tool_call("session_search", {"query": "x"}, session_id="s1")["action"], "block")
        self.assertIsNone(g.pre_tool_call("read_file", {"path": "~/notes.md"}, session_id="s1"))
        self.assertIn("withheld", g.transform_tool_result("terminal", {}, "the court order says", session_id="s1"))
        self.assertIsNone(g.transform_tool_result("terminal", {}, "ls output", session_id="s1"))
        g.pre_llm_call("s4", "hi", [], "glm-5.3-flash")
        self.assertIsNone(g.pre_tool_call("session_search", {"query": "x"}, session_id="s4"))
        self.assertIsNone(g.transform_tool_result("terminal", {}, "the court order says", session_id="s4"))

    def test_over_budget_chat_is_told_to_save_a_job_card(self):
        g = load_guard()
        big = [{"role": "tool", "content": "x" * 500_000}]
        out = g.pre_llm_call("s5", "next", big, "glm-5.3-flash")
        self.assertIn("job card", out["context"])
        self.assertIsNone(g.pre_llm_call("s6", "next", [{"role": "user", "content": "hi"}], "glm-5.3-flash"))

    def test_register_wires_three_hooks(self):
        g = load_guard()
        names = []
        g.register(type("Ctx", (), {"register_hook": lambda self, n, f: names.append(n)})())
        self.assertEqual(sorted(names), ["pre_llm_call", "pre_tool_call", "transform_tool_result"])


class TidyTests(Base):
    def test_finished_card_is_cut_down_and_moved_and_open_card_stays(self):
        from panel.hermes_link import tidy
        cards = Path(os.environ["HERMES_JOBS_DIR"]) / "cards"
        (cards / "a").mkdir(parents=True)
        (cards / "a" / "1.md").write_text("long output " * 100)
        (cards / "a.md").write_text("# Jobs 1 to 2\nNext: none\nnotes that should go\n- [x] 1 did one\n- [x] 2 did two\n")
        (cards / "b.md").write_text("# Open\n- [x] 1 done\n- [ ] 2 todo\n")
        self.assertEqual(tidy.tidy_cards(), ["a"])
        done = (cards / "done" / "a.md").read_text()
        self.assertNotIn("notes that should go", done)
        self.assertIn("- [x] 2 did two", done)
        self.assertTrue((cards / "done" / "a.tar.gz").exists())
        self.assertTrue((cards / "b.md").exists())

    def test_old_finished_job_folder_is_archived(self):
        from panel.hermes_link import tidy
        job_id = self.job([{"name": "code", "lane": "hermes"}])
        folder = Path(os.environ["HERMES_JOBS_DIR"]) / job_id
        folder.mkdir(parents=True)
        (folder / "00-code-hermes.md").write_text("answer")
        claim = self.store.claim("hermes")
        self.store.result(job_id, claim["lease_token"], {"status": "done", "passed": True})
        with patch.dict(os.environ, {"HOME": str(self.root)}):
            from panel.hermes_link import common
            with patch.object(common, "HOME", self.root):
                self.assertEqual(tidy.tidy_jobs(self.store, now=time.time() + 20 * 86400), [job_id])
                self.assertTrue((self.root / "hermes-archive" / "jobs" / (job_id + ".tar.gz")).exists())
        self.assertFalse(folder.exists())


class BreakerTests(Base):
    def test_three_failures_pause_the_lane_and_work_moves_to_its_backup(self):
        from panel.hermes_link import breaker
        from panel.register import load_register
        self.assertEqual(breaker.record("muse", False, "x"), "counted")
        self.assertEqual(breaker.record("muse", False, "x"), "counted")
        job_id = self.job([{"name": "report", "lane": "muse"}], kind="report")
        self.assertEqual(breaker.record("muse", False, "x"), "paused")
        self.assertFalse(next(l for l in load_register() if l["name"] == "muse")["on"])
        self.assertEqual(breaker.reroute_paused(self.store), ["%s:muse->chatgpt" % job_id])
        self.assertEqual(self.store.get(job_id)["step_lanes"]["0"], "chatgpt")
        # the pause runs out by itself, and a success closes the breaker
        later = time.time() + 3 * 3600
        from panel.register import apply_lane_overrides, lane_overrides_path
        lanes = apply_lane_overrides(load_register(overrides=False), lane_overrides_path(), now=later)
        self.assertTrue(next(l for l in lanes if l["name"] == "muse")["on"])
        breaker.record("muse", True)
        self.assertTrue(next(l for l in load_register() if l["name"] == "muse")["on"])

    def test_breaker_never_lifts_a_pause_micah_asked_for(self):
        from panel.hermes_link import breaker, watch
        watch.set_pause("codex", "Codex is full", source="micah")
        for _ in range(3):
            breaker.record("codex", False)
        breaker.record("codex", True)
        self.assertEqual(watch.load_overrides()["paused"]["codex"]["source"], "micah")

    def test_legal_work_on_a_paused_lane_stays_on_the_phone(self):
        from panel.hermes_link import breaker, watch
        job_id = self.job([{"name": "review", "lane": "hermes"}], text="check the uclrcde quote rule")
        watch.set_pause("hermes", "key refused")
        breaker.reroute_paused(self.store)
        self.assertEqual(self.store.get(job_id)["step_lanes"]["0"], "hermes-backup")


class FakePRGitHub(FakeGH):
    def __init__(self):
        super().__init__()
        self.pulls = {}
        self.checks = {}

    def open_pulls(self, repo=None):
        return self.pulls.get(repo, [])

    def check_runs(self, repo, sha):
        return self.checks.get(sha, [])


def git(*args, cwd=None):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True,
                   env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@e", GIT_COMMITTER_NAME="t",
                            GIT_COMMITTER_EMAIL="t@e"))


class RescueTests(Base):
    def setUp(self):
        super().setUp()
        p = patch.dict(os.environ, {"HERMES_INTAKE_REPOS": "o/Opencode-"})
        p.start()
        self.addCleanup(p.stop)

    def red_pr(self, gh, sha="abc1234def", branch="muse/b21", user=OWNER, minutes_ago=60):
        gh.pulls["o/Opencode-"] = [{"number": 704, "title": "Share answers", "user": {"login": user},
                                    "head": {"ref": branch, "sha": sha}}]
        done = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - minutes_ago * 60))
        gh.checks[sha] = [{"name": "PR tests", "status": "completed", "conclusion": "failure",
                           "completed_at": done, "output": {"title": "2 failed", "summary": "test_x failed"}},
                          {"name": "Factory", "status": "completed", "conclusion": "success", "completed_at": done}]

    def test_red_bot_pr_becomes_a_fix_job_once_per_commit(self):
        from panel.hermes_link import pr_rescue
        gh = FakePRGitHub()
        self.red_pr(gh)
        prepared = []
        events = pr_rescue.run_once(self.store, gh, prepare=lambda r, b, f: prepared.append((r, b)))
        self.assertEqual(events, ["rescue:o/Opencode-#704 as fix-opencode-704-abc1234"])
        record = self.store.get("fix-opencode-704-abc1234")
        self.assertEqual([s["name"] for s in record["steps"]], ["plan", "code", "push-fix", "report"])
        self.assertIn("test_x failed", record["job"]["text"])
        self.assertIn("Never skip, delete or weaken a test", record["job"]["text"])
        self.assertEqual(prepared, [("o/Opencode-", "muse/b21")])
        self.assertEqual(pr_rescue.run_once(self.store, gh, prepare=lambda *a: None), [])

    def test_fresh_red_human_branch_and_third_failure_are_left_alone(self):
        from panel.hermes_link import pr_rescue
        gh = FakePRGitHub()
        self.red_pr(gh, minutes_ago=5)
        self.assertEqual(pr_rescue.run_once(self.store, gh, prepare=lambda *a: None), [])
        self.red_pr(gh, branch="feature/mine")
        self.assertEqual(pr_rescue.run_once(self.store, gh, prepare=lambda *a: None), [])
        for n, sha in enumerate(("s1aaaaaaa", "s2bbbbbbb", "s3ccccccc")):
            self.red_pr(gh, sha=sha)
            events = pr_rescue.run_once(self.store, gh, prepare=lambda *a: None)
        self.assertEqual(events, ["gave-up:o/Opencode-#704"])

    def test_push_fix_pushes_new_commits_and_refuses_control_files(self):
        from panel.hermes_link import pr_rescue
        bare = self.root / "remote.git"
        git("init", "-q", "--bare", str(bare))
        seed = self.root / "seed"
        git("clone", "-q", str(bare), str(seed))
        (seed / "a.py").write_text("x = 1\n")
        git("add", "a.py", cwd=seed); git("commit", "-q", "-m", "a", cwd=seed)
        git("push", "-q", "origin", "HEAD:refs/heads/muse/b21", cwd=seed)
        work = self.root / "work"
        git("clone", "-q", "-b", "muse/b21", str(bare), str(work))
        job = {"rescue": {"dir": str(work), "branch": "muse/b21"}}
        self.assertIn("made no commit", pr_rescue.push_fix(job)[1])
        (work / "a.py").write_text("x = 2\n")
        git("commit", "-qam", "fix", cwd=work)
        code, text = pr_rescue.push_fix(job)
        self.assertEqual(code, 0, text)
        self.assertIn("RESULT: PASS", text)
        (work / "AGENTS.md").write_text("changed")
        git("add", "AGENTS.md", cwd=work); git("commit", "-qm", "rules", cwd=work)
        self.assertIn("only Micah may change", pr_rescue.push_fix(job)[1])
        self.assertIn("not a bot branch", pr_rescue.push_fix({"rescue": {"dir": str(work), "branch": "main"}})[1])


if __name__ == "__main__":
    unittest.main()


class SupervisorTests(Base):
    def test_one_pass_runs_the_worker_and_spaces_out_the_relay_and_backup(self):
        from panel.hermes_link import supervisor
        calls = []
        with patch("panel.hermes_link.worker.run_once", lambda store: calls.append("worker") or []), \
             patch("panel.hermes_link.github_relay.run_once", lambda store, gh: calls.append("relay") or []), \
             patch("panel.hermes_link.watch.main", lambda argv: calls.append(("watch", argv))), \
             patch("panel.hermes_link.intake.main", lambda argv: calls.append(("intake", argv))):
            state, log, t = {}, io.StringIO(), 1_000_000_000
            supervisor.tick(state, None, None, log, now=t)
            supervisor.tick(state, None, None, log, now=t + 30)
            self.assertEqual(calls, ["worker", "relay", "worker"])
            supervisor.tick(state, None, None, log, now=t + supervisor.BACKUP_EVERY)
            self.assertIn(("watch", ["--scheduler-down"]), calls, log.getvalue())  # no recent watch
            self.assertIn(("intake", ["--quiet"]), calls)
            later = t + 2 * supervisor.BACKUP_EVERY
            (Path(os.environ["HERMES_JOBS_DIR"]) / ".watch-last").write_text(str(later - 60))
            calls.clear()
            supervisor.tick(state, None, None, log, now=later)
            self.assertNotIn(("watch", ["--scheduler-down"]), calls)


class JobToolsPluginTests(Base):
    def test_plugin_registers_the_eight_tools_and_a_call_reaches_the_job_record(self):
        import importlib.util
        from panel.hermes_link import mcp_server
        with tempfile.TemporaryDirectory() as tmp:
            plug = Path(tmp)
            src = REPO / "panel" / "hermes_link" / "plugin" / "micah_jobs"
            shutil.copy(src / "__init__.py", plug / "__init__.py")
            (plug / "tools.json").write_text(json.dumps(mcp_server.hermes_schemas()))
            (plug / "link.json").write_text(json.dumps({"python": sys.executable, "link_dir": str(REPO),
                                                        "db": os.environ["OPENCODE_JOBS_DB"]}))
            spec = importlib.util.spec_from_file_location("micah_jobs_test", plug / "__init__.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            got = {}
            mod.register(type("Ctx", (), {"register_tool": lambda self, name, toolset, schema, handler: got.__setitem__(name, handler)})())
            self.assertEqual(len(got), 8)
            lanes = json.loads(got["lanes_list"]({}))
            self.assertTrue(any(l["name"] == "hermes" for l in lanes))
            self.assertTrue(got["jobs_get"]({"job_id": "nope"}).startswith("Error:"))


FAKE_LLAMA = r'''#!/usr/bin/env python3
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
port = int(sys.argv[sys.argv.index("--port") + 1])
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _out(self, body):
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self): self._out(b'{"status":"ok"}')
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        self._out(json.dumps({"echo": json.loads(self.rfile.read(n)), "port": port}).encode())
HTTPServer(("127.0.0.1", port), H).serve_forever()
'''


class LocalModelOnDemandTests(unittest.TestCase):
    def test_model_starts_on_the_first_request_and_stops_when_idle(self):
        import socket
        import urllib.request
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "llama-server"
            fake.write_text(FAKE_LLAMA.replace("#!/usr/bin/env python3", "#!" + sys.executable))
            fake.chmod(0o755)
            sock = socket.socket(); sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]; sock.close()
            env = dict(os.environ, LOCAL_BRAIN_SERVER=str(fake), LOCAL_BRAIN_IDLE_SECONDS="1")
            proxy = subprocess.Popen([sys.executable, str(REPO / "phone" / "llama_on_demand.py"), "-m", "x.gguf",
                                      "--host", "127.0.0.1", "--port", str(port), "--alias", "local"],
                                     env=env, stderr=subprocess.PIPE, text=True)
            try:
                base = "http://127.0.0.1:%d" % port
                for _ in range(50):
                    try:
                        health = urllib.request.urlopen(base + "/health", timeout=2).read()
                        break
                    except OSError:
                        time.sleep(0.1)
                self.assertIn(b"sleeping", health)
                self.assertEqual(subprocess.run(["pgrep", "-f", str(fake)], capture_output=True).returncode, 1)
                req = urllib.request.Request(base + "/v1/chat/completions", data=b'{"q": 1}',
                                             headers={"Content-Type": "application/json"})
                answer = json.loads(urllib.request.urlopen(req, timeout=30).read())
                self.assertEqual(answer, {"echo": {"q": 1}, "port": port + 1})
                self.assertEqual(subprocess.run(["pgrep", "-f", str(fake)], capture_output=True).returncode, 0)
                for _ in range(40):  # idle loop checks every 15 s
                    if subprocess.run(["pgrep", "-f", str(fake)], capture_output=True).returncode == 1:
                        break
                    time.sleep(1)
                self.assertEqual(subprocess.run(["pgrep", "-f", str(fake)], capture_output=True).returncode, 1)
            finally:
                proxy.terminate()
                proxy.wait(timeout=10)
                subprocess.run(["pkill", "-f", str(fake)], check=False)

    def test_brain_start_up_script_starts_the_on_demand_model_next_boot(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".termux" / "boot").mkdir(parents=True)
            (home / "bin").mkdir()
            boot = home / ".termux" / "boot" / "hermes-brain"
            original = ("if [ -n \"$GGUF\" ] && ! pgrep -f \"llama-server.*--port 8080\" >/dev/null 2>&1; then\n"
                        "    nohup llama-server -m \"$GGUF\" --host 127.0.0.1 --port 8080 --alias local \\\n")
            boot.write_text(original)
            (home / "bin" / "llama-server").write_text("#!/bin/sh\nexit 0\n")
            (home / "bin" / "llama-server").chmod(0o755)
            script = (". %s; pass() { :; }; fail() { :; }; local_model_on_demand"
                      % (REPO / "phone" / "hermes_autopilot_parts.sh"))
            env = dict(os.environ, HOME=str(home), PREFIX=str(home), HERMES_HOME=str(home / ".hermes"),
                       PY=sys.executable, LINK_DIR=str(REPO), PATH="%s:%s" % (home / "bin", os.environ["PATH"]))
            (home / ".hermes" / "logs").mkdir(parents=True)
            subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=60)
            text = boot.read_text()
            self.assertIn("nohup llama-on-demand -m", text)
            self.assertIn('pgrep -f "llama.(server|on.demand).*--port 8080"', text)
            self.assertEqual((home / ".termux" / "boot" / "hermes-brain.bak-local-model").read_text(), original)
            self.assertTrue(os.access(home / "bin" / "llama-on-demand", os.X_OK))

    def test_qwen4_line_wires_the_model_on_the_phone_without_downloading(self):
        import socket
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            pkg = home / "llm-qwen4" / "phone-llm-b13016"
            (pkg / "bin").mkdir(parents=True)
            (pkg / "lib").mkdir()
            server = pkg / "bin" / "llama-server"
            server.write_text(FAKE_LLAMA.replace("#!/usr/bin/env python3", "#!" + sys.executable).replace(
                'json.dumps({"echo"', 'json.dumps({"timings": {"predicted_per_second": 7.5}, "echo"')
                .replace('port = int(sys.argv[sys.argv.index("--port") + 1])',
                         'port = int(sys.argv[sys.argv.index("--port") + 1])\nassert "--lazy-mode" in sys.argv'))
            server.chmod(0o755)
            model = home / "llm-models" / "Qwen4-35B-A3B-8GB-EN-Only-Q2.gguf"
            model.parent.mkdir()
            with open(model, "wb") as handle:
                handle.truncate(2 * 1024 ** 3)  # sparse 2 GB stand-in
            (home / ".hermes" / "logs").mkdir(parents=True)
            sock = socket.socket()
            try:
                sock.bind(("127.0.0.1", 8080))
            except OSError:
                self.skipTest("port 8080 is busy here")
            finally:
                sock.close()
            env = dict(os.environ, HOME=str(home), PREFIX=str(home), HERMES_AUTOPILOT_LINK_DIR=str(REPO),
                       PATH="%s:%s" % (home / "bin", os.environ["PATH"]))
            try:
                run = subprocess.run(["bash", str(REPO / "phone" / "qwen4_backup_brain.sh")], env=env,
                                     capture_output=True, text=True, timeout=200)
                out = run.stdout
                self.assertIn("Found Qwen4 on the phone: Qwen4-35B-A3B-8GB-EN-Only-Q2.gguf", out, out + run.stderr)
                self.assertNotIn("Downloading", out)
                self.assertIn("Qwen4 answered at 7.5 tokens a second", out)
                self.assertIn("ALL SET.", out)
                cfg = json.loads((home / ".hermes" / "local-model.json").read_text())
                self.assertEqual(cfg["model"], str(model))
                self.assertIn("8192", cfg["args"])
            finally:
                subprocess.run(["pkill", "-f", "llama_on_demand.py"], check=False)
                subprocess.run(["pkill", "-f", str(server)], check=False)
