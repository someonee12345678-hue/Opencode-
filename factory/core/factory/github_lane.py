"""GitHub lane: issues are the only intake, draft PRs are the only output.

Uses the gh CLI already authenticated for the repository owner.
"""

import json
import os
import subprocess


class GitHubLane:
    def __init__(
        self,
        repo,
        ledger,
        label="factory-job",
        token_env=None,
    ):
        self._repo = repo
        self._ledger = ledger
        self._label = label
        self._token_env = token_env
        self._seen_issue_numbers = set()

    def _environment(self):
        if self._token_env is None:
            return None
        token = os.environ.get(self._token_env, "")
        if not token:
            raise RuntimeError("GitHub lane waiting for token")
        env = os.environ.copy()
        env["GH_TOKEN"] = token
        return env

    def _record(self, job_id, state, detail=""):
        if self._ledger is not None:
            self._ledger.record(
                job_id,
                state,
                detail,
            )

    def fetch_jobs(self, limit=5):
        """Open labeled issues become idempotent jobs by issue number."""
        try:
            out = subprocess.run(
                [
                    "gh",
                    "issue",
                    "list",
                    "-R",
                    self._repo,
                    "--label",
                    self._label,
                    "--state",
                    "open",
                    "--limit",
                    str(limit),
                    "--json",
                    "number,title,body",
                ],
                capture_output=True,
                text=True,
                timeout=30,
                env=self._environment(),
            )
        except (OSError, subprocess.SubprocessError) as exc:
            self._record(
                "github",
                "error",
                "GitHub issue listing failed",
            )
            return []
        if out.returncode != 0:
            self._record(
                "github",
                "error",
                "GitHub issue listing failed",
            )
            return []

        try:
            issues = json.loads(out.stdout or "[]")
        except json.JSONDecodeError as exc:
            self._record(
                "github",
                "error",
                "invalid gh issue JSON: " + str(exc)[:90],
            )
            return []
        if not isinstance(issues, list):
            self._record(
                "github",
                "error",
                "invalid gh issue JSON: expected list",
            )
            return []

        jobs = []
        for issue in issues:
            if not isinstance(issue, dict):
                continue
            number = issue.get("number")
            if number is None:
                continue
            if number in self._seen_issue_numbers:
                continue
            self._seen_issue_numbers.add(number)
            jobs.append({
                "id": "issue-%d" % number,
                "text": (issue.get("body") or "")[:6000],
                "title": issue.get("title", ""),
                "number": number,
                "target": "generic",
                "origin": "github",
            })
        return jobs

    def open_draft_pr(
        self,
        job,
        result,
        head_branch,
    ):
        """Create a draft PR only when proof and rollback rules pass."""
        if not (
            result.get("proof", {}).get("ok")
            and result.get("rollback_plan")
        ):
            return None

        restore = result["rollback_plan"].get(
            "restore",
            "",
        )
        body = (
            "Proof: green (sandbox loop)\n"
            "Rollback plan: %s\n\n%s"
            % (
                restore,
                result.get("summary", ""),
            )
        )
        try:
            out = subprocess.run(
                [
                    "gh",
                    "pr",
                    "create",
                    "-R",
                    self._repo,
                    "--draft",
                    "--head",
                    head_branch,
                    "--title",
                    "Factory: "
                    + (job.get("title") or job["id"]),
                    "--body",
                    body,
                ],
                capture_output=True,
                text=True,
                timeout=30,
                env=self._environment(),
            )
        except (OSError, subprocess.SubprocessError) as exc:
            self._record(
                job["id"],
                "pr-failed",
                "GitHub draft creation failed",
            )
            return None
        ok = out.returncode == 0
        detail = "draft created" if ok else "GitHub draft creation failed"
        self._record(
            job["id"],
            "draft-pr" if ok else "pr-failed",
            detail,
        )
        return (out.stdout or "").strip() if ok else None
