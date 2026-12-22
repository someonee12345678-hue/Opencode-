"""Fail-closed platform selection and exact-commit hosted CI verification.

The fetch callback must read JSON from the authenticated GitHub API for the
configured repository. Proof of a repository commit is not proof of generated
code which has not been committed to that head.

Windows/macOS runtime verification is blocked: executing the candidate in the
local Linux sandbox does not establish its behavior on either target OS, and
the hosted static check does not execute it. Runtime equivalence requires an
OS-appropriate isolation boundary protecting the trusted verifier and runner
from the candidate; a GitHub-hosted job alone does not provide that boundary.
"""

import base64
import hashlib
import json
import os
import re
import secrets
import time
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener


WORKFLOW_PATH = ".github/workflows/factory-platform.yml"
SUPPORTED_OS = frozenset(("linux", "windows", "macos"))

# GitHub's dispatch inputs are not a confidential channel. The check is
# deliberately static: a hosted VM alone is not an isolation boundary between
# arbitrary candidate code and the runner's control plane.
MAX_CANDIDATE_BYTES = 16000


def requested_os(job):
    value = job.get("os", "linux")
    if not isinstance(value, str) or value not in SUPPORTED_OS:
        raise ValueError("unsupported job os")
    return value


def _digest(value):
    return hashlib.sha256(value).hexdigest()


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _request(token, path, deadline, body=None):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError()
    request = Request(
        "https://api.github.com/" + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
        },
        method="POST" if body is not None else "GET",
    )
    with build_opener(_NoRedirect()).open(request, timeout=min(remaining, 10)) as response:
        raw = response.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError("response too large")
    return json.loads(raw)


def dispatch_static_check(config, job_id, code, platform, deadline):
    """Dispatch an owner-approved static check; never execute candidate code.

    Required config: repo, head, workflow_blob, token_env, and explicit
    allow_public_payload=True. The token needs Actions write and Contents read.
    Dispatch uses the exact head as ref, not a mutable branch or tag. If the
    API rejects a SHA ref, this fails closed. The result is diagnostic only.
    """
    try:
        if not isinstance(config, dict):
            return {"static_ok": False, "reason": "hosted checks not configured"}
        repo = config.get("repo")
        head = config.get("head")
        blob = config.get("workflow_blob")
        token_env = config.get("token_env")
        if (
            not isinstance(repo, str)
            or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo)
            or not isinstance(head, str) or not re.fullmatch(r"[0-9a-f]{40}", head)
            or not isinstance(blob, str) or not re.fullmatch(r"[0-9a-f]{40}", blob)
            or not isinstance(token_env, str)
            or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", token_env)
            or config.get("allow_public_payload") is not True
            or platform not in ("windows", "macos")
            or not isinstance(job_id, str) or not job_id or len(job_id) > 512
            or not isinstance(code, str)
        ):
            return {"static_ok": False, "reason": "invalid hosted configuration or request"}
        token = os.environ.get(token_env)
        if not token:
            return {"static_ok": False, "reason": "hosted token not configured"}
        payload = code.encode("utf-8")
        if not payload or len(payload) > MAX_CANDIDATE_BYTES:
            return {"static_ok": False, "reason": "candidate too large or empty"}

        prefix = "repos/" + repo
        content = _request(token, "%s/contents/%s?ref=%s" % (
            prefix, WORKFLOW_PATH, head), deadline)
        if not isinstance(content, dict) or content.get("sha") != blob:
            return {"static_ok": False, "reason": "untrusted workflow"}
        job_hash = _digest(job_id.encode("utf-8"))
        payload_hash = _digest(payload)
        nonce = secrets.token_hex(16)
        title = "factory-%s-%s-%s" % (nonce, job_hash, payload_hash)
        response = _request(
            token, prefix + "/actions/workflows/factory-platform.yml/dispatches",
            deadline, {
                "ref": head,
                "return_run_details": True,
                "inputs": {
                    "platform": platform,
                    "job_hash": job_hash,
                    "payload_hash": payload_hash,
                    "nonce": nonce,
                    "candidate": base64.b64encode(payload).decode("ascii"),
                },
            },
        )
        run_id = response.get("workflow_run_id") if isinstance(response, dict) else None
        if type(run_id) is not int or run_id < 1:
            return {"static_ok": False, "reason": "dispatch did not return a run id"}
        while time.monotonic() < deadline:
            run = _request(token, "%s/actions/runs/%d" % (prefix, run_id), deadline)
            if not isinstance(run, dict) or (
                run.get("id") != run_id
                or run.get("head_sha") != head
                or (run.get("head_repository") or {}).get("full_name") != repo
                or run.get("path") != WORKFLOW_PATH
                or run.get("event") != "workflow_dispatch"
                or run.get("display_title") != title
                or type(run.get("run_attempt")) is not int
                or run["run_attempt"] != 1
            ):
                return {"static_ok": False, "reason": "untrusted hosted run"}
            if run.get("status") == "completed":
                if run.get("conclusion") != "success":
                    return {"static_ok": False, "reason": "hosted static check failed"}
                jobs = _request(token, "%s/actions/runs/%d/attempts/1/jobs?per_page=100"
                                % (prefix, run_id), deadline)
                if (
                    not isinstance(jobs, dict)
                    or type(jobs.get("total_count")) is not int
                    or jobs["total_count"] != 1
                    or not isinstance(jobs.get("jobs"), list)
                    or len(jobs["jobs"]) != 1
                ):
                    return {"static_ok": False, "reason": "ambiguous hosted jobs"}
                result = jobs["jobs"][0]
                if (
                    not isinstance(result, dict)
                    or result.get("name") != "Factory static " + platform
                    or result.get("run_id") != run_id
                    or result.get("status") != "completed"
                    or result.get("conclusion") != "success"
                    or not isinstance(result.get("labels"), list)
                    or platform + "-latest" not in result["labels"]
                ):
                    return {"static_ok": False, "reason": "untrusted hosted job"}
                return {"static_ok": True, "reason": "static check passed", "run_id": run_id}
            if run.get("status") not in ("queued", "in_progress", "waiting", "pending", "requested"):
                return {"static_ok": False, "reason": "invalid hosted run status"}
            time.sleep(min(2, max(0, deadline - time.monotonic())))
        return {"static_ok": False, "reason": "hosted check timed out"}
    except (OSError, URLError, TimeoutError, ValueError, TypeError, AttributeError, UnicodeError):
        return {"static_ok": False, "reason": "hosted API unavailable or invalid response"}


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
            and job.get("name") == "Factory static " + platform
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
