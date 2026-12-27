"""Lane watch: Hermes's every-30-minutes health check. It reports only problems.

Each check either passes quietly or returns a problem: a short line for Micah and, where
he has to do something, the exact page to open. Before reporting, it fixes what it can
by itself (restarts a stopped worker, relay or Hermes gateway; pauses a lane whose key
stops working, and un-pauses it when the key works again).

Output: nothing when all is well. Otherwise one line per NEW problem (a problem is told
again after 12 hours if it is still there), plus a phone notification. The full current
list is always in ~/hermes-jobs/STATUS.md, which `hermes-status` prints.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone

from panel.hermes_link import common

RETELL_SECONDS = 12 * 3600
OWNER = "someonee12345678-hue"
WATCH_REPOS = ("%s/Opencode-" % OWNER, "%s/uclrcde" % OWNER, "%s/apccs" % OWNER)
WAKE_PR = 701
HOME = os.path.expanduser("~")


def _run(argv, timeout=30):
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                              stdin=subprocess.DEVNULL)
        return proc.returncode, proc.stdout
    except Exception as exc:
        return 1, str(exc)


def running(pattern):
    return _run(["pgrep", "-f", pattern])[0] == 0


def start_boot(name):
    path = os.path.join(HOME, ".termux", "boot", name)
    if os.access(path, os.X_OK):
        subprocess.Popen(["nohup", "bash", path], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                         start_new_session=True)
        return True
    return False


# ---------- lane-health file (pauses only; see panel/register.py) ----------

def overrides_path():
    from panel.register import lane_overrides_path
    return lane_overrides_path()


def load_overrides():
    try:
        return json.loads(overrides_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"paused": {}}


def _write_overrides(data):
    """Write the pauses file and its last-good backup together (see panel/register.py)."""
    text = json.dumps(data, indent=1, sort_keys=True)
    path = overrides_path()
    common.write_private(path, text)
    try:
        path.with_name(path.name + ".bak").write_text(text, encoding="utf-8")
    except OSError:
        pass


def set_pause(name, why, *, source="watch", until=None, until_ts=None):
    data = load_overrides()
    paused = data.setdefault("paused", {})
    entry = {"why": why, "source": source, "since": time.strftime("%Y-%m-%d")}
    if until:
        entry["until"] = until
    if until_ts:
        entry["until_ts"] = int(until_ts)
        paused[name] = entry  # a breaker pause always takes its new end time
        _write_overrides(data)
        return
    if paused.get(name, {}).get("why") != why:
        paused[name] = entry
        _write_overrides(data)


def clear_pause(name, source="watch"):
    data = load_overrides()
    if data.get("paused", {}).get(name, {}).get("source") == source:
        del data["paused"][name]
        _write_overrides(data)
        return True
    return False


# ---------- checks ----------

def check_loops(heal=True):
    """Hermes itself must run. The job loops are checked only where they are meant to run: since
    27 Dec 2026 Hermes takes no jobs, so the start-up line removes their boot script."""
    problems = []
    loops = [("gateway run", "hermes-brain", "Hermes gateway (runs the scheduler)")]
    if os.path.exists(os.path.join(HOME, ".termux", "boot", "hermes-link")):
        loops.append(("panel.hermes_link.supervisor", "hermes-link", "job worker and GitHub relay"))
    for pattern, boot, what in loops:
        if running(pattern):
            continue
        if heal and start_boot(boot):
            time.sleep(5)
            if running(pattern):
                continue
        problems.append(("loop:" + what, "The %s stopped and didn't restart by itself. Paste the Hermes setup line in Termux again." % what, None))
    return problems


def check_jobs(store):
    problems = []
    for record in store.list():
        if record.get("status") == "stalled":
            job = record["job"]
            problems.append(("stalled:" + job["id"], "Job stalled: %s. %s" % (
                common.job_title(job), common.last_decision(record)[:200]), None))
    return problems


def check_key(env_path=None, fetch=None):
    """Oathbreaker key still works? (the models list is free). Pauses hermes if not."""
    env_path = env_path or os.path.join(HOME, ".hermes", ".env")
    key = None
    try:
        for line in open(env_path, encoding="utf-8"):
            if line.startswith("OATHBREAKER_API_KEY="):
                key = line.split("=", 1)[1].strip()
    except OSError:
        pass
    if not key:
        return [("key:missing", "Hermes has no Oathbreaker key saved.", "https://oathbreaker.ai")]
    base = os.environ.get("OATHBREAKER_BASE_URL", "https://oathbreaker.ai/v1").rstrip("/")
    try:
        if fetch:
            status = fetch(base + "/models", key)
        else:
            req = urllib.request.Request(base + "/models", headers={"Authorization": "Bearer " + key})
            with urllib.request.urlopen(req, timeout=20) as resp:
                status = resp.status
    except urllib.error.HTTPError as exc:
        status = exc.code
    except Exception:
        return []  # no internet is not a key problem; the lanes' own fallbacks cover it
    if status in (401, 403):
        set_pause("hermes", "Oathbreaker key refused (HTTP %d)" % status)
        return [("key:refused", "Oathbreaker refused Hermes's key, so the backup brain is doing Hermes's steps. "
                 "Make a new key and run the key fix line again.", "https://oathbreaker.ai")]
    if status == 402:
        set_pause("hermes", "Oathbreaker credit ran out")
        return [("key:credit", "Oathbreaker says the account is out of credit; the backup brain is covering.",
                 "https://oathbreaker.ai")]
    clear_pause("hermes")
    return []


def check_disk(min_free=1_000_000_000):
    free = shutil.disk_usage(HOME).free
    if free < min_free:
        return [("disk", "The phone has only %.1f GB free for Termux; jobs may start failing." % (free / 1e9), None)]
    return []


def check_github(gh, now=None, owner=OWNER):
    """Failed workflow runs on main, and the ChatGPT wake's standing pull request."""
    problems = []
    now = now or time.time()
    for repo in WATCH_REPOS:
        try:
            runs = gh.runs(repo=repo)
        except Exception:
            continue
        latest = {}
        for run in runs:
            name = run.get("name") or "workflow"
            if name not in latest:
                latest[name] = run
        for name, run in latest.items():
            if run.get("conclusion") not in ("failure", "timed_out", "startup_failure"):
                continue
            stamp = datetime.fromisoformat(run["created_at"].replace("Z", "+00:00")).timestamp()
            if now - stamp < 2 * 86400:
                problems.append(("ci:%s:%s" % (repo, name), "%s: \"%s\" is failing on main." % (
                    repo.split("/")[-1], name), run.get("html_url")))
    try:
        pull = gh.pull(WAKE_PR, repo="%s/Opencode-" % owner)
        if pull.get("state") != "open":
            problems.append(("wake-pr", "The standing \"ChatGPT wake: do not merge\" pull request is closed, "
                             "so ChatGPT can't be woken.", pull.get("html_url")))
    except Exception:
        pass
    return problems


