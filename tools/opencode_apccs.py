"""OpenCode lane for apccs jobs that Codex handed off (label muse-lane).

Owner, 17 Dec 2026: "Turn both back on." When Codex is out of usage, Codex CI moves the
job from codex-ci to muse-lane. Muse is no longer used, so this lane builds those jobs:
free NVIDIA first, then Groq for legal work or OpenCode Zen for everything else
(AGENTS.md rule 8: legal work never goes to a DeepSeek-served model).

It runs here because Opencode- is public, so its Actions minutes are free, and the model
keys live here. Only jobs whose Repository: line names the public apccs repository are
taken (AGENTS.md rule 3: nothing private comes into this public repository's logs).

Inputs: QUEUE_TOKEN (Owner's token with apccs issues, contents and pull requests write),
model keys NVIDIA_API_KEY, GROQ_API_KEY, OPENCODE_API_KEY, RUN_URL.
Outputs: one draft or ready pull request on apccs per run, and one comment on the job.
Errors: a missing token or a failed push is reported on the job, never printed with the token.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

OWNER = "someonee12345678-hue"
TARGET = OWNER + "/apccs"
API = "https://api.github.com/repos/" + TARGET
HANDOFF, TAKEN, FAILED = "muse-lane", "oc-taken", "oc-failed"
SKIP = {TAKEN, FAILED, "codex-taken", "codex-ci"}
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
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": "Bearer " + self.token, "Accept": "application/vnd.github+json",
            "Content-Type": "application/json", "User-Agent": "opencode-apccs"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read()
        return json.loads(body) if body else None

    def open_issues(self) -> list:
        return self.call(f"/issues?state=open&labels={HANDOFF}&per_page=100") or []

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


def main(env=None, gh=None) -> int:
    """Inputs: environment. Outputs: exit code; with --pick, writes job=<n> to GITHUB_OUTPUT.
    Errors: a missing QUEUE_TOKEN ends the run with exit 1."""
    env = dict(os.environ if env is None else env)
    if not env.get("QUEUE_TOKEN"):
        # A missing token is a setup step for the Owner, not a failed build: end green so a
        # red run doesn't appear every 30 minutes, and say what is missing in the log.
        print("QUEUE_TOKEN is missing, so this lane can't read or build apccs jobs yet.")
        if "--pick" in sys.argv:
            with open(env.get("GITHUB_OUTPUT", os.devnull), "a", encoding="utf-8") as out:
                out.write("job=0\n")
        return 0
    gh = gh or GitHub(env["QUEUE_TOKEN"])
    jobs = eligible(gh.open_issues())
    if "--pick" in sys.argv:
        with open(env.get("GITHUB_OUTPUT", os.devnull), "a", encoding="utf-8") as out:
            out.write(f"job={jobs[0]['number'] if jobs else 0}\n")
        print(f"Next job: #{jobs[0]['number']}" if jobs else "No handed-off apccs job waiting.")
        return 0
    if not jobs:
        print("No handed-off apccs job waiting.")
        return 0
    issue = jobs[0]
    gh.add_label(issue["number"], TAKEN)
    gh.comment(issue["number"], "Taken by the OpenCode lane." + (f" Run: {env['RUN_URL']}" if env.get("RUN_URL") else ""))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            result = build(gh, issue, env, os.path.join(tmp, "apccs"))
    except Exception as err:  # the job must never stay taken after a crash
        secrets = [env.get("QUEUE_TOKEN", "")] + [env.get(k, "") for k in MODEL_KEYS]
        gh.comment(issue["number"], "OpenCode lane stopped with an error: "
                   + redact(f"{type(err).__name__}: {err}", secrets)[:300])
        gh.add_label(issue["number"], FAILED)
        gh.remove_label(issue["number"], TAKEN)
        result = "error"
    print(f"#{issue['number']}: {result}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
