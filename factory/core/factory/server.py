"""HTTP API + webhook + worker loop. Shares ONE chatbot service layer."""

import hmac
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer

from .adapters.chatbot import chatbot_from_config
from .adapters.storage import Fingerprints, Ledger
from .adapters.telephony import telephony_from_config
from .adapters.folder_watch_lane import FolderWatchLane
from .adapters.phone_bridge import PhoneBridgeLane
from .github_lane import GitHubLane
from .pipeline import Pipeline
from .publish import PublishRefused, Publisher
from .queue import JobQueue
from .self_audit import SelfAudit


class FactoryApp:
    def __init__(self, config):
        self._config = config
        base = "data"
        storage = config.get("storage", {})
        publish = config.get("publish", {})
        self.ledger = Ledger(
            storage.get("ledger", os.path.join(base, "ledger.jsonl"))
        )
        self.fingerprints = Fingerprints(
            storage.get(
                "fingerprints",
                os.path.join(base, "fingerprints.json"),
            )
        )
        self.chatbot = chatbot_from_config(config)
        self.telephony = telephony_from_config(config)
        self.queue = JobQueue()
        self.pipeline = Pipeline(
            config,
            self.chatbot,
            self.ledger,
            self.fingerprints,
        )
        self.publisher = Publisher(
            publish.get(
                "artifacts",
                os.path.join(base, "artifacts"),
            )
        )
        self.watcher = FolderWatchLane(
            config,
            self.queue,
            self.ledger,
        )
        github = config.get("github_lane", config.get("github", {}))
        repo = github.get("repo", "")
        if repo:
            self.github_lane = GitHubLane(
                repo,
                self.ledger,
                github.get("label", "factory-job"),
                github.get("token_env", "FACTORY_GITHUB_TOKEN"),
            )
        else:
            self.github_lane = None
        self._github_enabled = bool(github.get("enabled", False))
        self._github_token_env = github.get("token_env", "FACTORY_GITHUB_TOKEN")
        self._github_waiting = False
        self._github_interval = float(
            github.get("poll_seconds", 30)
        )
        self._last_github_poll = 0.0
        self.self_audit = SelfAudit(
            self.fingerprints,
            self.ledger,
            None,
        )
        phone = config.get("phone_bridge", {})
        if phone:
            self.phone_bridge = PhoneBridgeLane(
                os.path.expanduser(
                    phone.get("inbox", "~/bridge-requests")
                ),
                os.path.expanduser(
                    phone.get("outbox", "~/bridge-replies")
                ),
                os.path.expanduser(
                    phone.get("running", "~/bridge-running")
                ),
            )
        else:
            self.phone_bridge = None
        self._events = set()
        self._lock = threading.Lock()
        workers = config.get("workers", {})
        self._worker_count = max(2, int(workers.get("max_workers") or
                                        max(1, (os.cpu_count() or 1) // 2)))
        self._lane_caps = workers.get("lane_caps", {})
        self._active = {}
        self._active_lock = threading.Lock()
        self._stop = threading.Event()

    @staticmethod
    def _header(headers, name):
        if hasattr(headers, "get"):
            value = headers.get(name)
            if value is not None:
                return value
            for key, item in headers.items():
                if key.lower() == name.lower():
                    return item
        return ""

    def webhook(self, headers, body):
        secret = (
            self._config
            .get("telephony", {})
            .get("webhook_secret", "")
        )
        signature = self._header(
            headers,
            "X-Factory-Signature",
        )
        if not hmac.compare_digest(signature, secret):
            return 401, {"error": "bad signature"}

        event_id = self._header(headers, "X-Event-Id")
        if not event_id:
            return 400, {"error": "missing event id"}
        try:
            payload = json.loads(body.decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("payload is not an object")
            job = {
                "id": event_id,
                "text": payload["text"],
                "target": "generic",
            }
        except (ValueError, KeyError, UnicodeDecodeError):
            return 400, {"error": "malformed payload"}
        with self._lock:
            if event_id in self._events:
                return 409, {"error": "duplicate event"}
            self._events.add(event_id)
        ticket = self.queue.enqueue(job)
        return 202, ticket

    def queue_status(self):
        return 200, {"depth": self.queue.depth()}

    def drain_once(self):
        """Worker loop body: pop one job, run it, publish only if rules pass."""
        job = self.queue.pop()
        if job is None:
            return None
        return self._run_job(job)

    def _run_job(self, job):
        if job.get("origin") == "github" or job.get("target", "generic") != "generic":
            reason = "waiting for a configured job handoff"
            job["_retry_after"] = time.monotonic() + 1
            self.queue.enqueue(job)
            if not job.get("_handoff_waiting"):
                self.ledger.record(job["id"], "waiting", reason)
                job["_handoff_waiting"] = True
            return {"id": job["id"], "status": "waiting", "reason": reason}
        result = self.pipeline.run(job)
        try:
            self.publisher.publish(job, result)
        except PublishRefused as exc:
            self.ledger.record(
                job["id"],
                "publish-refused",
                str(exc),
            )
        proposal = self.self_audit.run()
        if proposal is not None:
            if not self.queue.contains(proposal["id"]):
                self.queue.enqueue(proposal)
        return result

    @staticmethod
    def _lane(job):
        if job.get("origin") == "github":
            return "github"
        target = str(job.get("target", "generic")).lower()
        return "phone" if target != "generic" else "local"

    def _claim(self):
        with self._active_lock:
            if sum(self._active.values()) >= self._worker_count:
                return None

            def available(job):
                lane = self._lane(job)
                try:
                    cap = max(1, int(self._lane_caps.get(lane, 1)))
                except (TypeError, ValueError):
                    cap = 1
                cap = min(cap, self._worker_count - 1)
                return (
                    self._active.get(lane, 0) < cap
                    and job.get("_retry_after", 0) <= time.monotonic()
                )

            job = self.queue.pop(available)
            if job is not None:
                lane = self._lane(job)
                self._active[lane] = self._active.get(lane, 0) + 1
            return job

    def _execute_claimed(self, job, interval):
        lane = self._lane(job)
        try:
            self._run_job(job)
        except Exception:
            job["_retry_after"] = time.monotonic() + max(interval, 1)
            self.queue.enqueue(job)
            self.ledger.record(job.get("id", "worker"), "error", "job processing failed")
        finally:
            with self._active_lock:
                self._active[lane] -= 1

    def start_worker(self, interval=0.5):
        def poll(callback, delay):
            while not self._stop.is_set():
                try:
                    callback()
                except Exception:
                    self.ledger.record("worker", "error", "intake polling failed")
                self._stop.wait(delay)

        def loop():
            with ThreadPoolExecutor(max_workers=self._worker_count) as pool:
                while not self._stop.is_set():
                    job = self._claim()
                    if job is None:
                        self._stop.wait(interval)
                    else:
                        pool.submit(self._execute_claimed, job, interval)

        threading.Thread(
            target=poll, args=(self.poll_watcher_once, interval), daemon=True,
        ).start()
        if self._github_enabled:
            threading.Thread(
                target=poll,
                args=(self.poll_github_once, max(self._github_interval, interval)),
                daemon=True,
            ).start()

        thread = threading.Thread(
            target=loop,
            daemon=True,
        )
        thread.start()
        return thread

    def poll_watcher_once(self):
        return self.watcher.poll_once()

    def poll_github_once(self, limit=5):
        if self.github_lane is None:
            return 0
        if not os.environ.get(self._github_token_env):
            if not self._github_waiting:
                print("GitHub lane waiting for token", flush=True)
                self.ledger.record("github", "waiting", "GitHub lane waiting for token")
                self._github_waiting = True
            return 0
        self._github_waiting = False
        taken = 0
        for job in self.github_lane.fetch_jobs(limit=limit):
            ticket = self.queue.enqueue(job)
            self.ledger.record(
                job["id"],
                "queued",
                "github gate, position %d, eta %.1fs"
                % (
                    ticket["position"],
                    ticket["eta_seconds"],
                ),
            )
            taken += 1
        return taken


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        def _reply(self, code, payload):
            data = json.dumps(payload).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            if self.path != "/webhook":
                self._reply(404, {"error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", 0))
            except (TypeError, ValueError):
                length = 0
            code, payload = app.webhook(
                self.headers,
                self.rfile.read(length),
            )
            self._reply(code, payload)

        def do_GET(self):
            if self.path == "/queue":
                code, payload = app.queue_status()
                self._reply(code, payload)
            elif self.path == "/health":
                self._reply(200, {"ok": True})
            else:
                self._reply(404, {"error": "not found"})

        def log_message(self, *args):
            pass

    return Handler


def main():
    with open("config.json") as handle:
        config = json.load(handle)
    app = FactoryApp(config)
    app.start_worker()
    server_conf = config.get("server", {})
    server = HTTPServer(
        (
            server_conf.get("host", "127.0.0.1"),
            server_conf.get("port", 8085),
        ),
        make_handler(app),
    )
    print(
        "factory listening on %s:%s "
        "(mock mode: no credentials needed)"
        % (server.server_address[0], server.server_address[1])
    )
    server.serve_forever()


if __name__ == "__main__":
    main()
