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
# A GitHub lane that hasn't answered in this many hours hands the step to its backup.
STALE_HOURS = {"chatgpt": 30, "muse": 36}
WAKE_WORKFLOW = "wake-chatgpt.yml"
WAKE_BRANCH = "chatgpt/wake"
WAKE_EVERY_SECONDS = 1800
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

    def comments(self, number, repo=None):
        return self._api("repos/%s/issues/%d/comments?per_page=100" % (repo or self.repo, number))

    def labelled_issues(self, label, repo=None):
        items = self._api("repos/%s/issues?state=open&per_page=100&labels=%s" % (repo or self.repo, label))
        return [i for i in items or [] if "pull_request" not in i]

    def open_pulls(self, repo=None):
        return self._api("repos/%s/pulls?state=open&per_page=100" % (repo or self.repo)) or []

    def check_runs(self, repo, sha):
        return (self._api("repos/%s/commits/%s/check-runs?per_page=100" % (repo, sha)) or {}).get("check_runs", [])

    def owner_issues(self, owner, repo=None):
        items = self._api("repos/%s/issues?state=open&per_page=100&sort=created&creator=%s"
                          % (repo or self.repo, owner))
        return [i for i in items or [] if "pull_request" not in i]

    def comment(self, number, body, repo=None):
        return self._api("-X", "POST", "repos/%s/issues/%d/comments" % (repo or self.repo, number),
                         "-f", "body=" + body)

    def dispatch(self, workflow, inputs=None, repo=None, ref="main"):
        args = ["-X", "POST", "repos/%s/actions/workflows/%s/dispatches" % (repo or self.repo, workflow),
                "-f", "ref=" + ref]
        for key, value in (inputs or {}).items():
            args += ["-f", "inputs[%s]=%s" % (key, value)]
        proc = subprocess.run(["gh", "api", *args], capture_output=True, text=True, timeout=60)
        if proc.returncode != 0:
            raise RuntimeError("gh api failed: %s" % proc.stderr.strip()[:200])
        return True

    def file_text(self, path, ref, repo=None):
        import base64
        data = self._api("repos/%s/contents/%s?ref=%s" % (repo or self.repo, path, ref))
        return base64.b64decode(data.get("content") or "").decode("utf-8", "replace")

    def pull(self, number, repo=None):
        return self._api("repos/%s/pulls/%d" % (repo or self.repo, number))

    def runs(self, repo=None, branch="main", per_page=30):
        data = self._api("repos/%s/actions/runs?branch=%s&per_page=%d" % (repo or self.repo, branch, per_page))
        return (data or {}).get("workflow_runs", [])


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
        # A closed issue with no result line is NOT a pass: the step stops here
        # and the relay tells Micah (run_once stalls the job and notifies once).
        # For code jobs, done means the pull request merged, never the issue closed.
        return False, "issue #%d closed with no result line; the step is stopped, not passed" % number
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
                entry = {"issue": number, "lane": lane, "opened": time.time()}
                events.append("opened:%s#%d" % (key, number))
                # ChatGPT is woken for it by drive_chatgpt_wake once its current job is answered.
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
            moved = move_if_stale(store, state, key, entry)
            if moved:
                events.append(moved)
            continue
        passed, reason = found
        try:
            from panel.hermes_link import breaker
            breaker.record(entry["lane"], passed, reason)
        except Exception:
            pass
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
    try:
        woke = drive_chatgpt_wake(gh, state, owner)
        if woke:
            events.append(woke)
        state.get("_wake", {}).pop("error", None)
    except Exception as exc:  # a GitHub hiccup must not stop the relay; the watch reports it
        state.setdefault("_wake", {})["error"] = str(exc)[:200]
    save_state(state)
    return events