def check_pause_lapse():
    """Tell Micah once when a dated pause (like Copilot until January) runs out."""
    problems = []
    today = time.strftime("%Y-%m-%d")
    for name, entry in load_overrides().get("paused", {}).items():
        until = entry.get("until")
        if until and today >= until:
            problems.append(("lapsed:%s:%s" % (name, until), "%s is back on the lane list from %s (%s was the reason)."
                             % (name, until, entry.get("why", "paused")), None))
    return problems


def heal_routing(store, now=None):
    """Drop breaker pauses that ran out, then move waiting steps off paused lanes. Silent."""
    from panel.hermes_link import breaker
    now = now or time.time()
    data = load_overrides()
    stale = [n for n, e in data.get("paused", {}).items()
             if e.get("source") == "breaker" and isinstance(e.get("until_ts"), (int, float))
             and now >= e["until_ts"]]
    for name in stale:
        clear_pause(name, source="breaker")
        breaker.arm_probe(name)  # half-open: exactly one job probes the lane before it is fully back
    breaker.reroute_paused(store)
    return []


def check_relay_state():
    problems = []
    try:
        state = json.loads(common.db_path().with_name("github-relay.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return problems
    for key, entry in state.items():
        if not key.startswith("_") and isinstance(entry, dict) and entry.get("told"):
            problems.append(("relay:" + key, "%s hasn't answered issue #%s and has no open backup." % (
                entry.get("lane"), entry.get("issue")),
                "https://github.com/%s/Opencode-/issues/%s" % (OWNER, entry.get("issue"))))
    return problems


# ---------- report ----------

def state_file():
    return common.jobs_dir() / ".watch-state.json"


def run(store=None, gh=None, checks=None, now=None, notify=True, extra=()):
    now = now or time.time()
    store = store or common.open_store()
    if gh is None:
        from panel.hermes_link.github_relay import GitHub
        gh = GitHub()
    checks = checks or [check_loops, lambda: heal_routing(store), lambda: check_jobs(store), check_key, check_disk,
                        lambda: check_github(gh, now), check_pause_lapse, check_relay_state]
    problems = list(extra)
    for check in checks:
        try:
            problems += check()
        except Exception as exc:
            problems.append(("check-error:%s" % getattr(check, "__name__", "check"),
                             "A health check crashed: %s" % str(exc)[:120], None))
    try:
        seen = json.loads(state_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        seen = {}
    fresh = []
    for key, text, link in problems:
        if now - seen.get(key, 0) >= RETELL_SECONDS:
            fresh.append((key, text, link))
            seen[key] = now
    current = {k for k, _, _ in problems}
    seen = {k: v for k, v in seen.items() if k in current}
    common.write_private(state_file(), json.dumps(seen, indent=1, sort_keys=True))
    lines = ["# What needs attention (%s)" % time.strftime("%Y-%m-%d %H:%M"), ""]
    lines += ["- %s%s" % (t, (" Open: " + l) if l else "") for _, t, l in problems] or ["- Nothing. All lanes are working."]
    common.write_private(common.jobs_dir() / "STATUS.md", "\n".join(lines) + "\n")
    (common.jobs_dir() / ".watch-last").write_text(str(int(now)))
    out = ["%s%s" % (t, (" " + l) if l else "") for _, t, l in fresh]
    if out and notify:
        common.notify("Hermes: %d problem%s" % (len(out), "" if len(out) == 1 else "s"), " | ".join(out))
    return out, problems


def main(argv=None):
    ap = argparse.ArgumentParser(description="Hermes lane watch (reports only problems)")
    ap.add_argument("--digest", action="store_true", help="morning digest: all open problems, if any")
    ap.add_argument("--scheduler-down", action="store_true",
                    help="run by the boot backup when Hermes's own scheduler stopped")
    a = ap.parse_args(argv)
    extra = [("scheduler", "Hermes's own scheduler stopped, so the backup loop is running the checks and "
              "GitHub intake until it's back.", None)] if a.scheduler_down else ()
    fresh, problems = run(extra=extra)
    if a.digest:
        if problems:
            text = "Still open this morning: " + " | ".join(t for _, t, _ in problems)
            print(text)
            common.notify("Hermes morning check", text[:400])
        return 0
    for line in fresh:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
