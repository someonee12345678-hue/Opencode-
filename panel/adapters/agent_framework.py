"""Pluggable agent drivers using a JSON-lines CLI or a JSON HTTP API."""

import json
import subprocess
import threading
import time
from urllib.parse import urlsplit

from panel.adapters.base import Adapter, result
from panel.adapters.openai_http import post_json


def _terminate(process):
    if process.poll() is None:
        try:
            process.terminate()
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


class CLIDriver:
    def __init__(self, command):
        if (not isinstance(command, (list, tuple)) or not command
                or any(not isinstance(item, str) or not item for item in command)):
            raise ValueError("command must be an argument list")
        self.command = list(command)

    def start(self, job):
        process = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL)
        handle = {"process": process, "status": {"status": "running"},
                  "lock": threading.Lock(), "stopped": False}

        def read():
            try:
                process.stdin.write(json.dumps(job, allow_nan=False).encode() + b"\n")
                process.stdin.close()
                terminal = None
                while True:
                    line = process.stdout.readline(1024 * 1024 + 1)
                    if not line:
                        break
                    if len(line) > 1024 * 1024:
                        raise ValueError("agent event too large")
                    event = json.loads(line)
                    if not isinstance(event, dict) or event.get("status") not in {
                            "running", "done", "failed"}:
                        raise ValueError("invalid agent event")
                    if terminal is not None:
                        raise ValueError("event after terminal status")
                    if event["status"] == "running":
                        with handle["lock"]:
                            if not handle["stopped"]:
                                handle["status"] = event
                    else:
                        terminal = event
                code = process.wait()
                with handle["lock"]:
                    handle["status"] = (terminal if not code and terminal and not handle["stopped"]
                                        else {"status": "failed"})
            except Exception:
                with handle["lock"]:
                    handle["status"] = {"status": "failed"}
                _terminate(process)
            finally:
                process.stdout.close()

        threading.Thread(target=read, daemon=True).start()
        return handle

    def status(self, handle):
        with handle["lock"]:
            return dict(handle["status"])

    def collect(self, handle):
        event = self.status(handle)
        if event["status"] != "done" or not isinstance(event.get("output"), dict):
            raise ValueError("agent result unavailable")
        return event["output"]

    def stop(self, handle):
        process = handle["process"]
        with handle["lock"]:
            handle["stopped"] = True
            handle["status"] = {"status": "failed"}
        _terminate(process)

    def stream_status(self, handle, *, interval=0.1):
        while True:
            event = self.status(handle)
            yield event
            if event["status"] != "running":
                return
            time.sleep(interval)


class HTTPDriver:
    def __init__(self, base_url, *, post=post_json, timeout=30, headers=None):
        endpoint = urlsplit(base_url)
        if (not endpoint.hostname or endpoint.username is not None or endpoint.password is not None
                or endpoint.query or endpoint.fragment or not (
                    endpoint.scheme == "https"
                    or (endpoint.scheme == "http" and endpoint.hostname == "localhost"))):
            raise ValueError("use HTTPS or localhost HTTP for the endpoint")
        self.base_url, self.post, self.timeout = base_url.rstrip("/"), post, timeout
        self.headers = dict(headers or {})

    def _call(self, operation, body, key=None):
        headers = {**self.headers, "Content-Type": "application/json"}
        if key is not None:
            headers["Idempotency-Key"] = key
        response = self.post(self.base_url + "/" + operation, body, headers, self.timeout)
        if not isinstance(response, dict):
            raise ValueError("invalid agent response")
        return response

    def start(self, job):
        response = self._call("start", {"envelope": job}, job["idempotency_key"])
        task_id = response.get("task_id")
        if not isinstance(task_id, str) or not task_id or len(task_id) > 256:
            raise ValueError("invalid agent task id")
        return task_id

    def status(self, handle):
        event = self._call("status", {"task_id": handle})
        if event.get("status") not in {"running", "done", "failed"}:
            raise ValueError("invalid agent status")
        return event

    def collect(self, handle):
        output = self._call("result", {"task_id": handle}).get("output")
        if not isinstance(output, dict):
            raise ValueError("invalid agent result")
        return output

    def stop(self, handle):
        self._call("stop", {"task_id": handle})

    def stream_status(self, handle, *, interval=1):
        while True:
            event = self.status(handle)
            yield event
            if event["status"] != "running":
                return
            time.sleep(interval)


class AgentFrameworkAdapter(Adapter):
    def __init__(self, lane, ledger, *, driver):
        super().__init__(lane, ledger)
        self.driver = driver
        self._lock = threading.RLock()
        self._jobs = {}

    def _uncertain(self, job):
        self.ledger.append(event="adapter_failed", lane=self.lane, kind=job["kind"],
                           privacy=job["privacy"], error="execution_uncertain",
                           next_action="reconcile")
        return result(job, "uncertain", error="execution_uncertain")

    def _run(self, job):
        if job["payload_ref"] is not None:
            raise ValueError("references must be resolved by the caller")
        body = json.dumps(job, sort_keys=True, separators=(",", ":"), allow_nan=False)
        key = job["idempotency_key"]
        with self._lock:
            entry = self._jobs.get(key)
            if entry is None:
                entry = {"body": body, "handle": None}
                self._jobs[key] = entry
                try:
                    entry["handle"] = self.driver.start(job)
                except Exception:
                    return self._uncertain(job)
            if entry["body"] != body:
                raise ValueError("idempotency conflict")
            if entry["handle"] is None:
                return self._uncertain(job)
            try:
                event = self.driver.status(entry["handle"])
                if not isinstance(event, dict):
                    raise ValueError("invalid agent status")
            except Exception:
                return self._uncertain(job)
            if event.get("status") == "failed":
                raise ValueError("agent failed")
            if event.get("status") == "done":
                try:
                    output = self.driver.collect(entry["handle"])
                    if not isinstance(output, dict):
                        raise ValueError("invalid agent result")
                    return result(job, "done", output=output)
                except Exception:
                    return self._uncertain(job)
            if event.get("status") != "running":
                return self._uncertain(job)
            return result(job, "queued")

    def stream_status(self, key, **options):
        with self._lock:
            handle = self._jobs[key]["handle"]
        return self.driver.stream_status(handle, **options)

    def stop(self, key):
        with self._lock:
            self.driver.stop(self._jobs[key]["handle"])