def wake_chatgpt(gh, state, number):
    """Start the ChatGPT wake workflow for one issue (Micah's ChatGPT task watches PR #701)."""
    try:
        gh.dispatch(WAKE_WORKFLOW, {"issue": str(number)})
    except Exception as exc:
        common.notify("ChatGPT wake failed", "issue #%d: %s" % (number, str(exc)[:120]))
        return "wake-failed:#%d" % number
    wakes = state.setdefault("_wake", {})
    wakes["last"] = time.time()
    wakes["issue"] = number
    wakes.setdefault("since", {})[str(number)] = time.time()
    return "woke-chatgpt:#%d" % number


def _chatgpt_answered(gh, owner, number):
    marker = re.compile(CHATGPT_MARKER.format(issue=number))
    issue = gh.issue(number)
    if issue.get("state") == "closed":
        return True
    return any((c.get("user") or {}).get("login", "").lower() == owner.lower()
               and marker.search(c.get("body") or "") for c in gh.comments(number))


def drive_chatgpt_wake(gh, state, owner, now=None):
    """Keep ChatGPT busy: when the job it was woken for has its answer, wake the next one.

    ChatGPT jobs are open issues labelled chatgpt-job. The wake branch's .wake/job.json
    names the job ChatGPT is on. Once that job has ChatGPT's result comment (or is
    closed), the oldest unanswered chatgpt-job issue gets the next wake. A job that
    stays unanswered past STALE_HOURS is reported to Micah once.
    """
    now = now or time.time()
    wakes = state.setdefault("_wake", {})
    try:
        current = json.loads(gh.file_text(".wake/job.json", WAKE_BRANCH)).get("issue_number")
    except Exception:
        current = None
    since = wakes.setdefault("since", {})
    if current is not None:
        since.setdefault(str(current), now)
        if not _chatgpt_answered(gh, owner, int(current)):
            waited = now - since[str(current)]
            if waited > STALE_HOURS["chatgpt"] * 3600 and wakes.get("told") != current:
                wakes["told"] = current
                common.notify("ChatGPT is stuck", "No answer on issue #%s for %d hours. Muse is the backup."
                              % (current, waited // 3600))
                return "chatgpt-stale:#%s" % current
            return None
    if now - wakes.get("last", 0) < WAKE_EVERY_SECONDS:
        return None
    for issue in sorted(gh.labelled_issues("chatgpt-job"), key=lambda i: i["number"]):
        number = issue["number"]
        if number == current or any((l.get("name") or "").lower() == "legal"
                                    for l in issue.get("labels", []) if isinstance(l, dict)):
            continue
        if not _chatgpt_answered(gh, owner, number):
            return wake_chatgpt(gh, state, number)
    return None


def move_if_stale(store, state, key, entry, now=None):
    """A GitHub lane that hasn't answered in time hands its step to its backup by itself."""
    now = now or time.time()
    lane = entry.get("lane")
    opened = entry.setdefault("opened", now)
    if now - opened < STALE_HOURS.get(lane, 36) * 3600 or entry.get("told"):
        return None
    job_id, step_index = key.rsplit("/", 1)
    backup = common.lane_map().get(lane, {}).get("backup")
    hours = int((now - opened) // 3600)
    try:
        from panel.hermes_link import breaker
        breaker.record(lane, False, "no answer in %d hours" % hours)
    except Exception:
        pass
    if backup and common.lane_on(backup):
        note = {"brief": "%s didn't answer issue #%d in %d hours, so %s takes this step."
                         % (lane, entry["issue"], hours, backup),
                "next_step": None}
        if store.checkpoint(job_id, entry["token"], note, release=True, next_lane=backup):
            common.notify("Lane moved", "%s was quiet on #%d for %d h; %s took over."
                          % (lane, entry["issue"], hours, backup))
            del state[key]
            return "moved:%s->%s" % (key, backup)
        entry.pop("token", None)  # lease ran out: the step is taken again next pass
        return None
    entry["told"] = True
    common.notify("Job waiting", "%s hasn't answered issue #%d in %d hours and has no open backup."
                  % (lane, entry["issue"], hours))
    return "stale:" + key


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
