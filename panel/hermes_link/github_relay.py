"""Relay between the shared job record and the bots that work from GitHub issues.

When a step is assigned to a GitHub lane (ChatGPT: label chatgpt-job, Muse: label
for-muse), the relay opens one issue in this repository with the step's request,
written as Micah's own request. When the bot finishes, the relay writes the result
back to the job record so the next step (for example Hermes) can continue.

A finished step is recognised by an owner-account comment holding the line
  job-result: <job id>/<step number> PASS   (or FAIL, then a short reason)
by ChatGPT's existing result marker, or by the issue being closed.
Steps that read as legal are never posted to this public repository.
"""

import argparse
import json
import re
import subprocess
import sys
import time

from panel.hermes_link import common

REPO = "someonee12345678-hue/Opencode-"
LEASE_SECONDS = 7 * 86400
RESULT_RE = r"(?im)^\s*job-result:\s*{job}/{step}\s+(PASS|FAIL)\b[ \t:-]*(.*)$"
CHATGPT_MARKER = r"<!-- chatgpt-result:{issue}:[0-9a-fA-F]{{16}} -->"


class GitHub:
    """Small wrapper over the gh CLI, which is signed in on Micah's phone."""

    def __init__(self, repo=REPO):
        self.repo = repo

    def _api(self, *args):
        proc = subprocess.run(["gh", "api", *args], capture_output=True, text=True, timeout=60)
        if proc.returncode != 0:
            raise RuntimeError("gh api failed: %s" % proc.stderr.strip()[:200])
        return json.loads(proc.stdout or "null")

    def owner(self):
        return self._api("user")["login"]

    def create_issue(self, title, body, label):
        out = self._api("-X", "POST", "repos/%s/issues" % self.repo, "-f", "title=" + title,
                        "-f", "body=" + body, "-f", "labels[]=" + label)
        return out["number"]

    def issue(self, number):
        return self._api("repos/%s/issues/%d" % (self.repo, number))

    def comments(self, number):
        return self._api("repos/%s/issues/%d/comments?per_page=100" % (self.repo, number))


def state_path():
    return common.db_path().with_name("github-relay.json")


def load_state():
    try:
        return json.loads(state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state):
    common.write_private(state_path(), json.dumps(state, indent=1, sort_keys=True))


def issue_body(record, claim):
    job = claim["job"]
    ctx = claim.get("context") or {}
    earlier = "\n".join(
        "- Step %s (%s): %s" % (r["step"] + 1, r["lane"], (r["result"] or {}).get("reason", ""))
        for r in record["results"][-5:]) or "- none yet"
    note = ("\nNote from the last step: %s\n" % ctx["brief"][:1500]) if ctx.get("brief") else ""
    return (
        "{text}\n\n"
        "This is step {n} of {total} ({step}) of job `{job}`.\n"
        "Earlier steps:\n{earlier}\n{note}\n"
        "When this step is done, add a comment with your result and this line, so the next "
        "step can start:\n\n"
        "`job-result: {job}/{n} PASS` (or `FAIL` followed by what stopped you)\n"
    ).format(text=common.job_text(job)[:20000], n=claim["step_index"] + 1,
             total=len(record["steps"]), step=claim["step"], job=job["id"],
             earlier=earlier, note=note)


def find_result(gh, owner, number, job_id, step_number):
    issue = gh.issue(number)
    pattern = re.compile(RESULT_RE.format(job=re.escape(job_id), step=step_number))
    marker = re.compile(CHATGPT_MARKER.format(issue=number))
    for comment in reversed(gh.comments(number)):
        if (comment.get("user") or {}).get("login", "").lower() != owner.lower():
            continue
        body = comment.get("body") or ""
        m = pattern.search(body)
        if m:
            return m.group(1).upper() == "PASS", (m.group(2).strip() or "see issue #%d" % number)
        if marker.search(body):
            return True, "ChatGPT result posted on issue #%d" % number
    if issue.get("state") == "closed":
        ok = issue.get("state_reason") != "not_planned"
        return ok, "issue #%d closed%s" % (number, "" if ok else " as not planned")
    return None


def run_once(store, gh, lanes=None):
    state = load_state()
    events = []
    owner = state.get("_owner") or gh.owner()
    state["_owner"] = owner
    for lane, label in (lanes or common.GITHUB_LANES).items():
        if not common.lane_on(lane):
            continue
        while True:
            try:
                claim = store.claim(lane, lease_seconds=LEASE_SECONDS)
            except PermissionError:
                events.append("not-eligible:" + lane)
                break
            if not claim:
                break
            job_id = claim["job"]["id"]
            key = "%s/%d" % (job_id, claim["step_index"])
            record = store.get(job_id)
            if common.looks_legal(common.job_text(claim["job"]), common.job_title(claim["job"])):
                store.checkpoint(job_id, claim["lease_token"], {
                    "brief": "Kept off public GitHub because it reads as legal work; done on the phone instead.",
                    "next_step": claim["step"]}, release=True, next_lane="hermes")
                events.append("kept-local:" + key)
                continue
            entry = state.get(key)
            if entry is None:
                title = "%s (step %d: %s)" % (common.job_title(claim["job"]), claim["step_index"] + 1,
                                              claim["step"])
                number = gh.create_issue(title[:200], issue_body(record, claim), label)
                entry = {"issue": number, "lane": lane}
                events.append("opened:%s#%d" % (key, number))
            entry["token"] = claim["lease_token"]
            state[key] = entry
            store.checkpoint(job_id, claim["lease_token"], {
                "brief": "Waiting on %s in issue #%d" % (lane, entry["issue"]),
                "next_step": claim["step"]})
            save_state(state)
    for key, entry in list(state.items()):
        if key.startswith("_") or "token" not in entry:
            continue
        job_id, step_index = key.rsplit("/", 1)
        found = find_result(gh, owner, entry["issue"], job_id, int(step_index) + 1)
        if found is None:
            continue
        passed, reason = found
        saved = store.result(job_id, entry["token"], {
            "status": "done" if passed else "failed", "reason": reason[:500], "passed": passed})
        if saved and not passed:
            store.update(job_id, status="stalled", decision="%s failed step %s: %s" % (
                entry["lane"], int(step_index) + 1, reason[:300]))
            common.notify("Job stalled", "%s said FAIL on issue #%d" % (entry["lane"], entry["issue"]))
        if saved:
            del state[key]
            events.append("returned:" + key)
        else:  # lease ran out: keep the issue, take the step again next pass, then record it
            entry.pop("token", None)
            events.append("retry:" + key)
    save_state(state)
    return events


def main(argv=None):
    ap = argparse.ArgumentParser(description="Relay job steps to bots that work from GitHub")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--every", type=int, default=120)
    a = ap.parse_args(argv)
    store, gh = common.open_store(), GitHub()
    while True:
        try:
            for what in run_once(store, gh):
                print(time.strftime("%H:%M:%S"), what, flush=True)
        except Exception as exc:
            print(time.strftime("%H:%M:%S"), "relay error:", exc, flush=True)
        if a.once:
            return 0
        time.sleep(max(30, a.every))


if __name__ == "__main__":
    sys.exit(main())
