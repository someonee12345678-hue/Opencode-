"""Run a small Aider job against an isolated, allowlisted snapshot.

``run_code(payload, config, check)`` accepts ``repo``, ``prompt`` and ``files``
in the payload. Config contains ``repos`` (alias -> local checkout), absolute
``work_root`` and ``aider`` paths, ``model`` (openai/...), and ``api_base``,
a loopback URL. ``timeout`` (seconds, at most 3600), ``poll_interval``
(at most 5 seconds), ``memory_mb`` (256..4096), and ``api_key_env`` (the
name of an environment variable holding the local endpoint's key) are optional.
The private work_root must already exist, be owned by this user and mode 0700.
check() must return True only when charging, Wi-Fi and the time window are met.

Returns {ok, patch} or raises CodeJobError with a generic message. The patch
is relative to HEAD, not the source checkout's uncommitted changes. Callers must
only allow public, non-sensitive files and review the patch before applying it.
This is not an OS sandbox: the Aider executable, its dependencies, local model,
and host account must be trusted. Thread environment limits and CPU affinity
bound cooperative libraries, not arbitrary threads or the external model server.
"""

import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit


_MAX_FILE = 1024 * 1024
_MAX_TOTAL = 4 * _MAX_FILE
_MAX_RESULT = 24000
_MAX_FILES = 32


class _Failure(Exception):
    pass


class CodeJobError(Exception):
    """A job failed or was stopped; details are intentionally private."""


