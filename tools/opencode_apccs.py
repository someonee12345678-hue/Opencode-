"""OpenCode lane for apccs jobs that Codex handed off (label muse-lane).

Owner, 17 Dec 2026: "Turn both back on." When Codex is out of usage, Codex CI moves the
job from codex-ci to muse-lane. Muse is no longer used, so this lane builds those jobs:
free NVIDIA first, then Groq for legal work or OpenCode Zen for everything else
(AGENTS.md rule 8: legal work never goes to a DeepSeek-served model).

It runs here because Opencode- is public, so its Actions minutes are free, and the model
keys live here. Only jobs whose Repository: line names the public apccs repository are
taken (AGENTS.md rule 3: nothing private comes into this public repository's logs).

Two ways to hand the build over (Owner, 17 Dec 2026: "Build that route"):
- With QUEUE_TOKEN (a token that can write apccs) it pushes the branch and opens the pull
  request on apccs itself, as before.
- Without it, it needs no new key: it saves the build in this repository's apccs-builds
  branch with the built-in GITHUB_TOKEN (a <job>.patch and a <job>.json record), and the
  apccs workflow "OpenCode intake" opens the pull request there with apccs's own token.
  That route can't change workflow files, because a built-in token may not push them.

Only jobs that Codex itself handed off are taken: the job has a "USAGE: Codex OUT" comment
and no pull request was linked after it, so jobs another lane already built are left alone.

Inputs: QUEUE_TOKEN (optional), GITHUB_TOKEN (this repository's built-in token),
model keys NVIDIA_API_KEY, GROQ_API_KEY, OPENCODE_API_KEY, RUN_URL.
Outputs: one pull request on apccs, or one saved build in apccs-builds, per run.
Errors: a missing token, a failed build or a failed push is recorded, never printed with a token.
"""
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

OWNER = "someonee12345678-hue"
TARGET = OWNER + "/apccs"
API = "https://api.github.com/repos/" + TARGET
HERE = "https://api.github.com/repos/" + OWNER + "/Opencode-"
BUILDS = "apccs-builds"  # branch and folder in this repository that hold saved builds
STALE_TAKEN = 4 * 3600   # a "taken" record older than this means the run died mid-build
RETRY_AFTER = 2 * 3600   # a failed build is tried again only after the Owner removes oc-failed
HANDOFF, TAKEN, FAILED = "muse-lane", "oc-taken", "oc-failed"
SKIP = {TAKEN, FAILED, "codex-taken", "codex-ci", "hold", "held", "blocked"}
HANDED_OFF = "USAGE: Codex OUT"
PULL_LINK = re.compile(r"github\.com/" + OWNER + r"/[\w.-]+/pull/\d+")
MODEL_KEYS = ("NVIDIA_API_KEY", "GROQ_API_KEY", "OPENCODE_API_KEY")
LANES = {
    "nvidia": ("nvidia/minimaxai/minimax-m3.1-flash", "NVIDIA_API_KEY", 45),
    "groq": ("groq/openai/gpt-oss-120b", "GROQ_API_KEY", 30),
    "zen": ("opencode/deepseek-v4.1-flash-free", "OPENCODE_API_KEY", 40),
}
LEGAL = re.compile(r"\b(legal|law|lawyer|court|case[- ]law|statute|litigant|uclrcde|tribunal)\b", re.I)
RULES = ("You are building one job in the apccs repository, which is checked out here.\n"
         "Follow AGENTS.md and CLAUDE.md. Existing code is append-only unless the job says otherwise.\n"
         "Edit files only. Do not commit, push, open pull requests or touch git config.\n"
         "Use the standard library only. When you are done, `python3 -I tools/run_all_tests.py`\n"
         "must print \"SAFE TO MERGE\".\n\nThe job:\n\n")


def labels(issue: dict) -> set:
    """Inputs: issue. Outputs: label names. Errors: none."""
    return {x["name"] if isinstance(x, dict) else x for x in issue.get("labels", [])}


def task_of(body: str | None) -> str:
    """Inputs: issue body. Outputs: the job text above the first --- line. Errors: none."""
    return re.split(r"^---\s*$", body or "", maxsplit=1, flags=re.M)[0].strip()


