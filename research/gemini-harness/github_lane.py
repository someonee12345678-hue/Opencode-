"""Gemini lane on GitHub: run every open `for-gemini` issue that has no Gemini PR yet.

Called by .github/workflows/gemini-research.yml. For each issue: bundle.py writes
research/gemini/<n>_GEMINI.md, this pushes it on branch gemini/<n>, opens one draft PR, starts
the repo's PR tests, and replies on the issue with the link and the tokens used.

When Gemini's daily quota is used up, the issue gets one line saying it waits for the reset at
midnight Pacific (the workflow's morning run picks it up) and the loop stops. A batch Gemini can't
take (no source pages, private data) goes to a Claude session with `needs-claude`, never dropped.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

OWNER_REPO = os.environ.get("GITHUB_REPOSITORY", "someonee12345678-hue/Opencode-")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FOR_GEMINI, NEEDS_CLAUDE = "for-gemini", "needs-claude"
KEY_LINE = ("Owner: add GEMINI_API_KEY at https://github.com/someonee12345678-hue/Opencode-/settings/secrets/"
            "actions/new (a free key from https://aistudio.google.com/apikey)")
MARK_QUOTA = "<!-- gemini-lane:quota -->"
MARK_KEY = "<!-- gemini-lane:key -->"


def gh(*args, data=None):
    run = subprocess.run(["gh", "api", *args], input=data, capture_output=True, text=True)
    if run.returncode != 0:
        raise RuntimeError(f"gh api {' '.join(args[:3])}: {run.stderr.strip()[:300]}")
    return json.loads(run.stdout) if run.stdout.strip() else None


def git(*args):
    subprocess.run(["git", *args], cwd=ROOT, check=True)


def comment_once(number, mark, text):
    comments = gh(f"repos/{OWNER_REPO}/issues/{number}/comments?per_page=100")
    if not any(mark in (c.get("body") or "") for c in comments):
        gh("-X", "POST", f"repos/{OWNER_REPO}/issues/{number}/comments", "-f", f"body={text}\n{mark}")


def program_for(issue) -> str:
    body = issue.get("body") or ""
    for mark, program in (("critic-round", "critic.py"), ("case-maker", "cases.py"), ("site-reader", "reader.py")):
        if f"<!-- {mark} -->" in body:
            return program
    return "bundle.py"


def pending(only=None):
    issues = gh(f"repos/{OWNER_REPO}/issues?state=open&labels={FOR_GEMINI}&per_page=100")
    out = []
    for i in sorted((i for i in issues if "pull_request" not in i), key=lambda i: i["number"]):
        if only and i["number"] != only:
            continue
        owner = OWNER_REPO.split("/")[0]
        if gh(f"repos/{OWNER_REPO}/pulls?state=all&head={owner}:gemini/{i['number']}"):
            continue
        out.append(i)
    return out


def to_claude(issue, why):
    n = issue["number"]
    gh("-X", "POST", f"repos/{OWNER_REPO}/issues/{n}/labels", "-f", f"labels[]={NEEDS_CLAUDE}")
    gh("-X", "DELETE", f"repos/{OWNER_REPO}/issues/{n}/labels/{FOR_GEMINI}")
    gh("-X", "POST", f"repos/{OWNER_REPO}/issues/{n}/comments", "-f",
       f"body=Gemini can't take this batch ({why}), so it is labelled needs-claude for a Claude session.")


def publish(issue, out: Path, result: dict):
    n = issue["number"]
    branch = f"gemini/{n}"
    rel = out.relative_to(ROOT)
    git("config", "user.name", "github-actions[bot]")
    git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    git("checkout", "-B", branch, "origin/main")
    git("add", str(rel))
    git("commit", "-m", f"Gemini research for #{n}")
    git("push", "-f", "origin", f"HEAD:refs/heads/{branch}")
    if program_for(issue) != "bundle.py":   # test material, never meant for main: no pull request
        gh("-X", "DELETE", f"repos/{OWNER_REPO}/issues/{n}/labels/{FOR_GEMINI}")
        gh("-X", "POST", f"repos/{OWNER_REPO}/issues/{n}/comments", "-f",
           f"body=Done: {rel} on branch {branch}. Tokens used: {result['tokens']:,}. "
           f"Answered: {result['answered']} of {result['questions']}.")
        git("checkout", "--detach", "origin/main")
        return f"branch {branch}"
    body = (f"Gemini lane (backup for Muse) for #{n}: {result['answered']} of {result['questions']} questions "
            f"answered from the issue's own source pages; {result['tokens']:,} tokens; model "
            f"{result.get('model')}. Quotes from pages outside the trusted list are marked for a person's look.")
    pr = gh("-X", "POST", f"repos/{OWNER_REPO}/pulls", "-f", f"title=Gemini research for #{n}: {issue['title']}"[:250],
            "-f", f"head={branch}", "-f", "base=main", "-F", "draft=true", "-f", f"body={body}")
    subprocess.run(["gh", "workflow", "run", "pr-tests.yml", "--ref", branch], cwd=ROOT)
    gh("-X", "POST", f"repos/{OWNER_REPO}/issues/{n}/comments", "-f",
       f"body=Gemini took this batch over: {pr['html_url']}\n\nTokens used: {result['tokens']:,}. "
       f"Questions answered: {result['answered']} of {result['questions']}.")
    git("checkout", "--detach", "origin/main")
    return pr["html_url"]


def main(argv=None) -> int:
    only = int(argv[0]) if argv and argv[0].strip().isdigit() else None
    jobs = pending(only)
    if not jobs:
        print("No for-gemini batch waits.")
        return 0
    if not os.environ.get("GEMINI_API_KEY"):
        print(KEY_LINE)
        for issue in jobs:
            comment_once(issue["number"], MARK_KEY, f"@{OWNER_REPO.split('/')[0]} {KEY_LINE}")
        return 0
    for issue in jobs:
        n = issue["number"]
        with tempfile.TemporaryDirectory() as tmp:
            body_file = Path(tmp) / "body.md"
            body_file.write_text(issue.get("body") or "", encoding="utf-8")
            out = ROOT / "research" / "gemini" / f"{n}_GEMINI.md"
            labels = ",".join(l["name"] for l in issue.get("labels") or [])
            program = program_for(issue)
            run = subprocess.run([sys.executable, program, "--issue", str(n), "--title", issue["title"],
                                  "--body-file", str(body_file), "--labels", labels, "--out", str(out)],
                                 cwd=HERE, capture_output=True, text=True)
        print(run.stderr[-2000:], file=sys.stderr)
        lines = [l for l in run.stdout.splitlines() if l.startswith("{")]
        result = json.loads(lines[-1]) if lines else {"status": "crashed"}
        if run.returncode == 6 and "ModuleNotFoundError" in run.stdout:
            print(f"#{n}: {result}\nA Python package is missing. Gemini wasn't asked; the batch stays waiting.")
            return 1
        print(f"#{n}: exit {run.returncode} {result}")
        if run.returncode == 5:
            to_claude(issue, "it holds private data, which never goes to Gemini's free tier")
            continue
        if run.returncode == 6:
            to_claude(issue, "it lists no source pages Gemini can read")
            continue
        if result.get("wrote"):
            print("PR:", publish(issue, out, result))
        if run.returncode == 3:
            comment_once(n, MARK_QUOTA, "Gemini's daily quota is used up; this batch waits for the reset at "
                                        "midnight Pacific, and the morning run picks it up by itself.")
            return 0
        if run.returncode == 4 or result["status"] == "crashed":
            comment_once(n, "<!-- gemini-lane:stopped -->",
                         f"@{OWNER_REPO.split('/')[0]} Gemini stopped on this batch (exit {run.returncode}); "
                         "a Claude session can pick it up. The run log has the reason.")
            if run.returncode == 4:
                return 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
