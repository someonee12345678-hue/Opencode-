"""HTTP API + webhook + worker loop. Shares ONE chatbot service layer."""

import hmac
import json
import os
import threading
import time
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
        if job.get("origin") == "github" or job.get("target", "generic") != "generic":
            reason = "waiting for a configured job handoff"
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
            existing = {
                item["id"]
                for item in getattr(self.queue, "_items", ())
            }
            if proposal["id"] not in existing:
                self.queue.enqueue(proposal)
        return result

    def start_worker(self, interval=0.5):
        def loop():
            while True:
                try:
                    self.poll_watcher_once()
                    now = time.time()
                    if (
                        self._github_enabled
                        and now - self._last_github_poll
                        >= self._github_interval
                    ):
                        self.poll_github_once()
                        self._last_github_poll = now
                    self.drain_once()
                except Exception as exc:
                    self.ledger.record(
                        "worker",
                        "error",
                        str(exc)[:120],
                    )
                time.sleep(interval)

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
