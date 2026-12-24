#!/usr/bin/env python3
"""Auto-merge gate: merge open pull requests that pass every hard rule.

The gate only reads GitHub's records and merges. It never checks out or runs
pull request code. It reads the repository from GITHUB_REPOSITORY, so the same
file works in more than one repository.

Inputs (environment):
    GITHUB_REPOSITORY       owner/name of the repository to work on
    GITHUB_REPOSITORY_OWNER owner account allowed to sign off
    GH_TOKEN / GITHUB_TOKEN the workflow's own token
    MERGE_TOKEN             optional token with the workflows permission
    GITHUB_API_URL          defaults to https://api.github.com
    DRY_RUN                 yes/y/true/1 only reports
    GITHUB_STEP_SUMMARY     optional file for the run page summary
"""

import datetime
import json
import os
import time
import urllib.error
import urllib.request

API_DEFAULT = "https://api.github.com"
HOLD_LABELS = {"hold", "do-not-merge", "do not merge"}
WAKE_BRANCH = "chatgpt/wake"
WAKE_TITLE = "ChatGPT wake: do not merge"
CLAUDE_MARKER = "Generated with [Claude Code]"
SIGNOFF = "Ready to merge."
CONTROL_PREFIX = ".github/workflows/"
CONTROL_COMMENT = "Needs Micah's tap: it changes the control files."
MERGE_COMMENT = "Merged by the auto-merge gate. Undo: open this pull request and tap Revert."
FAILED_CONCLUSIONS = {
    "failure",
    "cancelled",
    "timed_out",
    "action_required",
    "startup_failure",
    "stale",
}
FAILED_STATUSES = {"failure", "error"}
PER_PAGE = 100


def parse_time(value):
    """Return an aware datetime for a GitHub timestamp, or None."""
    if not value:
        return None
    try:
        return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


