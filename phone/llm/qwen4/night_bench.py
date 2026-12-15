"""Overnight CPU benchmark supervisor for the Termux runner."""
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import socket
import subprocess
import tempfile
import time

import owner_mode as owner
import results_issue

HERE = Path(__file__).resolve().parent
API = "Termux:API is needed for battery and Wi-Fi readings"


def reading(command):
    result = subprocess.run([command], capture_output=True, text=True, timeout=5, check=True)
    return json.loads(result.stdout)


def unsafe(starting):
    try:
        battery = reading("termux-battery-status")
        plugged = battery["plugged"]
        if plugged == "UNPLUGGED":
            return "phone unplugged"
        if not isinstance(plugged, str) or not plugged.startswith("PLUGGED_"):
            return API
        temp = float(battery["temperature"])
        if not math.isfinite(temp):
            return API
        if (starting and temp >= 40) or temp > 42:
            return "battery too hot"
        if reading("termux-wifi-connectioninfo")["supplicant_state"] != "COMPLETED":
            return "Wi-Fi disconnected"
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return API


def peak_kib(directory):
    path = directory / "pid"
    if not path.exists():
        return 0
    pid = int(path.read_text())
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1])
    except FileNotFoundError:
        return 0
    raise ValueError("missing VmHWM")


def supervise(directory, stopped):
    process = subprocess.Popen(["bash", str(HERE / "bench.sh"), "coder"],
        env=dict(os.environ, QWEN4_MONITOR=str(directory)), start_new_session=True,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    peak = 0
    reason = None
    try:
        while process.poll() is None:
            peak = max(peak, peak_kib(directory))
            if peak > 8192 * 1024:
                reason = "server RSS exceeded 8192 MiB"
            else:
                reason = "runner stopped" if stopped() else unsafe(False)
            if reason:
                break
            time.sleep(1)
    except (OSError, ValueError):
        reason = "could not monitor server memory"
    finally:
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
    if reason:
        return False, f"stopped during coder benchmark because {reason}. Peak RSS {peak / 1024:.1f} MiB."
    result = directory / "result"
    if not result.exists():
        return False, "coder benchmark exited before reporting measurements."
    row = json.loads((Path(result.read_text()) / "results.json").read_text())["runs"][0]
    peak = max(peak, row.get("peak_rss_kib") or 0)
    passed = process.returncode == 0 and row["status"] == "ok" and 0 < peak <= 8192 * 1024
    detail = f"coder benchmark finished. Peak RSS {peak / 1024:.1f} MiB."
    if passed:
        detail += (f" Prompt {row['prompt_tok_s']:.2f} tokens/s."
                   f" Generation {row['generation_tok_s']:.2f} tokens/s.")
    return passed, detail


def wait_shared(state, paused):
    deadline = time.monotonic() + 20
    while owner.running(state / "shared.lease") and (state / "shared.paused").exists() != paused:
        if time.monotonic() >= deadline:
            raise TimeoutError
        time.sleep(0.25)


def night(date, log, gh, repo, stopped):
    state = owner.ROOT / ".qwen4-runtime"
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = state / "night.json"
    history = json.loads(path.read_text()) if path.exists() else {}

    def save():
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(history))
        tmp.replace(path)

    def publish():
        if history.get("pending"):
            results_issue.post(gh, repo, history["pending"])
            del history["pending"]
            save()

    publish()
    digest = hashlib.sha256()
    for name in ("bench.py", "bench.sh"):
        digest.update(hashlib.sha256((HERE / name).read_bytes()).digest())
    key = digest.hexdigest()
    lock = state / "owner.lease"
    if history.get("night") == date or key in history.get("passed", []) or owner.running(lock):
        return
    reason = unsafe(True)
    if reason:
        if reason == API:
            log(reason)
        return
    with owner.lease(lock):
        if not owner.running(state / "shared.lease"):
            try:
                with socket.create_connection((owner.LOOPBACK, owner.SHARED_PORT), timeout=1):
                    return  # An unmanaged server cannot be paused.
            except ConnectionRefusedError:
                pass
        pause = state / "owner.pause"
        pause.touch()
        try:
            wait_shared(state, True)
            reason = unsafe(True)
            if reason == API:
                log(reason)
            if stopped() or reason:
                return
            history["night"] = date
            save()
            try:
                with tempfile.TemporaryDirectory(dir=state) as directory:
                    passed, detail = supervise(Path(directory), stopped)
            except (OSError, ValueError, KeyError, IndexError, TypeError):
                passed, detail = False, "could not start or read the coder benchmark."
        finally:
            pause.unlink(missing_ok=True)
            wait_shared(state, False)
    if passed:
        history.setdefault("passed", []).append(key)
    history["pending"] = f"Phone {'PASS' if passed else 'FAIL'} — {detail}"
    save()
    log(history["pending"])
    publish()
