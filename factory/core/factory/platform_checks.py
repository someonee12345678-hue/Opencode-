"""Dispatch isolated Windows/macOS checks and verify their exact run artifacts."""

import base64
import hashlib
import io
import json
import os
import re
import secrets
import time
import zipfile
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


WORKFLOW_PATH = ".github/workflows/factory-platform.yml"
RUNNER_PATH = "runner/factory-platform-check.py"
SUPPORTED_OS = frozenset(("linux", "windows", "macos"))
# Hosted lanes. `ubuntu` is chosen by the factory for Docker checks, never by
# a job (jobs may only ask for linux, windows or macos).
HOSTED_PLATFORMS = frozenset(("windows", "macos", "ubuntu"))
MAX_CANDIDATE_BYTES = 16000
MAX_PAYLOAD_BYTES = 36000
MAX_ARTIFACT_BYTES = 1024 * 1024
MAX_RESULT_BYTES = 16 * 1024


def requested_os(job):
    value = job.get("os", "linux")
    if not isinstance(value, str) or value not in SUPPORTED_OS:
        raise ValueError("unsupported job os")
    return value


def _digest(value):
    return hashlib.sha256(value).hexdigest()


def _json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate result key")
        result[key] = value
    return result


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
    return json.loads(raw) if raw else {}


