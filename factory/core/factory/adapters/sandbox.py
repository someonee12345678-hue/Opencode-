"""Execution sandbox. Mock mode never runs generated code on the host."""

import resource
import subprocess
import sys


class Sandbox:
    def __init__(
        self,
        allow_host_exec: bool,
        max_seconds: int,
        max_memory_mb: int,
    ):
        self._allowed = allow_host_exec
        self._seconds = max_seconds
        self._memory_mb = max_memory_mb

    def run_checks(self, code: str) -> dict:
        """Deterministic proof checks. In mock mode, checks are static and
        cheap; with allow_host_exec the code runs under resource limits.
        """
        if not self._allowed:
            ok = (
                "def solved" in code
                and "return" in code
                and "raise" not in code
            )
            error = ""
            if not ok:
                raise_line = next(
                    (
                        line.strip()
                        for line in code.splitlines()
                        if "raise " in line
                    ),
                    "",
                )
                error = (
                    "static check: " + raise_line
                    if raise_line
                    else "static check: code raises or incomplete"
                )
            return {
                "ok": ok,
                "error": error,
            }

        limit = resource.getrlimit(resource.RLIMIT_AS)
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    code + "\nassert solved() is not None",
                ],
                capture_output=True,
                text=True,
                timeout=self._seconds,
                preexec_fn=self._limits,
            )
            ok = result.returncode == 0
            return {
                "ok": ok,
                "error": (
                    result.stderr.strip()[-400:]
                    if not ok
                    else ""
                ),
            }
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "error": "sandbox timeout",
            }
        finally:
            resource.setrlimit(resource.RLIMIT_AS, limit)

    def _limits(self):
        # Child process only.
        memory_limit = self._memory_mb * 1024 * 1024
        resource.setrlimit(
            resource.RLIMIT_AS,
            (memory_limit, memory_limit),
        )
        resource.setrlimit(
            resource.RLIMIT_CPU,
            (self._seconds, self._seconds),
        )
