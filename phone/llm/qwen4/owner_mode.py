"""Local Qwen4 switches. Keep the owner terminal open until the session ends."""
import argparse
from contextlib import contextmanager
import ctypes
from datetime import datetime, timezone
import getpass
import hmac
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time

from owner_assets import installed

BUILD = "b13016"
ROOT = Path.home() / "llm-qwen4"
LOOPBACK = socket.inet_ntoa(bytes((127, 0, 0, 1)))
OWNER_PORT = 8087
SHARED_PORT = 8080
IDLE_SECONDS = 3600
POLICY = Path(__file__).with_name("models.json")


def normal_quants():
    normal = json.loads(POLICY.read_text(encoding="utf-8"))["normal"]
    if normal["access"] != "all":
        raise ValueError("The normal model must be explicitly available to shared callers.")
    return normal["quants"]


def model_path(root, quant):
    if quant not in normal_quants():
        raise ValueError("Unrecognized normal quant.")
    name = f"Qwen4-35B-A3B-{quant}"
    return root / "models" / quant / f"{name}-00001-of-00002.gguf"


def runtime(root):
    if os.name == "nt":
        exe = next((root / BUILD / "CPU").rglob("llama-server.exe"), None)
    else:
        exe = root / f"phone-llm-{BUILD}" / "bin" / "llama-server"
    if exe is None or not exe.is_file():
        raise ValueError("Install the current Qwen4 CPU runtime first.")
    env = {key: value for key, value in os.environ.items()
           if not key.upper().startswith("LLAMA_ARG_") and key.upper() not in
           {"LLAMA_API_KEY", "HF_TOKEN", "GGML_BACKEND_PATH"}}
    if os.name != "nt":
        env.update(LD_LIBRARY_PATH=str(exe.parent.parent / "lib"), GGML_HEXAGON_NDEV="0")
    return exe, env


def server_command(exe, model, host, port):
    return [str(exe), "-m", str(model), "--host", host, "--port", str(port),
            "--device", "none", "-ngl", "0", "-t", "4", "-tb", "4", "-c", "256",
            "-np", "1", "-b", "128", "-ub", "128", "--fit", "off",
            "--load-mode", "mmap", "--lazy-mode", "on", "--no-warmup", "--no-ui"]


def available_ram():
    if os.name == "nt":
        # MEMORYSTATUSEX starts with two DWORDs followed by seven DWORDLONGs.
        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                        ("total", ctypes.c_uint64), ("available", ctypes.c_uint64),
                        ("remaining", ctypes.c_uint64 * 5)]

        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return status.available
    else:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
    return 0


