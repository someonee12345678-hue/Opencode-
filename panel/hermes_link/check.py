"""Prove the two-way link on Micah's phone. Prints PASS, WARN or FAIL lines.

1. The job tools answer over MCP (what Hermes, Cline or OpenHands use).
2. One test job goes Hermes -> backup brain -> factory checks -> back to Hermes,
   with every handoff written to the shared job record.
3. Hermes's A2A door answers on this phone (other agents can send it work).
4. The GitHub route for ChatGPT and Muse is ready (nothing is posted).
"""

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

from panel.hermes_link import common, worker

HELLO = "~/hermes-jobs/interop/hello.py"


def check_mcp():
    proc = subprocess.Popen([sys.executable, "-m", "panel.hermes_link.mcp_server"],
                            cwd=str(common.REPO), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True)
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "lanes_list", "arguments": {}}}]
    out, _ = proc.communicate("".join(json.dumps(m) + "\n" for m in msgs), timeout=60)
    replies = [json.loads(line) for line in out.splitlines() if line.strip()]
    tools = next((r["result"]["tools"] for r in replies if r.get("id") == 2), [])
    lanes = json.loads(next(r for r in replies if r.get("id") == 3)["result"]["content"][0]["text"])
    names = {l["name"] for l in lanes if l["on"]}
    ok = len(tools) >= 8 and {"hermes", "hermes-backup"} <= names
    return ok, "%d job tools; lanes on include hermes and hermes-backup" % len(tools) if ok else \
        "job tools or the hermes lanes are missing (is the repo on the hermes-link branch?)"


def check_hermes_has_tools():
    try:
        out = subprocess.run(["hermes", "mcp", "list"], capture_output=True, text=True, timeout=60,
                             stdin=subprocess.DEVNULL)
    except Exception as exc:
        return False, "couldn't ask Hermes for its tool list (%s)" % str(exc)[:80]
    if "panel_jobs" in (out.stdout + out.stderr):
        return True, "Hermes has the shared job tools"
    return False, "Hermes's settings don't list the shared job tools yet"


def make_job(store):
    job = {
        "id": "h-check-%d" % int(time.time()),
        "title": "Two-way link check",
        "text": ("Two-way link check, made by the hermes_link check. Steps:\n"
                 "plan: write the file %s with exactly one line: print('two-way ok')\n"
                 "review: run python %s and confirm it prints two-way ok\n"
                 "phone-checks: the factory runs the file and scans for keys\n"
                 "finish: read the earlier results and say in one line that the job went both ways"
                 % (HELLO, HELLO)),
        "kind": "code", "privacy": "public",
        "steps": [{"name": "plan", "lane": "hermes"}, {"name": "review", "lane": "hermes-backup"},
                  {"name": worker.CHECK_STEP, "lane": "factory"}, {"name": "finish", "lane": "hermes"}],
        "checks": [{"argv": ["python", HELLO], "expect": "two-way ok"}],
    }
    store.create(job, legal=True)
    return job["id"]


def run_job(store, job_id, deadline_s=1800):
    end = time.time() + deadline_s
    seen = 0
    names = {"hermes": "Hermes", "hermes-backup": "Backup brain", "factory": "Factory checks"}
    while time.time() < end:
        worker.run_once(store)
        record = store.get(job_id)
        for item in record["results"][seen:]:
            res = item.get("result") or {}
            mark = "PASS" if res.get("passed") else "FAIL"
            print("%s %s did step %d from the shared record: %s" % (
                mark, names.get(item.get("lane"), item.get("lane")), item["step"] + 1,
                res.get("reason", "")[:120]), flush=True)
            seen += 1
        if record["status"] in ("done", "stalled", "failed"):
            return record
        time.sleep(5)
    return store.get(job_id)


def check_a2a():
    try:
        with urllib.request.urlopen("http://127.0.0.1:9900/.well-known/agent-card.json", timeout=10) as r:
            card = json.loads(r.read())
        return True, "A2A door is open on this phone as %s" % card.get("name", "Hermes")
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return True, "A2A door is open on this phone and asks for its password"
        return False, "A2A door answered with an error (%d)" % exc.code
    except Exception as exc:
        return False, "A2A door isn't answering yet (%s). The gateway may still be starting." % str(exc)[:80]


def check_github():
    try:
        labels = subprocess.run(["gh", "api", "repos/someonee12345678-hue/Opencode-/labels?per_page=100",
                                 "--jq", ".[].name"], capture_output=True, text=True, timeout=60)
        have = set(labels.stdout.split())
        need = set(common.GITHUB_LANES.values())
        if labels.returncode == 0 and need <= have:
            return True, "ChatGPT and Muse steps can go out through GitHub issues"
        return False, "GitHub isn't reachable from Termux, or a label is missing"
    except Exception as exc:
        return False, "GitHub check failed: %s" % str(exc)[:80]


def main():
    fail = 0
    ok, why = check_mcp()
    print(("PASS " if ok else "FAIL ") + "Job tools over MCP: " + why, flush=True)
    fail |= not ok
    ok, why = check_hermes_has_tools()
    print(("PASS " if ok else "FAIL ") + why, flush=True)
    fail |= not ok
    store = common.open_store()
    job_id = make_job(store)
    print("Started test job %s (Hermes, then the backup brain, then factory checks, then Hermes)." % job_id,
          flush=True)
    record = run_job(store, job_id)
    lanes = [r["lane"] for r in record["results"]]
    both_ways = record["status"] == "done" and lanes[:1] == ["hermes"] and lanes[-1:] == ["hermes"] \
        and "hermes-backup" in lanes and all((r["result"] or {}).get("passed") for r in record["results"])
    if both_ways:
        print("PASS One job went Hermes -> backup brain -> factory checks -> Hermes through the shared record.")
    else:
        print("FAIL The test job stopped at step %d (%s). Its notes are in ~/hermes-jobs/%s/" % (
            record["active_step"] + 1, record["status"], job_id))
        fail = 1
    ok, why = check_a2a()
    print(("PASS " if ok else "WARN ") + why)
    ok, why = check_github()
    print(("PASS " if ok else "WARN ") + why)
    return fail


if __name__ == "__main__":
    sys.exit(main())