def target_of(body: str | None) -> str | None:
    """Inputs: issue body. Outputs: the one Repository: target, or None. Errors: none."""
    found = re.findall(r"^Repository:\s*(\S+)\s*$", task_of(body), re.M)
    return found[0] if len(found) == 1 else None


def eligible(issues: list) -> list:
    """Inputs: open apccs issues. Outputs: handed-off apccs jobs, oldest first. Errors: none."""
    jobs = [i for i in issues if "pull_request" not in i and HANDOFF in labels(i)
            and not SKIP & labels(i) and target_of(i.get("body")) == TARGET]
    return sorted(jobs, key=lambda i: i["number"])


def handed_off(comments: list) -> bool:
    """Inputs: the job's comments, oldest first. Outputs: True when Codex handed the job off
    and no pull request was linked after that. Errors: none."""
    last = max((i for i, c in enumerate(comments) if HANDED_OFF in (c.get("body") or "")), default=-1)
    if last < 0:
        return False
    return not any(PULL_LINK.search(c.get("body") or "") for c in comments[last + 1:])


def record_allows(record: dict | None, issue: dict, now: float) -> bool:
    """Inputs: the saved build record for a job (or None), the job, the time now.
    Outputs: True when the job may be built now. Errors: none."""
    if not record:
        return True
    if record.get("status") == "failed":
        return now - float(record.get("at", 0)) > RETRY_AFTER and FAILED not in labels(issue)
    return False


def lanes_for(text: str, env: dict) -> list:
    """Inputs: job text and environment. Outputs: lane names in order, with keys present.
    Errors: none."""
    order = ["nvidia", "groq"] if LEGAL.search(text) else ["nvidia", "zen"]
    return [name for name in order if env.get(LANES[name][1])]


def redact(text: str, secrets: list) -> str:
    """Inputs: text and secret values. Outputs: text with each secret replaced. Errors: none."""
    for value in secrets:
        if value:
            text = text.replace(value, "***")
    return text


def pr_title(issue: dict) -> str:
    """Inputs: job issue. Outputs: the pull request title the job asks for. Errors: none."""
    m = re.search(r'titled\s+"([^"\n]{3,200})"', task_of(issue.get("body")))
    return m[1] if m else issue["title"][:200]


def wants_ready(issue: dict) -> bool:
    """Inputs: job issue. Outputs: True when the job asks for a pull request that is not a draft.
    Errors: none."""
    return bool(re.search(r"not a draft", task_of(issue.get("body")), re.I))


