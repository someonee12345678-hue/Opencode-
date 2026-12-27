"""Local checks. Host execution requires Linux network isolation."""

import ctypes
import ctypes.util
import errno
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

if __package__:
    from . import egress_proxy
else:
    egress_proxy = None
try:
    import resource
except ImportError:
    resource = None


class Sandbox:
    def __init__(
        self, allow_host_exec: bool, max_seconds: int, max_memory_mb: int,
        network_allowlist=None, docker_image=None,
    ):
        self._allowed = allow_host_exec
        self._seconds = max_seconds
        self._memory_mb = max_memory_mb
        self._network_allowlist = network_allowlist
        self._docker_image = docker_image

    def docker_ready(self):
        """True when local Docker can run the pinned image, else (False, reason)."""
        if not self._pinned_image(self._docker_image):
            return False, "docker image not pinned"
        if sys.platform not in ("linux", "android") or not shutil.which("docker"):
            return False, "docker daemon unavailable"
        try:
            self._docker(["info", "--format", "{{.ServerVersion}}"], 5)
        except (OSError, subprocess.SubprocessError):
            return False, "docker daemon unavailable"
        return True, ""

    def run_checks(self, code: str, checks=None, timeout=None) -> dict:
        """Run candidate and trusted argv checks, passing candidate on stdin."""
        checks = [] if checks is None else checks
        if not isinstance(checks, list) or any(
            not isinstance(cmd, list) or not cmd
            or any(not isinstance(arg, str) or not arg for arg in cmd)
            for cmd in checks
        ):
            return {"ok": False, "error": "invalid step checks"}
        if (
            self._pinned_image(self._docker_image)
            and sys.platform in ("linux", "android")
            and shutil.which("docker")
        ):
            ready, _reason = self.docker_ready()
            if not ready:
                return {"ok": False, "error": "Docker network isolation unavailable"}
            if self._network_allowlist not in (None, []):
                return self._run_docker_checks(code, checks, timeout)
            return self._run_docker_checks_plain(code, checks, timeout)
        if self._network_allowlist not in (None, []):
            if not self._allowed:
                return {"ok": False, "error": "network allowlist requires isolated execution"}
            return self._run_docker_checks(code, checks, timeout)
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

    @staticmethod
    def _pinned_image(value):
        if not isinstance(value, str) or not re.fullmatch(
            r"[A-Za-z0-9._:/-]+@sha256:[0-9a-f]{64}", value
        ):
            return False
        return True

    @staticmethod
    def _docker(args, timeout, input_text=None):
        result = subprocess.run(
            ["docker"] + args,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=timeout,
            env={"PATH": os.environ.get("PATH", os.defpath)},
            check=False,
        )
        if result.returncode:
            raise OSError("Docker isolation setup failed")
        return result.stdout.strip()

    def _run_docker_checks_plain(self, code, checks, timeout):
        """Run candidate checks in the pinned image with no network."""
        if sys.platform not in ("linux", "android"):
            return {"ok": False, "error": "Docker network isolation unavailable"}
        seconds = min(self._seconds, timeout) if timeout is not None else self._seconds
        if seconds <= 0:
            return {"ok": False, "error": "sandbox timeout"}
        deadline = time.monotonic() + seconds
        commands = [
            [sys.executable, "-I", "-c",
             "import sys; exec(compile(sys.stdin.read(), '<candidate>', 'exec')); "
             "assert callable(globals().get('solved')) and solved() is not None"]
        ] + list(checks)
        for index, command in enumerate(commands):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return {"ok": False, "error": "sandbox timeout"}
            command = list(command)
            if command[0] == sys.executable or os.path.basename(command[0]).lower().startswith("python"):
                command[0] = "python3"
            docker_args = [
                "run", "--rm", "--interactive", "--network", "none",
                "--read-only", "--cap-drop", "ALL", "--security-opt",
                "no-new-privileges:true", "--pids-limit", "32", "--cpus", "1",
                "--memory", "%dm" % max(64, self._memory_mb),
                "--user", "65534:65534",
                "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m",
                "--env", "PYTHONDONTWRITEBYTECODE=1",
                "--entrypoint", command[0], self._docker_image,
            ] + command[1:]
            try:
                self._docker(docker_args, remaining, code)
            except subprocess.TimeoutExpired:
                return {"ok": False, "error": "sandbox timeout"}
            except (OSError, subprocess.SubprocessError):
                return {
                    "ok": False,
                    "error": "candidate failed" if index == 0
                    else "step check %d failed" % index,
                }
        return {"ok": True, "error": ""}

    def _run_docker_checks(self, code, checks, timeout):
        if egress_proxy is None:
            return {"ok": False, "error": "Docker network isolation unavailable"}
        try:
            allowlist = egress_proxy.validate_allowlist(self._network_allowlist)
        except ValueError:
            return {"ok": False, "error": "invalid network allowlist"}
        if sys.platform not in ("linux", "android"):
            return {"ok": False, "error": "Docker network isolation unavailable"}
        if not shutil.which("docker") or not self._pinned_image(self._docker_image):
            return {"ok": False, "error": "Docker network isolation unavailable"}
        seconds = min(self._seconds, timeout) if timeout is not None else self._seconds
        if seconds <= 0:
            return {"ok": False, "error": "sandbox timeout"}
        deadline = time.monotonic() + seconds
        suffix = uuid.uuid4().hex
        internal = "factory-in-" + suffix
        external = "factory-out-" + suffix
        proxy = "factory-proxy-" + suffix
        created = []
        try:
            self._docker(["info", "--format", "{{.ServerVersion}}"], 5)
            with tempfile.TemporaryDirectory(prefix="factory-proxy-") as directory:
                proxy_path = os.path.abspath(egress_proxy.__file__)
                allowlist_path = os.path.join(directory, "allowlist.json")
                with open(allowlist_path, "w", encoding="utf-8") as handle:
                    import json
                    json.dump(sorted(allowlist), handle)
                os.chmod(allowlist_path, 0o444)
                self._docker([
                    "network", "create", "--internal", "--driver", "bridge",
                    "--opt", "com.docker.network.bridge.gateway_mode_ipv4=isolated",
                    internal,
                ], 10)
                created.append(internal)
                self._docker(["network", "create", external], 10)
                created.append(external)
                mount_proxy = "type=bind,src=%s,dst=/proxy.py,readonly" % proxy_path
                mount_allowlist = "type=bind,src=%s,dst=/allowlist.json,readonly" % allowlist_path
                self._docker([
                    "run", "--detach", "--name", proxy, "--network", external,
                    "--read-only", "--cap-drop", "ALL", "--security-opt",
                    "no-new-privileges:true", "--pids-limit", "32",
                    "--memory", "128m", "--user", "65534:65534",
                    "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m",
                    "--mount", mount_proxy, "--mount", mount_allowlist,
                    "--entrypoint", "python", self._docker_image,
                    "-I", "/egress_proxy.py", "/allowlist.json",
                ], 15)
                created.append(proxy)
                self._docker(["network", "connect", "--alias", "egress", internal, proxy], 10)
                self._docker([
                    "exec", proxy, "python", "-I", "-c",
                    "import socket,time; end=time.monotonic()+5\n"
                    "while time.monotonic()<end:\n"
                    " try: socket.create_connection(('127.0.0.1',3128),.2).close(); break\n"
                    " except OSError: time.sleep(.05)\n"
                    "else: raise SystemExit(1)",
                ], 6)

                commands = [
                    [sys.executable, "-I", "-c",
                     "import sys; exec(compile(sys.stdin.read(), '<candidate>', 'exec')); "
                     "assert callable(globals().get('solved')) and solved() is not None"]
                ] + checks
                for index, command in enumerate(commands):
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return {"ok": False, "error": "sandbox timeout"}
                    name = "factory-check-" + suffix + "-" + str(index)
                    command = list(command)
                    if command[0] == sys.executable or os.path.basename(command[0]) in (
                        "python", "python3",
                    ):
                        command[0] = "python"
                    docker_args = [
                        "run", "--rm", "--interactive", "--name", name, "--network", internal,
                        "--read-only", "--cap-drop", "ALL", "--security-opt",
                        "no-new-privileges:true", "--pids-limit", "32",
                        "--memory", "%dm" % max(64, self._memory_mb),
                        "--cpus", "1", "--user", "65534:65534",
                        "--dns", "127.0.0.1",
                        "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m",
                        "--env", "HTTP_PROXY=http://egress:3128",
                        "--env", "HTTPS_PROXY=http://egress:3128",
                        "--env", "ALL_PROXY=http://egress:3128",
                        "--env", "http_proxy=http://egress:3128",
                        "--env", "https_proxy=http://egress:3128",
                        "--env", "all_proxy=http://egress:3128",
                        "--env", "NO_PROXY=",
                        "--env", "no_proxy=",
                        "--entrypoint", command[0], self._docker_image,
                    ] + command[1:]
                    try:
                        self._docker(docker_args, remaining, code)
                    except subprocess.TimeoutExpired:
                        self._docker(["rm", "-f", name], 5)
                        return {"ok": False, "error": "sandbox timeout"}
                    except (OSError, subprocess.SubprocessError):
                        return {
                            "ok": False,
                            "error": "candidate failed" if index == 0
                            else "step check %d failed" % index,
                        }
            return {"ok": True, "error": ""}
        except (OSError, ValueError, subprocess.SubprocessError):
            return {"ok": False, "error": "Docker network isolation unavailable"}
        finally:
            if created:
                if proxy in created:
                    try:
                        self._docker(["rm", "-f", proxy], 5)
                    except (OSError, subprocess.SubprocessError):
                        pass
                if external in created:
                    try:
                        self._docker(["network", "rm", external], 5)
                    except (OSError, subprocess.SubprocessError):
                        pass
                if internal in created:
                    try:
                        self._docker(["network", "rm", internal], 5)
                    except (OSError, subprocess.SubprocessError):
                        pass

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