def _download_artifact(token, path, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError()
    request = Request(
        "https://api.github.com/" + path,
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        response = build_opener(_NoRedirect()).open(request, timeout=min(remaining, 10))
    except HTTPError as exc:
        if exc.code not in (301, 302, 303, 307, 308):
            raise
        location = exc.headers.get("Location")
        parsed = urlsplit(location or "")
        hostname = (parsed.hostname or "").lower()
        if (
            parsed.scheme != "https" or not hostname or parsed.username or parsed.password
            or not (hostname.endswith(".blob.core.windows.net")
                    or hostname == "pipelines.actions.githubusercontent.com")
        ):
            raise ValueError("untrusted artifact redirect") from None
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError()
        response = build_opener(_NoRedirect()).open(
            Request(location), timeout=min(remaining, 10),
        )
    with response:
        raw = response.read(MAX_ARTIFACT_BYTES + 1)
    if len(raw) > MAX_ARTIFACT_BYTES:
        raise ValueError("artifact too large")
    return raw


def _artifact_result(raw):
    if not isinstance(raw, bytes) or len(raw) > MAX_ARTIFACT_BYTES:
        raise ValueError("invalid artifact archive")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        if (
            len(members) != 1
            or members[0].filename != "factory-platform-result.json"
            or members[0].file_size > MAX_RESULT_BYTES
            or members[0].compress_size > MAX_RESULT_BYTES
        ):
            raise ValueError("invalid artifact contents")
        with archive.open(members[0]) as handle:
            data = handle.read(MAX_RESULT_BYTES + 1)
    if len(data) > MAX_RESULT_BYTES:
        raise ValueError("artifact result too large")
    result = json.loads(data, object_pairs_hook=_json_object)
    if not isinstance(result, dict):
        raise ValueError("invalid artifact result")
    return result


def _payload(code, checks):
    if not isinstance(code, str) or not code.strip():
        raise ValueError("candidate must be nonempty")
    if len(code.encode("utf-8")) > MAX_CANDIDATE_BYTES:
        raise ValueError("candidate too large")
    if not isinstance(checks, list) or len(checks) > 32 or any(
        not isinstance(command, list) or not command or len(command) > 64
        or any(not isinstance(arg, str) or not arg or len(arg) > 2048 for arg in command)
        for command in checks
    ):
        raise ValueError("invalid step checks")
    raw = json.dumps(
        {"code": code, "checks": checks}, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")
    if len(raw) > MAX_PAYLOAD_BYTES:
        raise ValueError("hosted payload too large")
    return raw


def dispatch_platform_check(config, job_id, code, platform, checks, deadline):
    """Dispatch public source to a clean hosted VM, then verify its result artifact.

    The factory-side credential needs Actions write and Contents read. It is
    never passed to the workflow. The workflow itself has contents:read only.
    """
    try:
        if not isinstance(config, dict):
            return {"runtime_ok": False, "reason": "hosted checks not configured"}
        repo = config.get("repo")
        head = config.get("head")
        workflow_ref = config.get("workflow_ref")
        workflow_blob = config.get("workflow_blob")
        runner_blob = config.get("runner_blob")
        token_env = config.get("token_env")
        if (
            not isinstance(repo, str)
            or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo)
            or not isinstance(head, str) or not re.fullmatch(r"[0-9a-f]{40}", head)
            or not isinstance(workflow_ref, str)
            or not re.fullmatch(r"[A-Za-z0-9._/-]+", workflow_ref)
            or workflow_ref.startswith("/") or workflow_ref.endswith("/")
            or ".." in workflow_ref or "//" in workflow_ref
            or not isinstance(workflow_blob, str)
            or not re.fullmatch(r"[0-9a-f]{40}", workflow_blob)
            or not isinstance(runner_blob, str)
            or not re.fullmatch(r"[0-9a-f]{40}", runner_blob)
            or not isinstance(token_env, str)
            or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", token_env)
            or config.get("allow_public_payload") is not True
            or platform not in HOSTED_PLATFORMS
            or not isinstance(job_id, str) or not job_id or len(job_id) > 512
        ):
            return {"runtime_ok": False, "reason": "invalid hosted configuration or request"}
        token = os.environ.get(token_env)
        if not token:
            return {"runtime_ok": False, "reason": "hosted token not configured"}

        raw = _payload(code, checks)
        job_hash = _digest(job_id.encode("utf-8"))
        payload_hash = _digest(raw)
        nonce = secrets.token_hex(16)
        title = "factory-%s-%s-%s" % (nonce, job_hash, payload_hash)
        prefix = "repos/" + repo
        ref_response = _request(
            token, "%s/git/ref/heads/%s" % (prefix, quote(workflow_ref, safe="")),
            deadline,
        )
        dispatch_sha = (ref_response.get("object") or {}).get("sha")
        if not isinstance(dispatch_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", dispatch_sha):
            return {"runtime_ok": False, "reason": "untrusted workflow ref"}
        workflow = _request(
            token, "%s/contents/%s?ref=%s" % (
                prefix, quote(WORKFLOW_PATH), dispatch_sha,
            ), deadline,
        )
        runner = _request(
            token, "%s/contents/%s?ref=%s" % (prefix, quote(RUNNER_PATH), head), deadline,
        )
        if workflow.get("sha") != workflow_blob or runner.get("sha") != runner_blob:
            return {"runtime_ok": False, "reason": "untrusted hosted workflow"}

        _request(
            token, prefix + "/actions/workflows/factory-platform.yml/dispatches", deadline,
            {
                "ref": workflow_ref,
                "inputs": {
                    "platform": platform,
                    "commit_sha": head,
                    "job_hash": job_hash,
                    "payload_hash": payload_hash,
                    "nonce": nonce,
                    "payload": base64.b64encode(raw).decode("ascii"),
                },
            },
        )
        encoded_head = quote(dispatch_sha)
        run = None
        while time.monotonic() < deadline:
            runs = _request(
                token,
                "%s/actions/workflows/factory-platform.yml/runs?branch=%s&head_sha=%s"
                "&event=workflow_dispatch&per_page=100" % (
                    prefix, quote(workflow_ref, safe=""), encoded_head,
                ),
                deadline,
            )
            candidates = runs.get("workflow_runs") if isinstance(runs, dict) else None
            if not isinstance(candidates, list) or len(candidates) > 100:
                return {"runtime_ok": False, "reason": "invalid hosted runs response"}
            matches = [
                candidate for candidate in candidates
                if isinstance(candidate, dict)
                and candidate.get("display_title") == title
            ]
            if len(matches) > 1:
                return {"runtime_ok": False, "reason": "ambiguous hosted run"}
            if matches:
                run = matches[0]
                break
            time.sleep(min(2, max(0, deadline - time.monotonic())))
        if run is None:
            return {"runtime_ok": False, "reason": "hosted check timed out"}

        run_id = run.get("id")
        if (
            type(run_id) is not int or run_id < 1
            or run.get("head_sha") != dispatch_sha
            or run.get("head_branch") != workflow_ref
            or (run.get("head_repository") or {}).get("full_name") != repo
            or run.get("path") != WORKFLOW_PATH
            or run.get("event") != "workflow_dispatch"
            or run.get("display_title") != title
            or type(run.get("run_attempt")) is not int
            or run["run_attempt"] != 1
        ):
            return {"runtime_ok": False, "reason": "untrusted hosted run"}
        while run.get("status") in ("queued", "in_progress", "waiting", "pending", "requested"):
            if time.monotonic() >= deadline:
                return {"runtime_ok": False, "reason": "hosted check timed out"}
            time.sleep(min(2, max(0, deadline - time.monotonic())))
            run = _request(token, "%s/actions/runs/%d" % (prefix, run_id), deadline)
            if (
                not isinstance(run, dict) or run.get("id") != run_id
                or run.get("head_sha") != dispatch_sha
                or run.get("head_branch") != workflow_ref
                or run.get("path") != WORKFLOW_PATH
                or run.get("event") != "workflow_dispatch"
                or run.get("display_title") != title
                or run.get("run_attempt") != 1
            ):
                return {"runtime_ok": False, "reason": "untrusted hosted run"}
        if (
            run.get("status") != "completed"
            or run.get("conclusion") not in ("success", "failure")
        ):
            return {"runtime_ok": False, "reason": "hosted runtime check unavailable"}

        jobs = _request(
            token, "%s/actions/runs/%d/attempts/1/jobs?per_page=100" % (prefix, run_id),
            deadline,
        )
        hosted_jobs = jobs.get("jobs") if isinstance(jobs, dict) else None
        if (
            not isinstance(hosted_jobs, list) or len(hosted_jobs) != 1
            or jobs.get("total_count") != 1
        ):
            return {"runtime_ok": False, "reason": "ambiguous hosted jobs"}
        hosted_job = hosted_jobs[0]
        if (
            not isinstance(hosted_job, dict)
            or hosted_job.get("name") != "Factory " + platform
            or hosted_job.get("run_id") != run_id
            or hosted_job.get("status") != "completed"
            or hosted_job.get("conclusion") not in ("success", "failure")
            or platform + "-latest" not in hosted_job.get("labels", [])
            or hosted_job.get("conclusion") != run.get("conclusion")
        ):
            return {"runtime_ok": False, "reason": "untrusted hosted job"}

        artifacts = _request(
            token, "%s/actions/runs/%d/artifacts?per_page=100" % (prefix, run_id), deadline,
        )
        items = artifacts.get("artifacts") if isinstance(artifacts, dict) else None
        if (
            not isinstance(items, list) or len(items) > 100
            or artifacts.get("total_count") != len(items)
        ):
            return {"runtime_ok": False, "reason": "incomplete hosted artifacts"}
        expected_name = "factory-platform-" + nonce
        matches = [
            artifact for artifact in items
            if isinstance(artifact, dict) and artifact.get("name") == expected_name
        ]
        if len(matches) != 1:
            return {"runtime_ok": False, "reason": "missing or ambiguous result artifact"}
        artifact = matches[0]
        artifact_id = artifact.get("id")
        if (
            type(artifact_id) is not int or artifact_id < 1
            or artifact.get("expired") is not False
            or type(artifact.get("size_in_bytes")) is not int
            or artifact["size_in_bytes"] > MAX_ARTIFACT_BYTES
            or artifact.get("workflow_run", {}).get("id") != run_id
        ):
            return {"runtime_ok": False, "reason": "untrusted result artifact"}
        archive = _download_artifact(
            token, "%s/actions/artifacts/%d/zip" % (prefix, artifact_id), deadline,
        )
        result = _artifact_result(archive)
        expected = {
            "version": 1, "nonce": nonce, "job_hash": job_hash,
            "payload_hash": payload_hash, "commit_sha": head, "platform": platform,
        }
        if any(result.get(key) != value for key, value in expected.items()) or (
            type(result.get("candidate_ok")) is not bool
            or result.get("checks_count") != len(checks)
            or type(result.get("checks_ok")) is not bool
            or (platform == "ubuntu" and result.get("sandbox") != "docker")
        ):
            return {"runtime_ok": False, "reason": "invalid hosted result"}
        passed = result["candidate_ok"] and result["checks_ok"]
        if passed and run["conclusion"] == hosted_job["conclusion"] == "success":
            return {
                "runtime_ok": True, "reason": "runtime checks passed",
                "run_id": run_id, "artifact_id": artifact_id,
            }
        if not passed and run["conclusion"] == hosted_job["conclusion"] == "failure":
            reason = "hosted candidate failed" if not result["candidate_ok"] else (
                "hosted step check failed"
            )
            return {
                "runtime_ok": False, "check_failed": True, "reason": reason,
                "run_id": run_id, "artifact_id": artifact_id,
            }
        return {"runtime_ok": False, "reason": "hosted result does not match run"}
    except (
        OSError, HTTPError, URLError, TimeoutError, ValueError, TypeError,
        AttributeError, KeyError, UnicodeError, zipfile.BadZipFile,
    ):
        return {"runtime_ok": False, "reason": "hosted API unavailable or invalid response"}
