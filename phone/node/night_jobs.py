"""Scheduled, single-worker phone node for the private issue bridge."""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, time as wall_time, timezone
from uuid import UUID

from panel.envelope import validate
from phone.node.bridge import BridgeConflict
from phone.node.heartbeat import battery_safe, collect_telemetry, sign_heartbeat


class ResultConflict(RuntimeError):
    """A locally saved result disagrees with the verified remote result."""


def _write(path, value):
    temporary = path.with_suffix(".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _read(path, default):
    try:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return default


def in_window(now, start, end):
    start, end = wall_time.fromisoformat(start), wall_time.fromisoformat(end)
    current = now.time().replace(tzinfo=None)
    if start == end:
        raise ValueError("night window must not span the entire day")
    return start <= current < end if start < end else current >= start or current < end


def _private_state(config):
    state = Path(config["state_dir"]).expanduser().absolute()
    if state.resolve() != state:
        raise ValueError("state directory must not use symlinks")
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    if (state.is_symlink() or state.stat().st_mode & 0o077
            or state.stat().st_uid != os.getuid()
            or state.resolve().is_relative_to(Path(__file__).resolve().parents[2])):
        raise ValueError("state directory must be private and outside the repository")
    return state


def load_environment(config, *, required=False):
    """Load only named runtime credentials from a private file outside the checkout."""
    filename = config.get("environment_file")
    if filename is None and not required:
        return
    if not isinstance(filename, str) or not filename:
        raise ValueError("private environment file required")
    path = Path(filename).expanduser().absolute()
    if path.resolve() != path or path.is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("invalid environment file")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, encoding="utf-8") as handle:
        info = os.fstat(handle.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_mode & 0o077 or info.st_size > 65536):
            raise ValueError("environment file must be private")
        values = json.load(handle)
    if not isinstance(values, dict):
        raise ValueError("invalid environment file")
    names = [config["heartbeat_key_env"], config["bridge"]["token_env"]]
    model_key = config.get("coding", {}).get("api_key_env")
    if model_key is not None:
        names.append(model_key)
    for name in names:
        if (not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name)
                or not isinstance(values.get(name), str) or not values[name]):
            raise ValueError("missing environment value")
    if len(set(names)) != len(names):
        raise ValueError("environment variable names must be distinct")
    for name in names:
        os.environ[name] = values[name]


def run_scrape(url, sites, state, check, timeout=120):
    """Supervise a separate scraper process so even a slow server cannot hang the worker."""
    if type(timeout) not in (int, float) or not 1 <= timeout <= 300:
        raise ValueError("invalid scrape timeout")
    request = json.dumps({"url": url, "sites": sites}, allow_nan=False).encode()
    if len(request) > 65536 or not check():
        raise ValueError("scrape not eligible")
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryFile(dir=state) as source, tempfile.TemporaryFile(dir=state) as output:
        source.write(request)
        source.seek(0)
        process = subprocess.Popen(
            [sys.executable, "-m", "phone.node.scrape_unit"], cwd=root,
            env={"PATH": os.defpath, "HOME": str(state)}, stdin=source, stdout=output,
            stderr=subprocess.DEVNULL, start_new_session=True,
        )
        deadline = time.monotonic() + timeout
        try:
            while True:
                if not check() or time.monotonic() >= deadline:
                    raise TimeoutError("scrape stopped")
                try:
                    status = process.wait(timeout=min(5, max(0.01, deadline - time.monotonic())))
                    break
                except subprocess.TimeoutExpired:
                    pass
            if status != 0 or not check():
                raise ValueError("scrape failed")
            output.seek(0)
            data = output.read(48001)
            if len(data) > 48000:
                raise ValueError("scrape result too large")
            result = json.loads(data)
            if not isinstance(result, dict):
                raise ValueError("invalid scrape result")
            return result
        finally:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            process.wait()


