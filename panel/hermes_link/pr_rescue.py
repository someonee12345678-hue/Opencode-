"""PR rescue: when a bot's pull request fails its checks, another lane fixes it and the work goes on.

Runs with the GitHub intake (every 10 minutes). For each open pull request in Micah's
repositories that a bot made (branch starts with muse/, chatgpt/, hermes/ or
claude/hermes-), it looks at the checks on the newest commit. When a check has failed and
has been red for 30 minutes with no newer commit, it:

1. checks the branch out on the phone in ~/repos/rescue/<repo>-<number>,
2. adds a shared job: plan and fix (Hermes, with its backup brain as backup), then a
   deterministic push-fix step that pushes the new commits to the same branch (never a
   force push, never main, no control files, no keys), then a short report,
3. tells Micah only if the same pull request is still red after 2 rescues.

The pushed commit re-runs the checks, so the pull request moves on without Micah. Merging
stays his.
"""

import json
import os
import re
import subprocess
import time
from pathlib import Path

from panel.hermes_link import autoroute, common

BOT_BRANCH = re.compile(r"^(muse/|chatgpt/|hermes/|claude/hermes-)")
RED = ("failure", "timed_out", "startup_failure")
WAIT_SECONDS = 1800
MAX_RESCUES = 2
CONTROL = re.compile(r"(^\.github/workflows/|^runner/|^AGENTS\.md$|^TASK\.md$|^opencode\.json$|"
                     r"^phone/phone_runner\.py$|secret|token|auth)", re.I)


def state_path():
    return common.db_path().with_name("pr-rescue.json")


def load_state():
    try:
        return json.loads(state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state):
    common.write_private(state_path(), json.dumps(state, indent=1, sort_keys=True))


def rescue_dir(repo, number):
    return common.HOME / "repos" / "rescue" / ("%s-%d" % (repo.split("/")[-1], number))


def checkout(repo, branch, folder):
    """Clone or refresh the PR branch on the phone (gh is signed in there)."""
    folder = Path(folder)
    if (folder / ".git").exists():
        cmds = [["git", "-C", str(folder), "fetch", "-q", "origin", branch],
                ["git", "-C", str(folder), "checkout", "-q", "-B", branch, "origin/" + branch]]
    else:
        folder.parent.mkdir(parents=True, exist_ok=True)
        cmds = [["gh", "repo", "clone", repo, str(folder), "--", "-q", "--depth", "50", "--branch", branch]]
    for cmd in cmds:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600, stdin=subprocess.DEVNULL)
        if proc.returncode != 0:
            raise RuntimeError("%s failed: %s" % (" ".join(cmd[:3]), proc.stderr.strip()[:200]))


def failing_checks(runs, now):
    """Failed check runs, or None while anything is still running or the red is under 30 minutes old."""
    if not runs or any(r.get("status") != "completed" for r in runs):
        return None
    red = [r for r in runs if r.get("conclusion") in RED]
    if not red:
        return None
    from datetime import datetime
    newest = max(datetime.fromisoformat((r.get("completed_at") or "1970-01-01T00:00:00Z")
                                        .replace("Z", "+00:00")).timestamp() for r in red)
    return red if now - newest >= WAIT_SECONDS else None


def job_text(repo, pull, red, folder):
    lines = ["Fix the failing checks on pull request %s#%d (branch %s): %s" % (
        repo, pull["number"], pull["head"]["ref"], pull.get("title", "")), "",
        "The branch is checked out on this phone in %s. Work only there." % folder, "",
        "Failing checks:"]
    for run in red[:6]:
        out = run.get("output") or {}
        lines.append("- %s: %s" % (run.get("name"), ((out.get("title") or "") + " " +
                                                     (out.get("summary") or ""))[:600].strip()))
    lines += ["",
              "Find the cause from the check logs (gh run view --log-failed) and make the smallest change "
              "that fixes it. Never skip, delete or weaken a test to get green. Run the same tests locally. "
              "Commit with a clear message. Don't push: the push-fix step pushes your commits to the same "
              "branch. If the fix needs something only Micah can do, say exactly what in your result line."]
    return "\n".join(lines)


