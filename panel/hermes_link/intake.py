"""GitHub intake: an issue Micah labels `hermes-job` becomes a shared job, routed by itself.

Runs every 10 minutes from Hermes's scheduler (and from the boot backup loop if the
scheduler stops). For each open issue labelled hermes-job in Micah's repositories,
written by Micah's own account, it:

1. lays out the steps with autoroute.plan (who does what, by capability and lane health),
2. holds jobs labelled `night` until the phone is charging, on Wi-Fi and it is night,
3. adds the job to the shared job record, where the worker and relay take the steps,
4. when the job finishes or stalls, posts one short comment on the issue. Legal jobs only
   say that the answer is on the phone, so no legal text is posted.

Issues opened by anyone else are ignored, so nobody can hand work to the phone.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time

from panel.hermes_link import autoroute, common
from panel.hermes_link.github_relay import GitHub

LABEL = "hermes-job"
TITLE_PREFIX = re.compile(r"^\s*hermes\s*:", re.I)  # or a title that starts "Hermes:"
DEFAULT_REPOS = ("someonee12345678-hue/Opencode-", "someonee12345678-hue/uclrcde",
                 "someonee12345678-hue/apccs")
NIGHT_START, NIGHT_END = 22, 7


def repos():
    value = os.environ.get("HERMES_INTAKE_REPOS")
    return tuple(r.strip() for r in value.split(",") if r.strip()) if value else DEFAULT_REPOS


def state_path():
    return common.db_path().with_name("intake.json")


def load_state():
    try:
        return json.loads(state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state):
    common.write_private(state_path(), json.dumps(state, indent=1, sort_keys=True))


def _termux_json(cmd):
    try:
        out = subprocess.run([cmd], capture_output=True, text=True, timeout=20,
                             stdin=subprocess.DEVNULL).stdout
        return json.loads(out or "{}")
    except Exception:
        return {}


def night_ready(now=None, battery=None, wifi=None):
    """Heavy jobs run overnight while charging on Wi-Fi (Micah's rule)."""
    hour = time.localtime(now or time.time()).tm_hour
    if not (hour >= NIGHT_START or hour < NIGHT_END):
        return False
    battery = battery if battery is not None else _termux_json("termux-battery-status")
    wifi = wifi if wifi is not None else _termux_json("termux-wifi-connectioninfo")
    plugged = str(battery.get("plugged", "")).upper() not in ("", "UNPLUGGED")
    on_wifi = str(wifi.get("supplicant_state", "")).upper() == "COMPLETED"
    return plugged and on_wifi


def job_id_for(repo, number):
    return "gh-%s-%d" % (re.sub(r"[^A-Za-z0-9]", "", repo.split("/")[-1]).lower()[:20], number)


def make_job(repo, issue, route):
    body = issue.get("body") or ""
    text = "%s\n\n%s\n\n(From GitHub issue %s#%d: %s)" % (
        issue.get("title", ""), body[:18000], repo, issue["number"], issue.get("html_url", ""))
    job = {"id": job_id_for(repo, issue["number"]), "title": issue.get("title", "")[:200],
           "text": text, "kind": route["kind"], "privacy": "public", "steps": route["steps"],
           "source": {"repo": repo, "issue": issue["number"]}}
    if route["checks"]:
        job["checks"] = route["checks"]
    return job


def result_comment(record, legal):
    last = record["results"][-1] if record["results"] else None
    reason = ((last or {}).get("result") or {}).get("reason", "")
    lanes = " → ".join("%s (%s)" % (s["name"], record["step_lanes"].get(str(i), "?"))
                       for i, s in enumerate(record["steps"]))
    folder = "~/hermes-jobs/%s/" % record["job"]["id"]
    if record["status"] == "done":
        head = "Hermes finished this job."
    else:
        head = "Hermes stopped on this job: %s" % (common.last_decision(record) or "a step failed")[:300]
    if legal:
        detail = "This is legal work, so the answer stays on the phone in %s." % folder
    else:
        detail = "Last step: %s\nFull answers are on the phone in %s." % (reason[:400] or "done", folder)
    return "%s\n\nSteps: %s\n%s" % (head, lanes, detail)


def run_once(store, gh, now=None, ready=None):
    state = load_state()
    events = []
    owner = state.get("_owner") or gh.owner()
    state["_owner"] = owner
    ready_now = None
    for repo in repos():
        try:
            issues = {i["number"]: i for i in gh.labelled_issues(LABEL, repo=repo)}
            since = state.setdefault("_since", {}).setdefault(repo, time.strftime(
                "%Y-%m-%dT%H:%M:%SZ", time.gmtime(now or time.time())))
            for issue in gh.owner_issues(owner, repo=repo):
                if TITLE_PREFIX.match(issue.get("title") or "") and (issue.get("created_at") or "") >= since:
                    issues.setdefault(issue["number"], issue)
            issues = [issues[n] for n in sorted(issues)]
        except Exception as exc:
            events.append("cannot-read:%s:%s" % (repo, str(exc)[:60]))
            continue
        for issue in issues:
            key = "%s#%d" % (repo, issue["number"])
            entry = state.get(key) or {}
            if entry.get("job"):
                continue
            if (issue.get("user") or {}).get("login", "").lower() != owner.lower():
                if not entry.get("ignored"):
                    state[key] = {"ignored": "not opened by Micah's account"}
                    events.append("ignored:" + key)
                continue
            route = autoroute.plan(issue.get("title", ""), issue.get("body") or "",
                                   issue.get("labels", []), repo)
            if route["when"] == "night":
                if ready_now is None:
                    ready_now = ready() if ready else night_ready(now)
                if not ready_now:
                    if not entry.get("held"):
                        state[key] = {"held": "waiting for night, charging and Wi-Fi"}
                        events.append("held-for-night:" + key)
                    continue
            job = make_job(repo, issue, route)
            try:
                store.create(job, legal=True)
            except (ValueError, PermissionError) as exc:
                state[key] = {"error": str(exc)[:200]}
                common.notify("Hermes couldn't take a job", "%s: %s" % (key, str(exc)[:120]))
                events.append("refused:" + key)
                continue
            state[key] = {"job": job["id"], "legal": route["legal"], "at": time.time(),
                          "steps": ["%s:%s" % (s["name"], s["lane"]) for s in route["steps"]]}
            events.append("taken:%s as %s" % (key, job["id"]))
    for key, entry in list(state.items()):
        if key.startswith("_") or not entry.get("job") or entry.get("reported"):
            continue
        record = store.get(entry["job"])
        if record is None or record["status"] not in ("done", "stalled", "failed"):
            continue
        repo, number = key.rsplit("#", 1)
        try:
            gh.comment(int(number), result_comment(record, entry.get("legal", True)), repo=repo)
            entry["reported"] = time.time()
            events.append("reported:" + key)
        except Exception as exc:
            events.append("report-failed:%s:%s" % (key, str(exc)[:60]))
    save_state(state)
    return events


def main(argv=None):
    ap = argparse.ArgumentParser(description="Take hermes-job issues from GitHub")
    ap.add_argument("--quiet", action="store_true", help="print only problems (for the scheduler)")
    a = ap.parse_args(argv)
    store, gh = common.open_store(), GitHub()
    try:
        events = run_once(store, gh)
    except Exception as exc:
        print("Hermes intake error: %s" % str(exc)[:200])
        return 1
    try:
        from panel.hermes_link import pr_rescue
        events += pr_rescue.run_once(store, gh)
    except Exception as exc:
        events.append("cannot-read:pr-rescue:%s" % str(exc)[:120])
    for what in events:
        if not a.quiet or what.startswith(("cannot-read", "refused", "report-failed", "checkout-failed")):
            print(time.strftime("%H:%M:%S"), what)
    return 0


if __name__ == "__main__":
    sys.exit(main())