def needs_pause(root, quant, adapter, scale, available):
    try:
        report = json.loads((root / "owner-bench.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True
    peaks = [row["peak_rss_kib"] for row in report.get("runs", [])
             if row.get("quant") == quant and row.get("adapter") == adapter
             and row.get("scale") == scale and row.get("status") == "ok"
             and row.get("peak_rss_kib")]
    return not peaks or available < max(peaks) * 1024 + 1_000_000_000


@contextmanager
def lease(path):
    with path.open("a+b") as file:
        if os.name == "nt":
            import msvcrt
            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def running(path):
    try:
        with lease(path):
            return False
    except OSError:
        return True


def stop_process(process):
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def start_process(command, env):
    return subprocess.Popen(command, env=env, cwd=Path(command[0]).parent,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)


def shared(root, state, model):
    exe, env = runtime(root)
    command = server_command(exe, model, LOOPBACK, SHARED_PORT)
    process = None
    try:
        while not (state / "shared.stop").exists():
            if (state / "owner.pause").exists() and running(state / "owner.lease"):
                stop_process(process)
                process = None
                (state / "shared.paused").touch()
            else:
                if process is None:
                    process = start_process(command, env)
                if process.poll() is not None:
                    raise ValueError("The shared Qwen4 server exited.")
                (state / "shared.paused").unlink(missing_ok=True)
            time.sleep(0.25)
    finally:
        stop_process(process)
        (state / "shared.paused").unlink(missing_ok=True)


class Activity:
    def __init__(self):
        self.last = time.monotonic()
        self.active = 0
        self.lock = threading.Lock()

    @contextmanager
    def request(self):
        with self.lock:
            self.active += 1
        try:
            yield
        finally:
            with self.lock:
                self.active -= 1
                self.last = time.monotonic()

    def expired(self):
        with self.lock:
            return self.active == 0 and time.monotonic() - self.last >= IDLE_SECONDS


def owner_proxy(port, password, upstream, key, activity):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # Never persist request paths, prompts or credentials.

        def do_GET(self):
            self.forward()

        def do_POST(self):
            self.forward()

        def forward(self):
            presented = self.headers.get("Authorization", "").encode()
            if not hmac.compare_digest(presented, password):
                self.send_error(401)
                return
            if (self.command, self.path) not in {
                ("GET", "/health"), ("GET", "/v1/models"),
                ("POST", "/v1/chat/completions"), ("POST", "/v1/completions"),
            }:
                self.send_error(404)
                return
            with activity.request():
                self.relay()

        def relay(self):
            self.connection.settimeout(120)
            connection = http.client.HTTPConnection(LOOPBACK, upstream, timeout=900)
            sent = False
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 <= length <= 4 * 1024 * 1024 or self.headers.get("Transfer-Encoding"):
                    self.send_error(413)
                    return
                body = self.rfile.read(length) if length else None
                if body is not None:
                    # The owner endpoint always uses its configured adapter scale.
                    data = json.loads(body)
                    if not isinstance(data, dict):
                        raise ValueError
                    data.pop("lora", None)
                    body = json.dumps(data).encode()
                connection.request(self.command, self.path, body,
                                   {"Authorization": f"Bearer {key}",
                                    "Content-Type": "application/json"})
                with connection.getresponse() as response:
                    self.send_response(response.status)
                    self.send_header("Content-Type", response.getheader("Content-Type", "application/json"))
                    self.end_headers()
                    sent = True
                    while block := response.read1(8192):
                        self.wfile.write(block)
            except (ValueError, OSError, http.client.HTTPException):
                if not sent:
                    self.send_error(502)
            finally:
                connection.close()

    return ThreadingHTTPServer((LOOPBACK, port), Handler)


def free_port():
    with socket.socket() as sock:
        sock.bind((LOOPBACK, 0))
        return sock.getsockname()[1]


def readiness(port, process, timeout=240, cancel=lambda: False):
    deadline = time.monotonic() + timeout
    while process.poll() is None and time.monotonic() < deadline and not cancel():
        connection = http.client.HTTPConnection(LOOPBACK, port, timeout=1)
        try:
            connection.request("GET", "/health")
            with connection.getresponse() as response:
                if response.status == 200:
                    return True
        except (OSError, http.client.HTTPException):
            pass
        finally:
            connection.close()
        time.sleep(0.25)
    return False


def owner(root, state, model, quant, full_model):
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise ValueError("Turn on owner mode from an interactive local terminal.")
    asset, name, scale = installed(root, full_model)
    exe, env = runtime(root)
    password = getpass.getpass("Choose a private session passphrase (at least 16 characters): ")
    if len(password) < 16 or not password.isascii() or not password.isprintable():
        raise ValueError("Use at least 16 printable ASCII characters.")
    delimited = f"Bearer {password}".encode()
    del password
    if full_model:
        model = asset
    process = None
    stop = state / "owner.stop"
    pause = state / "owner.pause"
    status = state / "owner.json"
    try:
        if needs_pause(root, quant, name, scale, available_ram()):
            if not running(state / "shared.lease"):
                try:
                    with socket.create_connection((LOOPBACK, SHARED_PORT), timeout=1):
                        raise ValueError("Stop the existing shared server and start it with the managed switch.")
                except OSError:
                    pass
            pause.touch()
            deadline = time.monotonic() + 20
            while running(state / "shared.lease") and not (state / "shared.paused").exists():
                if stop.exists():
                    return
                if time.monotonic() >= deadline:
                    raise ValueError("The managed shared server did not pause.")
                time.sleep(0.25)
        port = free_port()
        activity = Activity()
        with tempfile.TemporaryDirectory(dir=state) as scratch:
            key = secrets.token_urlsafe(32)
            credential = Path(scratch) / "session.key"
            credential.write_text(key + "\n", encoding="ascii")
            command = server_command(exe, model, LOOPBACK, port)
            command += ["--api-key-file", str(credential)]
            if not full_model:
                command += ["--lora-scaled", f"{asset}:{scale}"]
            with owner_proxy(OWNER_PORT, delimited, port, key, activity) as proxy:
                process = start_process(command, env)
                try:
                    if not readiness(port, process, cancel=stop.exists):
                        if stop.exists():
                            return
                        raise ValueError("Owner model did not become ready. Run the compatibility bench.")
                    credential.unlink()
                    status.write_text(json.dumps({
                        "port": OWNER_PORT, "adapter": name, "scale": None if full_model else scale,
                        "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    }), encoding="utf-8")
                    print(f"Owner mode ready on port {OWNER_PORT}. Keep this terminal open.", flush=True)
                    proxy.timeout = 0.5
                    # Startup time does not count as idle time.
                    activity.last = time.monotonic()
                    while not stop.exists() and not activity.expired() and process.poll() is None:
                        proxy.handle_request()
                finally:
                    stop_process(process)
    finally:
        status.unlink(missing_ok=True)
        pause.unlink(missing_ok=True)
        deadline = time.monotonic() + 20
        while (state / "shared.paused").exists() and running(state / "shared.lease"):
            if time.monotonic() >= deadline:
                raise ValueError("The managed shared server did not resume.")
            time.sleep(0.25)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("on", "off", "status"))
    parser.add_argument("--shared", action="store_true")
    parser.add_argument("--full-model", action="store_true")
    parser.add_argument("--quant", choices=normal_quants(), default="UD-IQ2_XXS")
    args = parser.parse_args()
    if args.full_model and (args.shared or args.action != "on"):
        parser.error("--full-model applies only to owner on.")
    os.umask(0o077)
    state = ROOT / ".qwen4-runtime"
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    role = "shared" if args.shared else "owner"
    lock = state / f"{role}.lease"
    stop = state / f"{role}.stop"
    if args.action == "status":
        if not running(lock):
            print(f"{role} off")
        elif role == "owner":
            status = state / "owner.json"
            try:
                print("owner on " + status.read_text(encoding="utf-8"))
            except FileNotFoundError:
                print("owner starting")
        else:
            print("shared paused" if (state / "shared.paused").exists() else f"shared on port {SHARED_PORT}")
        return
    if args.action == "off":
        if running(lock):
            stop.touch()
            deadline = time.monotonic() + 30
            while running(lock) and time.monotonic() < deadline:
                time.sleep(0.25)
            if running(lock):
                raise ValueError(f"{role} is still stopping.")
        print(f"{role} off")
        return
    with lease(lock):
        stop.unlink(missing_ok=True)
        model = model_path(ROOT, args.quant)
        if not args.full_model and (not model.is_file() or not model.with_name(
                model.name.replace("00001-of", "00002-of")).is_file()):
            raise ValueError("The selected normal GGUF needs both installed shards.")
        if args.shared:
            shared(ROOT, state, model)
        else:
            owner(ROOT, state, model, args.quant, args.full_model)


def handle_shutdown(_signum, _frame):
    raise KeyboardInterrupt


if __name__ == "__main__":
    for name in ("SIGHUP", "SIGTERM"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), handle_shutdown)
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError) as error:
        sys.exit(str(error))