def run_once(store, gh, now=None, prepare=checkout):
    now = now or time.time()
    state = load_state()
    owner = state.get("_owner") or gh.owner()
    state["_owner"] = owner
    events = []
    from panel.hermes_link.intake import repos
    open_keys = set()
    for repo in repos():
        try:
            pulls = gh.open_pulls(repo)
        except Exception as exc:
            events.append("cannot-read:%s:%s" % (repo, str(exc)[:60]))
            continue
        for pull in pulls:
            open_keys.add("%s#%d" % (repo, pull["number"]))
            ref = (pull.get("head") or {}).get("ref") or ""
            if not BOT_BRANCH.match(ref) or (pull.get("user") or {}).get("login", "").lower() != owner.lower():
                continue
            key = "%s#%d" % (repo, pull["number"])
            entry = state.setdefault(key, {"heads": {}, "count": 0})
            sha = pull["head"]["sha"]
            if sha in entry["heads"]:
                continue
            red = failing_checks(gh.check_runs(repo, sha), now)
            if not red:
                continue
            if entry["count"] >= MAX_RESCUES:
                if not entry.get("told"):
                    entry["told"] = True
                    common.notify("PR still failing", "%s is red after %d fixes: %s" % (
                        key, MAX_RESCUES, ", ".join(r.get("name", "?") for r in red)[:150]))
                    events.append("gave-up:" + key)
                continue
            folder = rescue_dir(repo, pull["number"])
            try:
                prepare(repo, ref, folder)
            except Exception as exc:
                events.append("checkout-failed:%s:%s" % (key, str(exc)[:80]))
                continue
            text = job_text(repo, pull, red, folder)
            legal = autoroute.classify(pull.get("title", ""), text, (), repo)["legal"]
            job_id = "fix-%s-%d-%s" % (re.sub(r"[^a-z0-9]", "", repo.split("/")[-1].lower())[:20],
                                       pull["number"], sha[:7])
            job = {"id": job_id, "title": "Fix failing checks on %s" % key, "text": text, "kind": "code",
                   "privacy": "public",
                   "steps": [{"name": "plan", "lane": "hermes"}, {"name": "code", "lane": "hermes"},
                             {"name": "push-fix", "lane": "factory"}, {"name": "report", "lane": "hermes"}],
                   "rescue": {"repo": repo, "pr": pull["number"], "branch": ref, "dir": str(folder),
                              "legal": legal}}
            try:
                store.create(job, legal=True)
            except (ValueError, PermissionError) as exc:
                events.append("refused:%s:%s" % (key, str(exc)[:60]))
                continue
            entry["heads"][sha] = job_id
            entry["count"] += 1
            events.append("rescue:%s as %s" % (key, job_id))
    # A job's status follows its pull request: when a tracked bot PR has merged,
    # its rescue jobs are done, however their steps were left.
    for key, entry in list(state.items()):
        if key.startswith("_") or key in open_keys or entry.get("closed"):
            continue
        repo, _, number = key.rpartition("#")
        try:
            pull = gh.pull(int(number), repo=repo)
        except Exception:
            continue
        if not (pull.get("merged") or pull.get("merged_at")):
            continue
        entry["closed"] = "merged"
        for job_id in (entry.get("heads") or {}).values():
            record = store.get(job_id)
            if record and record["status"] not in ("done", "failed"):
                store.update(job_id, status="done",
                             decision="pull request %s merged; the rescue job is done" % key)
                events.append("merged:%s closes %s" % (key, job_id))
    save_state(state)
    return events


def _git(folder, *args):
    proc = subprocess.run(["git", "-C", folder, *args], capture_output=True, text=True, timeout=300,
                          stdin=subprocess.DEVNULL)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def push_fix(job):
    """The deterministic push step. Returns (code, text ending in a RESULT line)."""
    info = job.get("rescue") or {}
    folder, branch = info.get("dir"), info.get("branch") or ""
    if not folder or not os.path.isdir(folder) or not BOT_BRANCH.match(branch):
        return 1, "RESULT: FAIL - no rescue checkout or not a bot branch"
    code, dirty = _git(folder, "status", "--porcelain")
    if code or dirty.strip():
        return 1, "RESULT: FAIL - uncommitted changes left in %s" % folder
    code, ahead = _git(folder, "rev-list", "--count", "origin/%s..HEAD" % branch)
    if code or not ahead.strip().isdigit() or int(ahead.strip()) == 0:
        return 1, "RESULT: FAIL - the fix step made no commit"
    code, names = _git(folder, "diff", "--name-status", "origin/%s..HEAD" % branch)
    for line in names.splitlines():
        parts = line.split("\t")
        status, path = parts[0], parts[-1]
        if CONTROL.search(path):
            return 1, "RESULT: FAIL - the fix touches %s, which only Micah may change" % path
        if status.startswith("D") and re.search(r"(^|/)tests?/|test_", path):
            return 1, "RESULT: FAIL - the fix deletes a test (%s)" % path
    code, diff = _git(folder, "diff", "origin/%s..HEAD" % branch)
    if common.has_secret(diff):
        return 1, "RESULT: FAIL - the fix has key-looking text; nothing was pushed"
    code, out = _git(folder, "push", "origin", "HEAD:refs/heads/%s" % branch)
    if code:
        return 1, "RESULT: FAIL - push refused: %s" % out.strip()[-200:]
    return 0, "RESULT: PASS - pushed %s new commit(s) to %s; the checks run again" % (ahead.strip(), branch)