class NightWorker:
    def __init__(self, config, bridge, *, telemetry=collect_telemetry,
                 clock=lambda: datetime.now().astimezone(), code=None, scrape=None,
                 signer=None, safety=battery_safe):
        self.config = config
        self.bridge = bridge
        self.telemetry = telemetry
        self.clock = clock
        self.code = code
        self.scrape = scrape
        self.signer = signer
        self.safety = safety
        self.state = _private_state(config)
        self.last_error = None
        self.current_job = None
        self.queue_depth = 0
        self._state_lock = threading.Lock()
        self._heartbeat_lock = threading.Lock()
        self.stop_event = threading.Event()

    def eligible(self):
        if self.stop_event.is_set() or (Path.home() / "STOP-phone-runner").exists():
            return False
        readings = self.telemetry()
        return (readings.get("charging") is True and readings.get("wifi") is True and self.safety()
                and in_window(self.clock(), self.config["night_start"], self.config["night_end"]))

    def heartbeat(self):
        with self._heartbeat_lock:
            path = self.state / "heartbeat.json"
            with self._state_lock:
                state = _read(path, {"sequence": 0, "progress_version": 0})
                snapshot = state.get("pending")
                if snapshot is None:
                    snapshot = {
                        "node_id": "phone", "model_id": self.config.get("model_id"),
                        "tier": None, "queue_depth": self.queue_depth,
                        "current_job": self.current_job, "power": None, "disk": None,
                        "ram": None, "last_error": self.last_error, "allowance_state": None,
                        "sequence": state["sequence"] + 1,
                        "progress_version": state["progress_version"],
                    }
                    snapshot.update(self.telemetry())
                    if self.signer is None:
                        raise ValueError("heartbeat signer is required")
                    snapshot["signature"] = self.signer(snapshot)
                    state["sequence"] = snapshot["sequence"]
                    state["pending"] = snapshot
                    _write(path, state)
            self.bridge.heartbeat(snapshot)
            with self._state_lock:
                state = _read(path, {})
                if state.get("pending") == snapshot:
                    del state["pending"]
                    _write(path, state)

    def _advance(self):
        with self._state_lock:
            path = self.state / "heartbeat.json"
            state = _read(path, {"sequence": 0, "progress_version": 0})
            state["progress_version"] += 1
            _write(path, state)

    def _execute(self, job):
        if job["kind"] == "code":
            if self.code is None:
                from phone.node.coding import run_code
                self.code = run_code
            return self.code(job["payload"], self.config["coding"], self.eligible)
        if job["kind"] == "scrape":
            if self.scrape is None:
                return run_scrape(job["payload"]["url"], self.config["sites"], self.state,
                                  self.eligible, self.config.get("scrape_timeout", 120))
            return self.scrape(job["payload"]["url"], sites=self.config["sites"], check=self.eligible)
        raise ValueError("unsupported job")

    def _publish_saved(self, path, record):
        if record.get("conflict"):
            raise ResultConflict("saved result conflicts with remote result")
        try:
            remote = self.bridge.result(record["issue"])
        except BridgeConflict:
            record["conflict"] = True
            _write(path, record)
            raise ResultConflict("remote result is conflicting") from None
        if remote is not None:
            if (json.dumps(remote, sort_keys=True, separators=(",", ":"), allow_nan=False)
                    != json.dumps(record["result"], sort_keys=True, separators=(",", ":"), allow_nan=False)):
                record["conflict"] = True
                _write(path, record)
                raise ResultConflict("saved result conflicts with remote result")
        else:
            self.bridge.publish_result(record["issue"], record["result"])
        record["published"] = True
        _write(path, record)
        return record["result"]

    def replay_results(self):
        for path in sorted(self.state.glob("*.json")):
            try:
                UUID(path.stem)
            except ValueError:
                continue
            try:
                record = _read(path, None)
                if record and record.get("status") == "finished" and not record.get("published"):
                    self._publish_saved(path, record)
            except ResultConflict:
                self.last_error = "result_conflict"
            except Exception:
                self.last_error = "result_replay_failed"

    def process(self, issue, job):
        validate(job)
        if job["kind"] not in ("code", "scrape") or job["target"] not in ("phone", "any"):
            raise ValueError("unsupported job")
        if job["payload_ref"] is not None:
            raise ValueError("local references are not supported over the bridge")
        digest = hashlib.sha256(json.dumps(job, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        path = self.state / (job["idempotency_key"] + ".json")
        record = _read(path, None)
        if record and (record["digest"] != digest or record["issue"] != issue):
            raise ValueError("conflicting job")
        if record and record["status"] == "finished":
            return self._publish_saved(path, record)
        result = self.bridge.result(issue)
        if result is not None:
            return result
        if record and record["status"] == "running":
            record["status"] = "finished"
            record["result"] = {"status": "uncertain", "error": "job_interrupted"}
            _write(path, record)
        if record and record["status"] == "finished":
            return self._publish_saved(path, record)
        if not self.eligible():
            return None
        deadline = job["deadline"]
        if deadline and datetime.fromisoformat(deadline.replace("Z", "+00:00")) <= datetime.now(timezone.utc):
            result = {"status": "failed", "error": "deadline_expired", "retry_safe": True}
        else:
            record = {"digest": digest, "issue": issue, "status": "running"}
            _write(path, record)
            self.current_job = job["id"]
            try:
                output = self._execute(job)
                result = {"status": "done", "output": output}
                if len(json.dumps(result, ensure_ascii=True, allow_nan=False).encode()) > 48000:
                    raise ValueError("result too large for bridge")
                self.last_error = None
            except Exception:
                self.last_error = "job_failed"
                result = {"status": "failed", "error": "job_failed",
                          "retry_safe": job["kind"] == "scrape"}
            finally:
                self.current_job = None
        record = {"digest": digest, "issue": issue, "status": "finished", "result": result}
        _write(path, record)
        self._advance()
        return self._publish_saved(path, record)

    def tick(self):
        try:
            self.replay_results()
            jobs = self.bridge.pending()
            self.queue_depth = len(jobs)
            for issue, job in jobs:
                try:
                    if self.process(issue, job) is not None:
                        self.queue_depth -= 1
                except ResultConflict:
                    self.last_error = "result_conflict"
                except Exception:
                    self.last_error = "job_or_bridge_error"
        except Exception:
            self.last_error = "bridge_or_job_error"
            raise


def install(config_path, config):
    state = _private_state(config)
    job_id = config.get("scheduler_job_id", 41)
    if type(job_id) is not int or not 1 <= job_id <= 2147483647:
        raise ValueError("invalid scheduler job id")
    script = state / "night-gate.sh"
    root = Path(__file__).resolve().parents[2]
    script.write_text("#!/bin/sh\ncd " + shlex.quote(str(root)) + "\nexec "
                      + shlex.quote(sys.executable) + " -m phone.node.night_jobs --config "
                      + shlex.quote(str(Path(config_path).resolve())) + " run\n", encoding="utf-8")
    script.chmod(0o700)
    subprocess.run(["termux-job-scheduler", "-s", str(script), "--job-id", str(job_id),
                    "--period-ms", "900000", "--network", "unmetered", "--charging", "true",
                    "--battery-not-low", "true", "--persisted", "true"],
                   check=True, timeout=30, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def serve(worker, duration=840):
    lock_path = worker.state / "worker.lock"
    with lock_path.open("a", encoding="utf-8") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        subprocess.run(["termux-wake-lock"], check=True, timeout=10,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        stop = worker.stop_event
        previous_handlers = {}
        def send():
            while not stop.is_set():
                try:
                    worker.heartbeat()
                except Exception:
                    worker.last_error = "heartbeat_failed"
                stop.wait(30)

        thread = None
        try:
            if threading.current_thread() is threading.main_thread():
                for sig in (signal.SIGTERM, signal.SIGINT):
                    previous_handlers[sig] = signal.signal(sig, lambda *_: stop.set())
            thread = threading.Thread(target=send, daemon=True)
            thread.start()
            until = time.monotonic() + duration
            while not stop.is_set() and time.monotonic() < until:
                try:
                    worker.tick()
                except Exception:
                    print("phone node: bridge or job error", file=sys.stderr)
                stop.wait(min(30, max(0, until - time.monotonic())))
        finally:
            stop.set()
            if thread is not None and thread.is_alive():
                thread.join(timeout=40)
            try:
                subprocess.run(["termux-wake-unlock"], check=False, timeout=10,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            finally:
                for sig, handler in previous_handlers.items():
                    signal.signal(sig, handler)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("action", choices=("install", "run"))
    args = parser.parse_args()
    with open(args.config, encoding="utf-8") as handle:
        config = json.load(handle)
    load_environment(config, required=args.action == "install")
    if args.action == "install":
        install(args.config, config)
    else:
        from phone.node.bridge import Bridge
        key = os.environ.get(config["heartbeat_key_env"], "").encode()
        if len(key) < 32:
            raise ValueError("heartbeat signing key is not configured")
        serve(NightWorker(config, Bridge.from_config(config["bridge"]),
                          signer=lambda snapshot: sign_heartbeat(snapshot, key)))


if __name__ == "__main__":
    main()
