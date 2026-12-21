"""Local checks. Host execution requires Linux network isolation."""

import ctypes
import ctypes.util
import errno
import os
import shutil
import subprocess
import sys
import time

try:
    import resource
except ImportError:
    resource = None


class Sandbox:
    def __init__(
        self, allow_host_exec: bool, max_seconds: int, max_memory_mb: int,
        network_allowlist=None,
    ):
        self._allowed = allow_host_exec
        self._seconds = max_seconds
        self._memory_mb = max_memory_mb
        self._network_allowlist = network_allowlist

    def run_checks(self, code: str, checks=None, timeout=None) -> dict:
        """Run candidate and trusted argv checks, passing candidate on stdin."""
        checks = [] if checks is None else checks
        if not isinstance(checks, list) or any(
            not isinstance(cmd, list) or not cmd
            or any(not isinstance(arg, str) or not arg for arg in cmd)
            for cmd in checks
        ):
            return {"ok": False, "error": "invalid step checks"}
        if not self._allowed:
            if checks:
                return {"ok": False, "error": "step checks require host execution"}
            ok = "def solved" in code and "return" in code and "raise" not in code
            raise_line = next(
                (line.strip() for line in code.splitlines() if "raise " in line),
                "",
            )
            return {
                "ok": ok,
                "error": "" if ok else (
                    "static check: " + raise_line if raise_line
                    else "static check: code raises or incomplete"
                ),
            }

        # A nonempty allowlist cannot safely be implemented by a net namespace.
        if self._network_allowlist not in (None, []):
            return {"ok": False, "error": "network allowlists are unsupported"}
        if sys.platform != "linux" or resource is None:
            return {"ok": False, "error": "host network isolation unavailable"}
        unshare = shutil.which("unshare")
        seccomp = ctypes.util.find_library("seccomp")
        if not unshare or not seccomp:
            return {"ok": False, "error": "host network isolation unavailable"}

        seconds = min(self._seconds, timeout) if timeout is not None else self._seconds
        deadline = time.monotonic() + seconds
        commands = [[sys.executable, "-c", code + "\nassert solved() is not None"]]
        commands.extend(checks)
        for index, command in enumerate(commands):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return {"ok": False, "error": "sandbox timeout"}
            try:
                result = subprocess.run(
                    [
                        unshare, "--user", "--map-root-user", "--net", "--",
                        sys.executable, "-I", os.path.abspath(__file__),
                        str(self._seconds), str(self._memory_mb), seccomp,
                    ] + command,
                    input=code,
                    capture_output=True,
                    text=True,
                    timeout=remaining,
                    env={"PATH": os.environ.get("PATH", os.defpath)},
                )
            except subprocess.TimeoutExpired:
                return {"ok": False, "error": "sandbox timeout"}
            except (OSError, subprocess.SubprocessError):
                return {"ok": False, "error": "host network isolation unavailable"}
            if result.returncode:
                # Do not log arbitrary check output, which may contain secrets.
                return {
                    "ok": False,
                    "error": "candidate failed" if index == 0 else
                    "step check %d failed" % index,
                }
        return {"ok": True, "error": ""}

    def _limits_and_filter(self, library):
        memory_limit = self._memory_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))
        resource.setrlimit(resource.RLIMIT_CPU, (self._seconds, self._seconds))

        seccomp = ctypes.CDLL(library, use_errno=True)
        seccomp.seccomp_init.argtypes = [ctypes.c_uint32]
        seccomp.seccomp_init.restype = ctypes.c_void_p
        seccomp.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
        seccomp.seccomp_syscall_resolve_name.restype = ctypes.c_int
        seccomp.seccomp_rule_add.argtypes = [
            ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint,
        ]
        seccomp.seccomp_load.argtypes = [ctypes.c_void_p]
        seccomp.seccomp_release.argtypes = [ctypes.c_void_p]
        ctx = seccomp.seccomp_init(0x7fff0000)  # SCMP_ACT_ALLOW
        if not ctx:
            raise OSError("seccomp initialization failed")
        try:
            # Also block Unix socket access to host services and mechanisms
            # that could acquire or submit operations on another process's fd.
            for name in (
                b"socket", b"socketpair", b"socketcall", b"connect",
                b"sendto", b"sendmsg", b"sendmmsg", b"io_uring_setup",
                b"io_uring_enter", b"io_uring_register", b"pidfd_getfd",
                b"ptrace",
            ):
                number = seccomp.seccomp_syscall_resolve_name(name)
                if number >= 0 and seccomp.seccomp_rule_add(
                    ctx, 0x00050000 | errno.EPERM, number, 0,
                ) != 0:
                    raise OSError("seccomp rule failed")
            if seccomp.seccomp_load(ctx) != 0:
                raise OSError("seccomp load failed")
        finally:
            seccomp.seccomp_release(ctx)


if __name__ == "__main__":
    # This trusted helper starts inside the new namespace and installs limits
    # before exec. Avoid preexec_fn, which can deadlock in a threaded worker.
    try:
        seconds = int(sys.argv[1])
        memory = int(sys.argv[2])
        Sandbox(True, seconds, memory)._limits_and_filter(sys.argv[3])
        os.execvpe(sys.argv[4], sys.argv[4:], os.environ)
    except (OSError, ValueError, IndexError):
        sys.exit(125)