class GitHub:
    """Small REST client. Inputs: token. Outputs: decoded JSON. Errors: urllib errors propagate."""

    def __init__(self, token: str):
        self.token = token

    def call(self, path: str, method: str = "GET", payload: dict | None = None):
        url = path if path.startswith("https://") else API + path
        data = json.dumps(payload).encode() if payload is not None else None
        headers = {"Accept": "application/vnd.github+json", "Content-Type": "application/json",
                   "User-Agent": "opencode-apccs"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read()
        return json.loads(body) if body else None

    def read(self, path: str):
        """Reads public apccs data; falls back to no token if this token can't see apccs."""
        try:
            return self.call(path)
        except urllib.error.HTTPError as err:
            if not self.token or err.code not in (401, 403, 404):
                raise
            return GitHub("").call(path)

    def open_issues(self) -> list:
        return self.read(f"/issues?state=open&labels={HANDOFF}&per_page=100") or []

    def comments(self, n: int) -> list:
        return self.read(f"/issues/{n}/comments?per_page=100") or []

    def comment(self, n: int, text: str) -> None:
        self.call(f"/issues/{n}/comments", "POST", {"body": text})

    def add_label(self, n: int, name: str) -> None:
        self.call(f"/issues/{n}/labels", "POST", {"labels": [name]})

    def remove_label(self, n: int, name: str) -> None:
        try:
            self.call(f"/issues/{n}/labels/{name}", "DELETE")
        except urllib.error.HTTPError as err:
            if err.code != 404:
                raise


def sh(args: list, cwd: str, env: dict | None = None, timeout: int | None = None):
    """Inputs: command, folder, environment, timeout. Outputs: completed process. Errors: timeout."""
    return subprocess.run(args, cwd=cwd, env=env, text=True, capture_output=True, timeout=timeout)


def tests_pass(work: str) -> tuple:
    """Inputs: checkout folder. Outputs: (passed, last part of the output). Errors: none."""
    try:
        done = sh([sys.executable, "-I", "tools/run_all_tests.py"], work, timeout=40 * 60)
    except subprocess.TimeoutExpired:
        return False, "the full test run took more than 40 minutes"
    said = (done.stdout or "") + (done.stderr or "")
    return "SAFE TO MERGE" in said, said[-4000:]


def run_lane(name: str, prompt: str, work: str, env: dict, runner=sh) -> str:
    """Inputs: lane, prompt, folder, environment. Outputs: "" on success or why it failed.
    Errors: none; every failure is returned as text."""
    model, key, minutes = LANES[name]
    child = {k: v for k, v in env.items() if k not in MODEL_KEYS + ("QUEUE_TOKEN", "GH_TOKEN", "GITHUB_TOKEN")}
    child[key] = env[key]
    sh(["git", "reset", "-q", "--hard"], work)
    sh(["git", "clean", "-fdq"], work)
    try:
        done = runner(["opencode", "run", "-m", model, prompt], work, child, minutes * 60)
    except subprocess.TimeoutExpired:
        return f"stopped after {minutes} minutes"
    if done.returncode:
        tail = ((done.stdout or "") + (done.stderr or ""))[-300:].replace("\n", " ")
        return "model run failed: " + tail
    if not sh(["git", "status", "--porcelain"], work).stdout.strip():
        return "made no changes"
    ok, said = tests_pass(work)
    if ok:
        return ""
    try:
        runner(["opencode", "run", "-m", model, "The checks failed. Fix the cause, then stop.\n\n" + said],
               work, child, minutes * 60)
    except subprocess.TimeoutExpired:
        return f"repair round stopped after {minutes} minutes"
    ok, said = tests_pass(work)
    return "" if ok else "tests still fail after one repair round"


def build(gh: GitHub, issue: dict, env: dict, work: str, runner=sh) -> str:
    """Inputs: client, job, environment, empty folder. Outputs: one-line result.
    Errors: none; the result is also posted on the job."""
    n = issue["number"]
    secrets = [env.get("QUEUE_TOKEN", "")] + [env.get(k, "") for k in MODEL_KEYS]
    text = task_of(issue.get("body"))
    names = lanes_for(text, env)
    if not names:
        gh.comment(n, "OpenCode lane: no model key is set, so it couldn't take this job.")
        gh.add_label(n, FAILED)
        return "no model key"
    remote = f"https://x-access-token:{env['QUEUE_TOKEN']}@github.com/{TARGET}.git"
    cloned = sh(["git", "clone", "-q", "--depth", "50", remote, work], os.path.dirname(work))
    if cloned.returncode:
        gh.comment(n, "OpenCode lane: couldn't check out apccs: " + redact(cloned.stderr[-300:], secrets))
        return "clone failed"
    sh(["git", "config", "user.name", "OpenCode lane"], work)
    sh(["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"], work)
    tried, took = [], None
    for name in names:
        why = run_lane(name, RULES + text, work, env, runner)
        if not why:
            took = name
            break
        tried.append(f"{name}: {redact(why, secrets)}")
    run_url = env.get("RUN_URL", "")
    if not took:
        gh.comment(n, "OpenCode lane couldn't build this job, so it waits for Codex's reset or the Owner.\n"
                   + "\n".join("- " + t for t in tried) + (f"\n\nRun: {run_url}" if run_url else ""))
        gh.add_label(n, FAILED)
        gh.remove_label(n, TAKEN)
        return "failed"
    branch = f"opencode-ci/{n}"
    sh(["git", "checkout", "-q", "-b", branch], work)
    sh(["git", "add", "-A"], work)
    sh(["git", "commit", "-q", "-m", f"{pr_title(issue)} (#{n})\n\nAuthor lane: opencode {took}"], work)
    pushed = sh(["git", "push", "-q", "--force", "origin", branch], work)
    if pushed.returncode:
        why = redact((pushed.stderr or "")[-400:], secrets).replace("\n", " ")
        hint = (" The token needs the Workflows permission to push workflow files."
                if "workflow" in why.lower() else "")
        gh.comment(n, f"OpenCode ({took}) built this job and its tests pass, but the push to apccs failed: "
                   f"{why}.{hint}")
        gh.add_label(n, FAILED)
        gh.remove_label(n, TAKEN)
        return "push failed"
    pull = gh.call("/pulls", "POST", {
        "title": pr_title(issue), "head": branch, "base": "main", "draft": not wants_ready(issue),
        "body": f"Builds #{n}.\n\nAuthor lane: opencode {took} (Codex was out of usage).\n"
                f"`python3 -I tools/run_all_tests.py` printed SAFE TO MERGE in the build run."
                + (f"\n\nRun: {run_url}" if run_url else "")})
    gh.comment(n, f"OpenCode ({took}) built this as #{pull['number']}; its tests printed SAFE TO MERGE.")
    return f"built #{pull['number']} with {took}"


class Store:
    """Saved builds in this repository's apccs-builds branch.
    Inputs: a client holding this repository's built-in token. Outputs: records and patches.
    Errors: urllib errors other than "not found" propagate."""

    def __init__(self, gh: GitHub):
        self.gh = gh

    def path(self, n: int, ext: str) -> str:
        return f"{HERE}/contents/{BUILDS}/{n}.{ext}"

    def read(self, n: int) -> dict | None:
        try:
            got = self.gh.call(self.path(n, "json") + f"?ref={BUILDS}")
        except urllib.error.HTTPError as err:
            if err.code == 404:
                return None
            raise
        return json.loads(base64.b64decode(got["content"]).decode())

    def ensure_branch(self) -> None:
        try:
            self.gh.call(f"{HERE}/git/ref/heads/{BUILDS}")
        except urllib.error.HTTPError as err:
            if err.code != 404:
                raise
            main_sha = self.gh.call(f"{HERE}/git/ref/heads/main")["object"]["sha"]
            self.gh.call(f"{HERE}/git/refs", "POST", {"ref": f"refs/heads/{BUILDS}", "sha": main_sha})

    def put(self, n: int, ext: str, data: bytes, message: str) -> None:
        payload = {"message": message, "branch": BUILDS, "content": base64.b64encode(data).decode()}
        try:
            payload["sha"] = self.gh.call(self.path(n, ext) + f"?ref={BUILDS}")["sha"]
        except urllib.error.HTTPError as err:
            if err.code != 404:
                raise
        self.gh.call(self.path(n, ext), "PUT", payload)

    def save(self, n: int, record: dict, patch: bytes | None = None) -> None:
        self.ensure_branch()
        if patch is not None:
            self.put(n, "patch", patch, f"apccs #{n}: OpenCode build")
        self.put(n, "json", json.dumps(record, indent=1).encode(), f"apccs #{n}: {record['status']}")


def handoff_build(store, issue: dict, env: dict, work: str, runner=sh, now=time.time) -> str:
    """Inputs: store, job, environment, empty folder. Outputs: one-line result.
    Errors: none; every outcome is saved as the job's record for the apccs intake."""
    n = issue["number"]
    secrets = [env.get("GITHUB_TOKEN", "")] + [env.get(k, "") for k in MODEL_KEYS]
    text = task_of(issue.get("body"))
    base = {"job": n, "run": env.get("RUN_URL", "")}

    def failed(why: list) -> str:
        store.save(n, dict(base, status="failed", at=now(), why=[redact(w, secrets)[:400] for w in why]))
        return "failed"

    names = lanes_for(text, env)
    if not names:
        return failed(["no model key is set"])
    cloned = sh(["git", "clone", "-q", "--depth", "50", f"https://github.com/{TARGET}.git", work],
                os.path.dirname(work))
    if cloned.returncode:
        return failed(["couldn't check out apccs: " + cloned.stderr[-300:]])
    tried, took = [], None
    for name in names:
        why = run_lane(name, RULES + text, work, env, runner)
        if not why:
            took = name
            break
        tried.append(f"{name}: {why}")
    if not took:
        return failed(tried)
    sh(["git", "add", "-A"], work)
    patch = subprocess.run(["git", "diff", "--cached", "--binary"], cwd=work, capture_output=True).stdout
    files = sh(["git", "diff", "--cached", "--name-only"], work).stdout.split()
    store.save(n, dict(base, status="built", at=now(), lane=took, files=files,
                       base=sh(["git", "rev-parse", "HEAD"], work).stdout.strip(),
                       workflow_files=any(f.startswith(".github/") for f in files)), patch)
    return f"saved the build of #{n} ({took}) for the apccs intake"


def pick(gh: GitHub, store, now: float) -> dict | None:
    """Inputs: client, store (None when QUEUE_TOKEN is set), time now. Outputs: the next job or
    None. Errors: API errors propagate. A "taken" record from a run that died is marked failed."""
    for issue in eligible(gh.open_issues()):
        if not handed_off(gh.comments(issue["number"])):
            continue
        if store is None:
            return issue
        record = store.read(issue["number"])
        if record and record.get("status") == "taken" and now - float(record.get("at", 0)) > STALE_TAKEN:
            record = dict(record, status="failed", at=now, why=["the build run stopped before it finished"])
            store.save(issue["number"], record)
        if record_allows(record, issue, now):
            return issue
    return None


def main(env=None, gh=None, store=None, now=time.time) -> int:
    """Inputs: environment. Outputs: exit code; with --pick, writes job=<n> to GITHUB_OUTPUT.
    Errors: with neither QUEUE_TOKEN nor GITHUB_TOKEN it says so and ends green; a crash is recorded."""
    env = dict(os.environ if env is None else env)
    direct = bool(env.get("QUEUE_TOKEN"))
    if not direct and not env.get("GITHUB_TOKEN"):
        # No way to hand a build over: end green and say why, instead of a red run every 30 minutes.
        print("Neither QUEUE_TOKEN nor GITHUB_TOKEN is set, so this lane can't build apccs jobs.")
        if "--pick" in sys.argv:
            with open(env.get("GITHUB_OUTPUT", os.devnull), "a", encoding="utf-8") as out:
                out.write("job=0\n")
        return 0
    gh = gh or GitHub(env["QUEUE_TOKEN"] if direct else env["GITHUB_TOKEN"])
    if not direct:
        store = store or Store(gh)
    issue = pick(gh, None if direct else store, now())
    if "--pick" in sys.argv:
        with open(env.get("GITHUB_OUTPUT", os.devnull), "a", encoding="utf-8") as out:
            out.write(f"job={issue['number'] if issue else 0}\n")
        print(f"Next job: #{issue['number']}" if issue else "No handed-off apccs job waiting.")
        return 0
    if not issue:
        print("No handed-off apccs job waiting.")
        return 0
    n = issue["number"]
    secrets = [env.get("QUEUE_TOKEN", ""), env.get("GITHUB_TOKEN", "")] + [env.get(k, "") for k in MODEL_KEYS]
    if direct:
        gh.add_label(n, TAKEN)
        gh.comment(n, "Taken by the OpenCode lane." + (f" Run: {env['RUN_URL']}" if env.get("RUN_URL") else ""))
    else:
        store.save(n, {"job": n, "status": "taken", "at": now(), "run": env.get("RUN_URL", "")})
    try:
        with tempfile.TemporaryDirectory() as tmp:
            work = os.path.join(tmp, "apccs")
            result = build(gh, issue, env, work) if direct else handoff_build(store, issue, env, work, now=now)
    except Exception as err:  # the job must never stay taken after a crash
        why = "OpenCode lane stopped with an error: " + redact(f"{type(err).__name__}: {err}", secrets)[:300]
        if direct:
            gh.comment(n, why)
            gh.add_label(n, FAILED)
            gh.remove_label(n, TAKEN)
        else:
            store.save(n, {"job": n, "status": "failed", "at": now(), "run": env.get("RUN_URL", ""), "why": [why]})
        result = "error"
    print(f"#{n}: {result}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
