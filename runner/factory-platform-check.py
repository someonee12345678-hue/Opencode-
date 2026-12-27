import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time


_SHA = re.compile(r"[0-9a-f]{40}\Z")
_HEX = re.compile(r"[0-9a-f]{64}\Z")
_NONCE = re.compile(r"[0-9a-f]{32}\Z")
_CANDIDATE = (
    "import sys; exec(compile(sys.stdin.read(), '<candidate>', 'exec')); "
    "assert callable(globals().get('solved')) and solved() is not None"
)


_IMAGE = re.compile(
    r"(?:docker\.io|mirror\.gcr\.io)/library/python@sha256:"
    r"d1f53c761efb83cc3c238a8ee02e85384c7482f2b282fcbc817e5a38e3d55cd7\Z"
)


def _docker_wrap(argv, image):
    """Run one command inside the pinned image with no network and no host files.

    Inputs: the command (python is mapped to the image's python3) and the image.
    Outputs: the docker run command. Errors: none.
    """
    inner = list(argv)
    if re.fullmatch(r"python(?:3(?:\.\d+)?)?(?:\.exe)?", os.path.basename(inner[0]).lower()):
        inner[0] = "python3"
    return [
        "docker", "run", "--rm", "-i", "--network", "none", "--read-only",
        "--tmpfs", "/tmp:rw,size=256m", "--tmpfs", "/work:rw,exec,size=256m", "-w", "/work",
        "--memory", "1g", "--cpus", "2", "--pids-limit", "256", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges", "--user", "65534:65534",
        "-e", "HOME=/tmp", "-e", "PYTHONDONTWRITEBYTECODE=1", image, *inner,
    ]


def _environment():
    names = ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP") if os.name == "nt" else ("PATH",)
    return {name: os.environ[name] for name in names if name in os.environ}


def _command(argv):
    result = list(argv)
    executable = os.path.basename(result[0]).lower()
    if re.fullmatch(r"python(?:3(?:\.\d+)?)?(?:\.exe)?", executable):
        result[0] = sys.executable
    return result


def _read_event(path):
    with open(path, encoding="utf-8") as handle:
        event = json.load(handle)
    inputs = event.get("inputs")
    if not isinstance(inputs, dict):
        raise ValueError("invalid event")
    return inputs


def run(event_path):
    inputs = _read_event(event_path)
    platform = inputs.get("platform")
    nonce = inputs.get("nonce")
    job_hash = inputs.get("job_hash")
    payload_hash = inputs.get("payload_hash")
    commit_sha = inputs.get("commit_sha")
    encoded = inputs.get("payload")
    if (
        platform not in ("windows", "macos", "ubuntu")
        or not isinstance(nonce, str) or not _NONCE.fullmatch(nonce)
        or not isinstance(job_hash, str) or not _HEX.fullmatch(job_hash)
        or not isinstance(payload_hash, str) or not _HEX.fullmatch(payload_hash)
        or not isinstance(commit_sha, str) or not _SHA.fullmatch(commit_sha)
        or not isinstance(encoded, str) or len(encoded) > 50_000
    ):
        raise ValueError("invalid dispatch input")

    raw = base64.b64decode(encoded, validate=True)
    if hashlib.sha256(raw).hexdigest() != payload_hash or len(raw) > 36_000:
        raise ValueError("payload hash mismatch")
    payload = json.loads(raw)
    code = payload.get("code")
    checks = payload.get("checks")
    if (
        not isinstance(code, str) or not code.strip()
        or len(code.encode("utf-8")) > 16_000
        or not isinstance(checks, list) or len(checks) > 32
        or any(not isinstance(command, list) or not command
               or len(command) > 64
               or any(not isinstance(arg, str) or not arg or len(arg) > 2048
                      for arg in command)
               for command in checks)
    ):
        raise ValueError("invalid candidate or checks")

    deadline = time.monotonic() + 300
    environment = _environment()
    outcomes = []
    commands = [([sys.executable, "-I", "-c", _CANDIDATE], code)]
    commands.extend((_command(command), code) for command in checks)
    if platform == "ubuntu":
        # The Docker sandbox: every command runs in the pinned image, never on the runner.
        image = os.environ.get("FACTORY_DOCKER_IMAGE", "")
        if not _IMAGE.fullmatch(image):
            raise ValueError("pinned Docker image missing")
        commands = [(_docker_wrap(["python3", "-I", "-c", _CANDIDATE], image), code)]
        commands.extend((_docker_wrap(command, image), code) for command in checks)
    with tempfile.TemporaryDirectory(prefix="factory-platform-") as workdir:
        for argv, stdin in commands:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("platform checks timed out")
            try:
                result = subprocess.run(
                    argv, input=stdin, text=True, capture_output=True,
                    timeout=min(remaining, 60), env=environment, cwd=workdir,
                    check=False,
                )
            except (OSError, subprocess.SubprocessError):
                result = None
            outcomes.append(bool(result is not None and result.returncode == 0))

    success = all(outcomes)
    result_path = os.path.join(os.getcwd(), "factory-platform-result.json")
    result_data = {
        "version": 1,
        "nonce": nonce,
        "job_hash": job_hash,
        "payload_hash": payload_hash,
        "commit_sha": commit_sha,
        "platform": platform,
        "candidate_ok": outcomes[0],
        "checks_count": len(checks),
        "checks_ok": all(outcomes[1:]),
    }
    if platform == "ubuntu":
        result_data["sandbox"] = "docker"
    with open(result_path, "x", encoding="utf-8") as handle:
        json.dump(result_data, handle, sort_keys=True, separators=(",", ":"))
        handle.flush()
        os.fsync(handle.fileno())
    return 0 if success else 1


if __name__ == "__main__":
    try:
        raise SystemExit(run(sys.argv[1]))
    except (OSError, ValueError, TypeError, KeyError, UnicodeError, TimeoutError):
        raise SystemExit(2)
