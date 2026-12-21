"""Fail-closed platform selection and exact-commit hosted CI verification.

The fetch callback must read JSON from the authenticated GitHub API for the
configured repository. Proof of a repository commit is not proof of generated
code which has not been committed to that head.
"""

import re
from urllib.parse import quote


WORKFLOW_PATH = ".github/workflows/factory-platform.yml"
SUPPORTED_OS = frozenset(("linux", "windows", "macos"))


def requested_os(job):
    value = job.get("os", "linux")
    if not isinstance(value, str) or value not in SUPPORTED_OS:
        raise ValueError("unsupported job os")
    return value


def verify_hosted_result(fetch, repo, head, platform, workflow_blob):
    """Return (ok, reason), using a separately trusted workflow Git blob ID.

    Run and job data must come from GitHub, not from a submitted job. Only the
    newest run for this exact head counts; incomplete or ambiguous data fails.
    """
    if (
        not isinstance(repo, str)
        or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo)
        or not isinstance(head, str)
        or not re.fullmatch(r"[0-9a-f]{40}", head)
        or not isinstance(workflow_blob, str)
        or not re.fullmatch(r"[0-9a-f]{40}", workflow_blob)
        or platform not in ("windows", "macos")
    ):
        return False, "invalid-request"

    prefix = "repos/" + repo
    try:
        content = fetch(
            "%s/contents/%s?ref=%s" % (prefix, WORKFLOW_PATH, head)
        )
        if not isinstance(content, dict) or content.get("sha") != workflow_blob:
            return False, "untrusted-workflow"
        runs = fetch(
            "%s/actions/workflows/%s/runs?head_sha=%s&per_page=100"
            % (prefix, quote("factory-platform.yml"), head)
        )
        if (
            not isinstance(runs, dict)
            or not isinstance(runs.get("workflow_runs"), list)
            or type(runs.get("total_count")) is not int
            or runs["total_count"] != len(runs["workflow_runs"])
            or not runs["workflow_runs"]
            or runs["total_count"] > 100
        ):
            return False, "missing-or-incomplete-runs"
        candidates = runs["workflow_runs"]
        if any(not isinstance(run, dict) or type(run.get("id")) is not int
               for run in candidates):
            return False, "invalid-run"
        run = max(candidates, key=lambda item: item["id"])
        if (
            run.get("head_sha") != head
            or run.get("path") != WORKFLOW_PATH
            or (run.get("head_repository") or {}).get("full_name") != repo
            or run.get("event") not in ("push", "workflow_dispatch")
            or run.get("status") != "completed"
            or type(run.get("run_attempt")) is not int
            or run["run_attempt"] < 1
        ):
            return False, "untrusted-or-incomplete-run"
        jobs = fetch(
            "%s/actions/runs/%s/attempts/%s/jobs?per_page=100"
            % (prefix, run["id"], run["run_attempt"])
        )
        if (
            not isinstance(jobs, dict)
            or not isinstance(jobs.get("jobs"), list)
            or type(jobs.get("total_count")) is not int
            or jobs["total_count"] != len(jobs["jobs"])
            or jobs["total_count"] > 100
        ):
            return False, "missing-or-incomplete-jobs"
        matches = [
            job for job in jobs["jobs"]
            if isinstance(job, dict)
            and job.get("name") == "Factory platform " + platform
        ]
        if len(matches) != 1:
            return False, "missing-or-ambiguous-job"
        job = matches[0]
        if (
            job.get("run_id") != run["id"]
            or job.get("status") != "completed"
            or job.get("conclusion") != "success"
            or platform + "-latest" not in job.get("labels", [])
        ):
            return False, "platform-check-not-green"
        return True, "green"
    except (OSError, RuntimeError, TypeError, ValueError, AttributeError):
        return False, "github-unavailable"