class Gate:
    """One run of the auto-merge gate against one repository."""

    def __init__(
        self,
        repo,
        token,
        owner=None,
        api=API_DEFAULT,
        dry_run=False,
        merge_token=None,
        summary_path=None,
        sleep=None,
    ):
        self.repo = repo
        self.token = token
        self.owner = owner or repo.split("/", 1)[0]
        self.api = api.rstrip("/")
        self.dry_run = dry_run
        self.merge_token = merge_token or None
        self.summary_path = summary_path
        self.sleep = sleep or time.sleep

    def call(self, method, path, body=None, missing_ok=False, token=None):
        """Send one GitHub REST request and return decoded JSON (None on an allowed 404)."""
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            self.api + path,
            data=data,
            method=method,
            headers={
                "Authorization": "Bearer " + (token or self.token),
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "auto-merge-gate",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read()
        except urllib.error.HTTPError as error:
            if missing_ok and error.code == 404:
                return None
            raise
        return json.loads(raw) if raw else {}

    def report(self, text):
        """Print text and add it to the run's summary page."""
        print(text)
        if self.summary_path:
            with open(self.summary_path, "a", encoding="utf-8") as handle:
                handle.write(text + "\n")

    def paged(self, path):
        """Read every page of a list endpoint."""
        separator = "&" if "?" in path else "?"
        results = []
        page = 1
        while True:
            batch = self.call(
                "GET", f"{path}{separator}per_page={PER_PAGE}&page={page}"
            )
            if not isinstance(batch, list):
                batch = []
            results.extend(batch)
            if len(batch) < PER_PAGE:
                return results
            page += 1

    def stop_reason(self):
        """Return why everything must stop (STOP issue or STOP file), or None."""
        for issue in self.paged(f"/repos/{self.repo}/issues?state=open"):
            if "pull_request" in issue:
                continue
            if issue.get("title", "").strip().upper().startswith("STOP"):
                return f"open issue #{issue['number']} is titled STOP"
        stop_file = self.call(
            "GET", f"/repos/{self.repo}/contents/STOP?ref=main", missing_ok=True
        )
        if stop_file is not None:
            return "a STOP file is on main"
        return None

    def check_problem(self, sha):
        """Return why checks on sha are not all finished and green, or None."""
        runs = []
        page = 1
        while True:
            data = self.call(
                "GET",
                f"/repos/{self.repo}/commits/{sha}/check-runs"
                f"?per_page={PER_PAGE}&page={page}",
            )
            batch = (data or {}).get("check_runs", [])
            runs.extend(batch)
            if len(batch) < PER_PAGE:
                break
            page += 1
        newest_runs = {}
        for run in runs:
            name = run.get("name", "")
            current = newest_runs.get(name)
            if current is None or run.get("id", 0) >= current.get("id", 0):
                newest_runs[name] = run
        for name, run in newest_runs.items():
            if run.get("status") != "completed":
                return f"check '{name}' is still running"
            conclusion = run.get("conclusion")
            if conclusion in FAILED_CONCLUSIONS:
                return f"check '{name}' is {conclusion}"

        statuses = self.paged(f"/repos/{self.repo}/commits/{sha}/statuses")
        newest_statuses = {}
        for status in statuses:
            context = status.get("context", "")
            current = newest_statuses.get(context)
            if current is None:
                newest_statuses[context] = status
            elif (status.get("created_at") or "") > (
                current.get("created_at") or ""
            ):
                newest_statuses[context] = status
        for context, status in newest_statuses.items():
            state = status.get("state")
            if state == "pending":
                return f"status '{context}' is pending"
            if state in FAILED_STATUSES:
                return f"status '{context}' is {state}"
        return None

    def fresh(self, number):
        """Read one pull request, waiting briefly while GitHub decides mergeability."""
        pull = {}
        for _ in range(6):
            pull = self.call("GET", f"/repos/{self.repo}/pulls/{number}")
            if pull.get("mergeable") is not None:
                break
            self.sleep(5)
        return pull

    def has_signoff(self, number, sha):
        """True when the owner signed off after the newest commit."""
        commit = self.call("GET", f"/repos/{self.repo}/commits/{sha}")
        details = (commit or {}).get("commit") or {}
        committed = parse_time(
            (details.get("committer") or {}).get("date")
            or (details.get("author") or {}).get("date")
        )
        if committed is None:
            return False
        for comment in self.paged(f"/repos/{self.repo}/issues/{number}/comments"):
            login = ((comment.get("user") or {}).get("login") or "").lower()
            body = comment.get("body") or ""
            created = parse_time(comment.get("created_at"))
            if (
                login == self.owner.lower()
                and SIGNOFF in body
                and created is not None
                and created > committed
            ):
                return True
        return False

    def changed_files(self, number):
        """Return the names of every file changed by a pull request."""
        return [
            item.get("filename", "")
            for item in self.paged(f"/repos/{self.repo}/pulls/{number}/files")
        ]

    def comment(self, number, body):
        """Post one comment on a pull request or issue."""
        return self.call(
            "POST", f"/repos/{self.repo}/issues/{number}/comments", {"body": body}
        )

    def has_control_comment(self, number):
        """True when the control-files note has already been posted."""
        for comment in self.paged(f"/repos/{self.repo}/issues/{number}/comments"):
            if CONTROL_COMMENT in (comment.get("body") or ""):
                return True
        return False

    def run(self):
        """Check every open pull request into main and merge the ones that pass."""
        lines = [
            "## Auto-merge gate"
            + (" (dry run: nothing merged)" if self.dry_run else ""),
            "",
        ]
        reason = self.stop_reason()
        if reason:
            lines.append(f"Stopped: {reason}. Nothing was merged.")
            self.report("\n".join(lines))
            return lines

        pulls = self.paged(f"/repos/{self.repo}/pulls?state=open&base=main")
        if not pulls:
            lines.append("No open pull requests.")

        for item in pulls:
            number = item["number"]
            labels = {
                (label.get("name") or "").lower()
                for label in item.get("labels", [])
            }
            if item.get("draft"):
                lines.append(f"- #{number}: waiting (draft).")
                continue
            held = labels & HOLD_LABELS
            if held:
                lines.append(f"- #{number}: held ({sorted(held)[0]} label).")
                continue

            try:
                pull = self.fresh(number)
                if pull.get("state") != "open":
                    continue

                if ((pull.get("head") or {}).get("ref") == WAKE_BRANCH
                        or pull.get("title") == WAKE_TITLE
                        or any((label.get("name") or "").lower() == "chatgpt-wake"
                               for label in pull.get("labels", []))):
                    lines.append(f"- #{number}: held (ChatGPT wake).")
                    continue

                head_repo = ((pull.get("head") or {}).get("repo") or {}).get(
                    "full_name"
                )
                if head_repo != self.repo:
                    lines.append(
                        f"- #{number}: skipped (it comes from another repository)."
                    )
                    continue

                if CLAUDE_MARKER in (pull.get("body") or ""):
                    lines.append(f"- #{number}: skipped (written by Claude Code).")
                    continue

                files = self.changed_files(number)
                control = any(
                    name.startswith(CONTROL_PREFIX) for name in files
                )
                if control and not self.merge_token:
                    if self.dry_run:
                        lines.append(
                            f"- #{number}: WOULD SKIP "
                            "(control files need MERGE_TOKEN)."
                        )
                    else:
                        if not self.has_control_comment(number):
                            self.comment(number, CONTROL_COMMENT)
                        lines.append(
                            f"- #{number}: skipped "
                            "(control files need MERGE_TOKEN)."
                        )
                    continue

                sha = pull["head"]["sha"]
                problem = self.check_problem(sha)
                if problem:
                    lines.append(f"- #{number}: waiting ({problem}).")
                    continue

                if (
                    pull.get("mergeable") is not True
                    or pull.get("mergeable_state") != "clean"
                ):
                    lines.append(
                        f"- #{number}: waiting "
                        f"(GitHub says: {pull.get('mergeable_state')})."
                    )
                    continue

                if not self.has_signoff(number, sha):
                    lines.append(
                        f"- #{number}: waiting "
                        "(no owner sign-off after the newest commit)."
                    )
                    continue

                if self.dry_run:
                    lines.append(f"- #{number}: WOULD MERGE.")
                    continue

                merge_token = self.merge_token if control else None
                result = self.call(
                    "PUT",
                    f"/repos/{self.repo}/pulls/{number}/merge",
                    {"merge_method": "merge", "sha": sha},
                    token=merge_token,
                )
                lines.append(
                    f"- #{number}: MERGED "
                    f"({str((result or {}).get('sha', ''))[:7]})."
                )
                self.comment(number, MERGE_COMMENT)
            except urllib.error.HTTPError as error:
                lines.append(
                    f"- #{number}: not merged (GitHub said {error.code}); "
                    "the next run tries again."
                )
                continue

        self.report("\n".join(lines))
        return lines


def main():
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        raise SystemExit("GITHUB_REPOSITORY is not set")
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("No GitHub token in GH_TOKEN or GITHUB_TOKEN")

    dry_run = os.environ.get("DRY_RUN", "no").strip().lower() in (
        "yes",
        "y",
        "true",
        "1",
    )
    gate = Gate(
        repo=repo,
        token=token,
        owner=os.environ.get("GITHUB_REPOSITORY_OWNER") or repo.split("/", 1)[0],
        api=os.environ.get("GITHUB_API_URL", API_DEFAULT),
        dry_run=dry_run,
        merge_token=os.environ.get("MERGE_TOKEN"),
        summary_path=os.environ.get("GITHUB_STEP_SUMMARY"),
    )
    gate.run()


if __name__ == "__main__":
    main()
