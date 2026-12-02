"""Auto-merge gate for Micah's private repositories.

The same file works in every repository: it reads the repository from
GITHUB_REPOSITORY, the owner from GITHUB_REPOSITORY_OWNER, the workflow token
from GH_TOKEN and the optional control-file token from MERGE_TOKEN.

It never checks out or runs pull request code. It only reads GitHub's records,
merges pull requests that pass every rule, and posts a short summary.
"""

import json
import os
import time
import urllib.error
import urllib.request

HOLD_LABELS = {"hold", "do-not-merge", "do not merge"}
CLAUDE_MARKER = "Generated with [Claude Code]"
SIGN_OFF = "Ready to merge."
CONTROL_PREFIX = ".github/workflows/"
UNDO_NOTE = "Merged by the auto-merge gate. Undo: open this pull request and tap Revert."
NEEDS_TAP = "Needs Micah's tap: it changes the control files."
CLEAN_STATES = {"clean", "has_hooks"}
ALLOWED_CONCLUSIONS = {"success", "neutral", "skipped"}


def make_transport(api):
    """Return a transport that sends real GitHub REST requests."""

    def transport(method, path, body=None, missing_ok=False, token=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(api + path, data=data, method=method, headers={
            "Authorization": "Bearer " + (token or ""),
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "auto-merge-gate",
        })
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read()
        except urllib.error.HTTPError as error:
            if missing_ok and error.code == 404:
                return None
            raise
        return json.loads(raw) if raw else {}

    return transport


def make_report():
    """Return a reporter that prints and appends to the run summary."""

    def report(text):
        print(text)
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as handle:
                handle.write(text + "\n")

    return report


class Gate:
    """The auto-merge gate's rules and GitHub calls."""

    def __init__(self, repo, token, owner, api="https://api.github.com",
                 dry_run=False, merge_token=None, transport=None, report=None,
                 sleep=time.sleep, mergeable_attempts=6, mergeable_delay=5):
        self.repo = repo
        self.token = token
        self.owner = owner
        self.dry_run = dry_run
        self.merge_token = merge_token or None
        self.transport = transport or make_transport(api)
        self.report = report or make_report()
        self.sleep = sleep
        self.mergeable_attempts = mergeable_attempts
        self.mergeable_delay = mergeable_delay

    def call(self, method, path, body=None, missing_ok=False, token=None):
        """Send one GitHub request with the workflow token unless a token is given."""
        return self.transport(method, path, body, missing_ok, token or self.token)

    def stop_reason(self):
        """Return why everything must stop (STOP issue or STOP file), or None."""
        for issue in self.call("GET", f"/repos/{self.repo}/issues?state=open&per_page=100") or []:
            title = (issue.get("title") or "").strip().upper()
            if "pull_request" not in issue and title.startswith("STOP"):
                return f"open issue #{issue['number']} is titled STOP"
        if self.call("GET", f"/repos/{self.repo}/contents/STOP?ref=main", missing_ok=True) is not None:
            return "a STOP file is on main"
        return None

    def fresh(self, number):
        """Read one pull request, waiting briefly while GitHub works out if it can merge."""
        pull = {}
        for attempt in range(self.mergeable_attempts):
            pull = self.call("GET", f"/repos/{self.repo}/pulls/{number}") or {}
            if pull.get("mergeable") is not None:
                break
            if attempt + 1 < self.mergeable_attempts:
                self.sleep(self.mergeable_delay)
        return pull

    def check_problem(self, sha):
        """Return why the checks on commit sha are not all green yet, or None."""
        runs = self.call("GET", f"/repos/{self.repo}/commits/{sha}/check-runs?per_page=100") or {}
        newest = {}
        for run in runs.get("check_runs", []) or []:
            name = run.get("name") or ""
            current = newest.get(name)
            if current is None or run.get("id", 0) > current.get("id", 0):
                newest[name] = run
        for name, run in newest.items():
            if run.get("status") != "completed":
                return f"check '{name}' is still running"
            if run.get("conclusion") not in ALLOWED_CONCLUSIONS:
                return f"check '{name}' is {run.get('conclusion')}"
        statuses = self.call("GET", f"/repos/{self.repo}/commits/{sha}/status") or {}
        for entry in statuses.get("statuses", []) or []:
            state = entry.get("state")
            if state == "pending":
                return "a commit status is still running"
            if state not in ALLOWED_CONCLUSIONS:
                return f"a commit status is {state}"
        return None

    def has_sign_off(self, number, sha):
        """True when the repository owner commented the exact sign-off after sha."""
        commit = self.call("GET", f"/repos/{self.repo}/commits/{sha}") or {}
        commit_info = commit.get("commit") or {}
        committed = ((commit_info.get("committer") or {}).get("date")
                     or (commit_info.get("author") or {}).get("date") or "")
        comments = self.call(
            "GET", f"/repos/{self.repo}/issues/{number}/comments?per_page=100") or []
        for comment in comments:
            login = ((comment.get("user") or {}).get("login") or "")
            body = comment.get("body") or ""
            created = comment.get("created_at") or ""
            if login.lower() != self.owner.lower():
                continue
            if SIGN_OFF not in body:
                continue
            if committed and created and created > committed:
                return True
        return False

    def changed_files(self, number):
        """Return the filenames changed by one pull request."""
        files = self.call(
            "GET", f"/repos/{self.repo}/pulls/{number}/files?per_page=100") or []
        return [item.get("filename") or "" for item in files]

    def comment_once(self, number, body):
        """Post a comment unless the same comment is already on the pull request."""
        comments = self.call(
            "GET", f"/repos/{self.repo}/issues/{number}/comments?per_page=100") or []
        for comment in comments:
            if (comment.get("body") or "").strip() == body:
                return False
        self.call("POST", f"/repos/{self.repo}/issues/{number}/comments", {"body": body})
        return True

    def run(self):
        """Check every open pull request into main and merge the ones that pass."""
        lines = ["## Auto-merge gate" + (" (dry run: nothing merged)" if self.dry_run else ""), ""]
        reason = self.stop_reason()
        if reason:
            lines.append(f"Stopped: {reason}. Nothing was merged.")
            self.report("\n".join(lines))
            return lines
        pulls = self.call(
            "GET", f"/repos/{self.repo}/pulls?state=open&base=main&per_page=50") or []
        if not pulls:
            lines.append("No open pull requests.")
        merged = 0
        for item in pulls:
            number = item["number"]
            labels = {(label.get("name") or "").lower() for label in item.get("labels", []) or []}
            if item.get("draft"):
                lines.append(f"- #{number}: waiting (draft).")
                continue
            if labels & HOLD_LABELS:
                lines.append(f"- #{number}: held (hold label).")
                continue
            try:
                pull = self.fresh(number)
                if pull.get("state") != "open":
                    continue
                if CLAUDE_MARKER in (pull.get("body") or ""):
                    lines.append(f"- #{number}: needs Micah's tap (written by Claude).")
                    continue
                head = pull.get("head") or {}
                head_repo = (head.get("repo") or {}).get("full_name")
                if head_repo != self.repo:
                    lines.append(
                        f"- #{number}: needs Micah's tap (it comes from another copy of the repository).")
                    continue
                sha = head.get("sha") or ""
                problem = self.check_problem(sha)
                if problem:
                    lines.append(f"- #{number}: waiting ({problem}).")
                    continue
                if not self.has_sign_off(number, sha):
                    lines.append(
                        f"- #{number}: waiting (no 'Ready to merge.' sign-off from the repository owner after the newest commit).")
                    continue
                if pull.get("mergeable") is not True or pull.get("mergeable_state") not in CLEAN_STATES:
                    lines.append(f"- #{number}: waiting (GitHub says: {pull.get('mergeable_state')}).")
                    continue
                files = self.changed_files(number)
                merge_token = None
                if any(name.startswith(CONTROL_PREFIX) for name in files):
                    if not self.merge_token:
                        lines.append(f"- #{number}: needs Micah's tap (it changes the control files).")
                        if not self.dry_run:
                            self.comment_once(number, NEEDS_TAP)
                        continue
                    merge_token = self.merge_token
                if self.dry_run:
                    lines.append(f"- #{number}: WOULD MERGE.")
                    continue
                result = self.call(
                    "PUT", f"/repos/{self.repo}/pulls/{number}/merge",
                    {"merge_method": "merge", "sha": sha}, token=merge_token)
            except urllib.error.HTTPError as error:
                lines.append(
                    f"- #{number}: not merged (GitHub said {error.code}); the next run tries again.")
                continue
            merged += 1
            lines.append(f"- #{number}: MERGED ({str(result.get('sha') or '')[:7]}).")
            try:
                self.call(
                    "POST", f"/repos/{self.repo}/issues/{number}/comments", {"body": UNDO_NOTE})
            except urllib.error.HTTPError as error:
                lines.append(f"  (couldn't post the undo note on #{number}: {error.code})")
        if merged:
            lines.extend(["", f"Merged {merged} pull request(s)."])
        self.report("\n".join(lines))
        return lines


def main():
    """Run the gate from the environment GitHub Actions provides."""
    repo = os.environ["GITHUB_REPOSITORY"]
    token = os.environ["GH_TOKEN"]
    owner = os.environ.get("GITHUB_REPOSITORY_OWNER") or repo.split("/")[0]
    dry_run = os.environ.get("DRY_RUN", "no").strip().lower() in ("yes", "y", "true", "1")
    Gate(
        repo=repo,
        token=token,
        owner=owner,
        api=os.environ.get("GITHUB_API_URL", "https://api.github.com"),
        dry_run=dry_run,
        merge_token=os.environ.get("MERGE_TOKEN"),
    ).run()


if __name__ == "__main__":
    main()
