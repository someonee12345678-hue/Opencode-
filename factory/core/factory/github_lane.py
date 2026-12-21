"""GitHub lane: issues are the only intake, draft PRs are the only output.

Uses the gh CLI already authenticated for the repository owner.
"""

import json
import subprocess

from .adapters.scrub_gate import ScrubGate


class GitHubLane:
    def __init__(
        self,
        repo,
        ledger,
        label="factory-job",
        scrub_gate=None,
    ):
        self._repo = repo
        self._ledger = ledger
        self._label = label
        self._scrub_gate = scrub_gate if scrub_gate is not None else ScrubGate()
        self._seen_issue_numbers = set()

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
            )
        except (OSError, subprocess.SubprocessError) as exc:
            self._record(
                "github",
                "error",
                str(exc)[:120],
            )
            return []
        if out.returncode != 0:
            self._record(
                "github",
                "error",
                (out.stderr or "")[:120],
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
        scrub_hits = self._scrub_gate.check_text(
            (job.get("title") or job["id"])
            + "\n"
            + result.get("summary", "")
            + "\n"
            + restore
        )
        if scrub_hits:
            self._record(
                job["id"],
                "scrub-refused",
                "personal data found: %s" % sorted(set(scrub_hits)),
            )
            return None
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
            )
        except (OSError, subprocess.SubprocessError) as exc:
            self._record(
                job["id"],
                "pr-failed",
                str(exc)[:120],
            )
            return None
        ok = out.returncode == 0
        detail = (out.stdout or out.stderr or "")[:120]
        self._record(
            job["id"],
            "draft-pr" if ok else "pr-failed",
            detail,
        )
        return (out.stdout or "").strip() if ok else None