def _number(value, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _Failure()
    if not low <= value <= high:
        raise _Failure()
    return value


def _safe_file(name):
    if not isinstance(name, str) or not name or len(name.encode()) > 1024:
        return False
    parts = name.split("/")
    if any(not p or p in (".", "..") or p.startswith(".") for p in parts):
        return False
    if any("\\" in p or any(ord(c) < 32 or ord(c) == 127 for c in p) for p in parts):
        return False
    if any(p.lower() in ("agents", "agents.md", "claude.md") for p in parts):
        return False
    if any(any(word in p.lower() for word in ("secret", "token", "auth")) for p in parts):
        return False
    return str(PurePosixPath(name)) == name


def _conditions(check, deadline):
    result = []
    done = threading.Event()

    def call():
        try:
            result.append(check())
        except Exception:
            pass
        finally:
            done.set()

    threading.Thread(target=call, daemon=True).start()
    if not done.wait(max(0, min(30, deadline - time.monotonic()))):
        return False
    return bool(result and result[0] is True)


_LIMIT_EXEC = """
import os, resource, sys
memory, file_size, cpu = map(int, sys.argv[1:4])
resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
resource.setrlimit(resource.RLIMIT_FSIZE, (file_size, file_size))
resource.setrlimit(resource.RLIMIT_CPU, (cpu + 1, cpu + 2))
resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
if hasattr(os, "sched_getaffinity") and hasattr(os, "sched_setaffinity"):
    try:
        os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:4])
    except OSError:
        pass
os.execve(sys.argv[4], sys.argv[4:], os.environ)
"""


def _git(env, cwd, *args, timeout=30):
    command = [env["_GIT"], "-c", "core.hooksPath=/dev/null",
               "-c", "core.fsmonitor=false", "-c", "core.attributesFile=/dev/null",
               "-c", "protocol.file.allow=never", *args]
    timeout = min(timeout, env["_DEADLINE"] - time.monotonic())
    if timeout <= 0:
        raise _Failure()
    child_env = {k: v for k, v in env.items() if not k.startswith("_")}
    result = subprocess.run(command, cwd=cwd, env=child_env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            timeout=timeout, check=True)
    return result.stdout


def _stop_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def run_code(payload, config, check):
    """Run one job; return a bounded patch or a generic failure."""
    process = None
    try:
        if not isinstance(payload, dict) or not isinstance(config, dict) or not callable(check):
            raise _Failure()
        alias, prompt, files = payload.get("repo"), payload.get("prompt"), payload.get("files")
        repos = config.get("repos")
        if not isinstance(alias, str) or not isinstance(repos, dict) or alias not in repos:
            raise _Failure()
        if (not isinstance(prompt, str) or not prompt.strip() or
                len(prompt.encode()) > 16000 or prompt.lstrip().startswith("/")):
            raise _Failure()
        if (not isinstance(files, list) or not 1 <= len(files) <= _MAX_FILES or
                not all(_safe_file(f) for f in files) or len(set(files)) != len(files)):
            raise _Failure()
        timeout = _number(config.get("timeout", 600), 1, 3600)
        interval = _number(config.get("poll_interval", 2), 0.1, 5)
        memory = _number(config.get("memory_mb", 2048), 256, 4096)
        root = Path(config["work_root"])
        root_stat = root.stat()
        if (not root.is_absolute() or root.is_symlink() or not root.is_dir() or
                root_stat.st_uid != os.getuid() or stat.S_IMODE(root_stat.st_mode) != 0o700):
            raise _Failure()
        repo = Path(repos[alias])
        aider = Path(config["aider"])
        if not repo.is_absolute() or not repo.is_dir() or not aider.is_absolute() or not aider.is_file():
            raise _Failure()
        model = config["model"]
        if not isinstance(model, str) or not re.fullmatch(r"openai/[A-Za-z0-9._-]{1,100}", model):
            raise _Failure()
        base = config.get("api_base")
        if not isinstance(base, str):
            raise _Failure()
        url = urlsplit(base)
        if (url.scheme not in ("http", "https") or
                url.hostname != "localhost" or
                url.username is not None or url.password is not None or
                url.query or url.fragment):
            raise _Failure()
        _ = url.port
        key_name = config.get("api_key_env")
        if key_name is not None and (
            not isinstance(key_name, str) or
            not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}", key_name) or
            not os.environ.get(key_name)
        ):
            raise _Failure()
        git = shutil.which("git")
        if not git:
            raise _Failure()
        deadline = time.monotonic() + timeout
        if not _conditions(check, deadline):
            raise _Failure()

        with tempfile.TemporaryDirectory(prefix="code-job-", dir=root) as temp:
            home = Path(temp) / "home"
            home.mkdir(mode=0o700)
            seed = Path(temp) / "seed"
            work = Path(temp) / "work"
            seed.mkdir(mode=0o700)
            env = {
                "_GIT": git, "_DEADLINE": deadline,
                "PATH": os.pathsep.join((str(Path(git).parent), str(aider.parent), os.defpath)),
                "HOME": str(home),
                "XDG_CONFIG_HOME": str(home), "XDG_CACHE_HOME": str(home),
                "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_TERMINAL_PROMPT": "0", "GIT_NO_REPLACE_OBJECTS": "1",
                "GIT_AUTHOR_NAME": "Code Job", "GIT_AUTHOR_EMAIL": "code-job@localhost",
                "GIT_COMMITTER_NAME": "Code Job", "GIT_COMMITTER_EMAIL": "code-job@localhost",
                "OMP_NUM_THREADS": "4", "OPENBLAS_NUM_THREADS": "4",
                "MKL_NUM_THREADS": "4", "NUMEXPR_NUM_THREADS": "4",
                "VECLIB_MAXIMUM_THREADS": "4", "PYTHONNOUSERSITE": "1",
                "OPENAI_API_BASE": base,
            }
            if key_name is not None:
                env["OPENAI_API_KEY"] = os.environ[key_name]
            _git(env, seed, "init", "--quiet", "--template=")
            total = 0
            existing = []
            for name in files:
                entry = _git(env, repo, "ls-tree", "-z", "HEAD", "--", ":(literal)" + name)
                if not entry:
                    continue
                expected = name.encode()
                records = entry.split(b"\0")
                if len(records) != 2 or records[1] or b"\t" not in records[0]:
                    raise _Failure()
                meta, path = records[0].split(b"\t", 1)
                fields = meta.split()
                if (path != expected or len(fields) != 3 or fields[0] not in (b"100644", b"100755")
                        or fields[1] != b"blob" or not re.fullmatch(b"[0-9a-f]{40,64}", fields[2])):
                    raise _Failure()
                oid = fields[2].decode("ascii")
                size = int(_git(env, repo, "cat-file", "-s", oid))
                total += size
                if size > _MAX_FILE or total > _MAX_TOTAL:
                    raise _Failure()
                data = _git(env, repo, "cat-file", "blob", oid)
                if len(data) != size:
                    raise _Failure()
                target = seed / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                target.chmod(0o755 if fields[0] == b"100755" else 0o644)
                existing.append(name)
            if existing:
                _git(env, seed, "add", "--", *existing)
            _git(env, seed, "commit", "--quiet", "--allow-empty", "-m", "Isolated snapshot")
            _git(env, seed, "worktree", "add", "--quiet", "--detach", str(work), "HEAD")
            for name in files:
                (work / name).parent.mkdir(parents=True, exist_ok=True)
            git_file = (work / ".git").read_bytes()
            git_config = (seed / ".git" / "config").read_bytes()
            original_head = _git(env, work, "rev-parse", "--verify", "HEAD")
            message = Path(temp) / "message"
            message.write_text(prompt, encoding="utf-8")
            message.chmod(0o600)
            if time.monotonic() >= deadline or not _conditions(check, deadline):
                raise _Failure()
            args = [sys.executable, "-I", "-c", _LIMIT_EXEC,
                    str(int(memory * 1024 * 1024)), str(_MAX_TOTAL), str(int(timeout)),
                    str(aider), "--config", os.devnull, "--model", model, "--yes",
                    "--no-auto-commits", "--no-dirty-commits", "--no-auto-lint",
                    "--no-auto-test", "--no-suggest-shell-commands", "--no-check-update",
                    "--no-gitignore", "--no-analytics", "--map-tokens", "0",
                    "--chat-history-file", os.devnull, "--input-history-file", os.devnull,
                    "--message-file", str(message),
                    "--", *files]
            try:
                process = subprocess.Popen(
                    args, cwd=work, env={k: v for k, v in env.items() if not k.startswith("_")},
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                while process.poll() is None:
                    if time.monotonic() >= deadline or not _conditions(check, deadline):
                        raise _Failure()
                    time.sleep(min(interval, max(0, deadline - time.monotonic())))
                code = process.returncode
            finally:
                if process is not None:
                    _stop_group(process)
                    process = None
            if code != 0 or time.monotonic() >= deadline or not _conditions(check, deadline):
                raise _Failure()
            if ((work / ".git").is_symlink() or (work / ".git").read_bytes() != git_file or
                    (seed / ".git" / "config").is_symlink() or
                    (seed / ".git" / "config").read_bytes() != git_config):
                raise _Failure()
            if _git(env, work, "rev-parse", "--verify", "HEAD") != original_head:
                raise _Failure()
            allowed_dirs = {str(parent) for name in files for parent in PurePosixPath(name).parents
                            if str(parent) != "."}
            total = 0
            for directory, dirs, names in os.walk(work, followlinks=False):
                if time.monotonic() >= deadline:
                    raise _Failure()
                relative = Path(directory).relative_to(work)
                for name in dirs:
                    path = Path(directory) / name
                    if path.is_symlink() or (relative / name).as_posix() not in allowed_dirs:
                        raise _Failure()
                for name in names:
                    path = Path(directory) / name
                    relative_name = (relative / name).as_posix()
                    if relative_name == ".git":
                        continue
                    if relative_name not in files or path.is_symlink() or not path.is_file():
                        raise _Failure()
                    info = path.stat()
                    total += info.st_size
                    if info.st_nlink != 1 or info.st_size > _MAX_FILE or total > _MAX_TOTAL:
                        raise _Failure()
            # Inspect both staged and unstaged changes, including ignored and untracked files.
            status = _git(env, work, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignored")
            for entry in status.split(b"\0"):
                if not entry:
                    continue
                if len(entry) < 4 or entry[3:].decode("utf-8") not in files or entry[:2] == b"!!":
                    raise _Failure()
            _git(env, work, "add", "-A", "--", ".")
            patch = _git(env, work, "diff", "--cached", "--binary", "--no-ext-diff",
                         "--no-textconv", "--no-renames", "HEAD", "--")
            if len(patch) > _MAX_RESULT:
                raise _Failure()
            result = {"ok": True, "patch": patch.decode("utf-8")}
            if len(json.dumps(result, ensure_ascii=True).encode("utf-8")) > _MAX_RESULT:
                raise _Failure()
            return result
    except (Exception, KeyboardInterrupt):
        raise CodeJobError("Code job failed or was stopped.") from None
