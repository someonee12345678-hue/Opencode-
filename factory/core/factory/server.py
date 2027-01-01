"""HTTP API + webhook + worker loop. Shares ONE chatbot service layer."""

import hmac
import json
import math
import os
import subprocess
import threading
import time
import uuid
from pathlib import Path
import sys
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import PurePosixPath

_REPOSITORY_ROOT = str(Path(__file__).resolve().parents[3])
if _REPOSITORY_ROOT not in sys.path:
    sys.path.insert(0, _REPOSITORY_ROOT)

from .adapters.chatbot import chatbot_from_config
from .adapters.storage import Fingerprints, Ledger
from .adapters.telephony import telephony_from_config
from .adapters.folder_watch_lane import FolderWatchLane
from .adapters.phone_bridge import PhoneBridgeLane
from .adapters.browser_lane import BrowserFallbackLane
from .control import JobControls, controls_from_environment
from .clarification import clarify
from .chatgpt_dispatch import ChatGPTDispatch
from .github_lane import GitHubLane
from .pipeline import Pipeline
from .publish import PublishRefused, Publisher
from .queue import JobQueue
from .lane_registry import LaneAwareQueue, LaneRegistry
from .review import ReviewChain
from .recipes import RecipeStore, propose_setup
from .self_audit import SelfAudit
from .test_manifest import ManifestError, collect_manifest, compare_manifests
from .watchdog import Watchdog
from .workspace import WorkspaceError, WorkspaceManager
from panel.jobs import CanonicalQueueView, JobStore

from panel.register import LaneScoreStore, default_lane_score_path
from panel.register import load_register
from panel.router import Router


def verify_pr_test_manifest(workspace_manager, recipe_store, repository, job, pr,
                            *, team=None):
    """Compare protected pytest structure from isolated base and PR worktrees."""
    number = pr.get("number")
    base_sha = pr.get("baseRefOid")
    head_sha = pr.get("headRefOid")
    try:
        if (type(number) is not int or number < 1
                or not isinstance(base_sha, str)
                or not isinstance(head_sha, str)):
            raise WorkspaceError("pull request revisions are unavailable")
        owner, repo = repository.split("/", 1)
        workspace = workspace_manager.prepare(
            owner, repo, base_sha, number, expected_head_sha=head_sha, job=job,
        )
        try:
            if not workspace.docker_available:
                raise WorkspaceError(
                    workspace.docker_reason or "Docker backend unavailable"
                )
            if not workspace_manager.docker_image:
                raise WorkspaceError("Docker image not configured")
            recipe = recipe_store.resolve_setup(team=team, repo=repository)
            if recipe is None:
                proposal = propose_setup(workspace.base)
                if proposal is not None:
                    saved = recipe_store.save_setup(
                        proposal,
                        layer="repo",
                        team=team,
                        repo=repository,
                        sandbox_test=lambda commands: (
                            workspace_manager.execute(
                                workspace, "base", commands, job=job,
                            ).returncode == 0
                        ),
                    )
                    job["setup_recipe"] = saved
                    recipe = recipe_store.resolve_setup(
                        team=team, repo=repository,
                    )

            def runner(command, cwd):
                tree = "base" if Path(cwd).resolve() == workspace.base.resolve() else "head"
                if Path(cwd).resolve() not in {
                    workspace.base.resolve(), workspace.head.resolve(),
                }:
                    raise WorkspaceError("test collection worktree mismatch")
                commands = list(recipe["install"]) if recipe else []
                commands.append(tuple(command))
                result = workspace_manager.execute(
                    workspace, tree, commands, job=job, capture_output=True,
                )
                return subprocess.CompletedProcess(
                    args=command,
                    returncode=result.returncode if result.returncode is not None else 1,
                    stdout=result.stdout or "",
                )

            command = (
                "env", "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1",
                "pytest", "--collect-only", "-q",
            )
            base_manifest = collect_manifest(
                runner=runner, workdir=workspace.base, command=command,
            )
            head_manifest = collect_manifest(
                runner=runner, workdir=workspace.head, command=command,
            )
            reasons = compare_manifests(base_manifest, head_manifest)
            result = {
                "ok": not reasons,
                "base": base_manifest,
                "head": head_manifest,
                "base_sha": base_sha,
                "head_sha": head_sha,
                "reasons": reasons,
            }
            job["test_manifest"] = result
            return result
        finally:
            workspace_manager.cleanup(workspace)
    except (ManifestError, WorkspaceError, ValueError) as error:
        reason = str(error) or "test manifest verification failed"
        result = {"ok": False, "reason": reason[:200]}
        job["test_manifest"] = result
        return result


class _LeaseLost(RuntimeError):
    pass


class _TrackedChatbot:
    def __init__(self, chatbot):
        self._chatbot = chatbot
        self._failure = threading.local()

    def begin_job(self):
        self._failure.value = False

    def failed(self):
        return getattr(self._failure, "value", False)

    def complete(self, prompt):
        try:
            return self._chatbot.complete(prompt)
        except Exception:
            self._failure.value = True
            raise


class _PipelineLedger:
    """Keep model output derived from steering out of the ledger."""

    def __init__(self, ledger):
        self._ledger = ledger
        self._steered = set()
        self._lock = threading.Lock()

    def steered(self, job_id):
        with self._lock:
            self._steered.add(job_id)

    def finish(self, job_id):
        with self._lock:
            self._steered.discard(job_id)

    def record(self, job_id, state, detail):
        with self._lock:
            if job_id in self._steered and state != "attempt-failed":
                detail = "steered job details withheld"
            self._ledger.record(job_id, state, detail)

    def entries(self, job_id):
        return self._ledger.entries(job_id)

    def states(self, job_id):
        return self._ledger.states(job_id)


class FactoryApp:
    def __init__(self, config, *, watch_register=None, watch_fetch=None):
        self._config = config
        base = "data"
        storage = config.get("storage", {})
        publish = config.get("publish", {})
        default_backend = storage.get("backend", "file")
        ledger_backend = storage.get("ledger_backend", default_backend)
        queue_backend = storage.get("queue_backend", default_backend)
        ledger_path = storage.get(
            "ledger",
            os.path.join(
                base,
                "ledger.sqlite" if ledger_backend == "sqlite" else "ledger.jsonl",
            ),
        )
        self.ledger = Ledger(
            ledger_path,
            backend=ledger_backend,
        )
        self.fingerprints = Fingerprints(
            storage.get(
                "fingerprints",
                os.path.join(base, "fingerprints.json"),
            )
        )
        self.chatbot = _TrackedChatbot(chatbot_from_config(config))
        self.telephony = telephony_from_config(config)
        workers = config.get("workers", {})
        self._worker_count = max(2, int(workers.get("max_workers") or
                                        max(1, (os.cpu_count() or 1) // 2)))
        caps = {name: 1 for name in ("local", "github", "phone")}
        caps.update(workers.get("lane_caps", {}))
        self._lease_seconds = float(workers.get("lease_seconds", 60))
        if not math.isfinite(self._lease_seconds) or self._lease_seconds <= 0:
            raise ValueError("lease_seconds must be finite and positive")
        self.queue = LaneAwareQueue(JobQueue(
            path=storage.get("queue", os.path.join(
                os.path.dirname(ledger_path),
                "queue.sqlite" if queue_backend == "sqlite" else "queue.json",
            )),
            backend=queue_backend,
            lane_caps=caps,
        ))
        job_store_path = os.environ.get("OPENCODE_JOBS_DB") or storage.get("job_store")
        self.job_store = JobStore(job_store_path) if job_store_path else None
        if self.job_store is not None:
            for record in self.queue.all():
                canonical_job = CanonicalQueueView._canonical_job(record["job"])
                if self.job_store.get(canonical_job["id"]) is not None:
                    continue
                self.job_store.create(canonical_job)
                status = {
                    "queued": "queued", "leased": "running", "completed": "done",
                }.get(record["state"], "queued")
                self.job_store.update(
                    canonical_job["id"], status=status, lane=record.get("lane"),
                    result=record.get("result"),
                )
                self.job_store.import_queue_events(
                    canonical_job["id"], self.queue.events(canonical_job["id"]),
                )
            self.queue = LaneAwareQueue(
                CanonicalQueueView(self.queue, self.job_store, lane_caps=caps)
            )
        self.registry = LaneRegistry()
        lane_timeout = float(workers.get("lane_timeout_seconds", max(
            self._lease_seconds * 2, 60,
        )))
        self.watchdog = Watchdog(
            self.registry,
            storage.get(
                "lane_registry",
                os.path.join(os.path.dirname(ledger_path), "lane-registry.json"),
            ),
            self.queue,
        )
        self.watchdog.restore()
        self.watchdog.check()
        for name, resources in (
            ("local", ("local",)),
            ("github", ("github",)),
            ("phone", ("phone",)),
            ("browser", ("browser",)),
        ):
            self.registry.register(
                name, resources, lane_timeout,
                queue_lane=("phone", "github") if name == "phone" else (
                    ("local", "github", "phone") if name == "browser" else name
                ),
            )
        self._builtin_lanes = {"local", "github", "phone", "browser"}
        self._managed_lanes = set(self._builtin_lanes)
        self.watchdog.persist()
        if self.job_store is not None:
            self.job_store.record_live_lanes(self.registry.snapshot())
        self._lease_context = threading.local()
        self.controls = controls_from_environment() or JobControls()
        self._pipeline_ledger = _PipelineLedger(self.ledger)
        self.pipeline = Pipeline(
            config,
            self.chatbot,
            self._pipeline_ledger,
            self.fingerprints,
            checkpoint=self._checkpoint,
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
        score_path = github.get("score_path") or default_lane_score_path()
        self.score_store = LaneScoreStore(score_path)
        repo = github.get("repo", "")
        cache_root = Path(
            os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")
        ).expanduser() / "opencode" / "factory"
        cache_root = Path(storage.get("factory_cache", cache_root)).expanduser()
        sandbox_config = config.get("sandbox", {})
        self.workspace_manager = WorkspaceManager(
            cache_root,
            docker_image=sandbox_config.get("docker_image", "python:3.12-slim"),
        )
        self.recipe_store = RecipeStore(cache_root / "recipes.sqlite3")
        if repo:
            self.github_lane = GitHubLane(
                repo,
                self.ledger,
                github.get("label", "factory-job"),
                github.get("token_env", "FACTORY_GITHUB_TOKEN"),
                protected_paths=config.get("gates", {}).get("protected_paths", []),
                score_store=self.score_store,
                lane_name=github.get("score_lane", "copilot-agent"),
                test_manifest_check=lambda job, pr: verify_pr_test_manifest(
                    self.workspace_manager,
                    self.recipe_store,
                    repo,
                    job,
                    pr,
                    team=github.get("team"),
                ),
            )
        else:
            self.github_lane = None
        self.review_chain = ReviewChain(self.github_lane) if self.github_lane else None
        self._github_enabled = bool(github.get("enabled", False))
        self._github_token_env = github.get("token_env", "FACTORY_GITHUB_TOKEN")
        self._github_waiting = False
        self._github_interval = float(
            github.get("poll_seconds", 30)
        )
        self._last_github_poll = 0.0
        wake = config.get("chatgpt_wake", {})
        self.chatgpt_dispatch = None
        if wake.get("enabled") is True and wake.get("publisher_pacing_verified") is True:
            duration = wake.get("deadline_seconds")
            if (isinstance(duration, bool) or not isinstance(duration, (int, float))
                    or not math.isfinite(duration) or duration <= 0):
                raise ValueError("invalid ChatGPT wake deadline")
            if (not isinstance(wake.get("owner"), str) or not wake["owner"]
                    or wake.get("wake_branch") != "chatgpt/wake"
                    or not isinstance(wake.get("ref"), str) or not wake["ref"]
                    or not isinstance(wake.get("token_env"), str) or not wake["token_env"]):
                raise ValueError("invalid ChatGPT wake configuration")
            self.chatgpt_dispatch = ChatGPTDispatch(wake, self.queue)
        self.self_audit = SelfAudit(
            self.fingerprints,
            self.ledger,
            None,
            feedback_source=self._routing_disagreements,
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
                bridge_repo=phone.get("repo"),
                token_env=phone.get("token_env", "FACTORY_GITHUB_TOKEN"),
                owner=phone.get("owner"),
            )
        else:
            self.phone_bridge = None
        self.browser_lane_enabled = config.get("browser_lane", {}).get("enabled", True) is True
        self.browser_lane = (
            BrowserFallbackLane(self.phone_bridge, enabled=self.browser_lane_enabled)
            if self.phone_bridge is not None else None
        )
        self._active = {}
        self._active_lock = threading.Lock()
        self._stop = threading.Event()
        self._worker_lock = threading.Lock()
        self._worker_thread = None
        self._poll_threads = {}
        self.change_watcher = self._configure_change_watch(watch_register, watch_fetch)

    def _configure_change_watch(self, register_path, fetch):
        if (register_path is None) != (fetch is None):
            raise ValueError("change watching requires a register and a fetcher")
        if register_path is None:
            return None
        from .change_watch import ChangeWatcher

        return ChangeWatcher(register_path, fetch, self.queue.enqueue)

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
        telephony = self._config.get("telephony", {})
        secret_env = telephony.get("secret_env", "FACTORY_WEBHOOK_SECRET")
        secret = os.environ.get(secret_env, "") if isinstance(secret_env, str) else ""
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
                "_event_marker": uuid.uuid4().hex,
            }
        except (ValueError, KeyError, UnicodeDecodeError):
            return 400, {"error": "malformed payload"}
        try:
            ticket = self.queue.enqueue(job)
        except ValueError:
            return 409, {"error": "duplicate event"}
        return 202, ticket

    def queue_status(self):
        return 200, {"depth": self.queue.depth()}

    def submit(self, envelope):
        """Panel client: place public inline work through the same gate."""
        if envelope.get("privacy") != "public" or envelope.get("payload_ref") is not None:
            raise ValueError("factory accepts only public inline panel jobs")
        key = str(uuid.UUID(envelope["idempotency_key"]))
        payload = envelope["payload"]
        if not isinstance(payload, dict):
            raise ValueError("invalid payload")
        if payload.get("target") == "chatgpt":
            number = payload.get("issue_number")
            if (self.chatgpt_dispatch is None or set(payload) != {"target", "issue_number"}
                    or type(number) is not int or number < 1
                    or envelope.get("kind") not in ("code", "report")):
                raise ValueError("invalid or disabled ChatGPT wake")
            job = {
                "id": key, "origin": "panel", "target": "chatgpt",
                "required_resources": ["github"], "privacy": "public",
                "kind": envelope["kind"], "issue_number": number,
                "_chatgpt_wake": True,
            }
            return self.queue.enqueue(job)
        text = payload.get("text")
        target = payload.get("target", "github")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("job text is required")
        if target not in ("github", "qwen", "qwen4", "qwen-4"):
            raise ValueError("unsupported target")
        kind = envelope.get("kind", "code")
        if kind not in ("code", "chat") or (kind == "chat" and target == "github"):
            raise ValueError("unsupported panel job kind")
        fingerprint = json.dumps({"kind": kind, "payload": payload},
                                 sort_keys=True, allow_nan=False)
        job = {
            "id": key, "text": text, "target": target,
            "origin": "panel", "kind": "text" if kind == "chat" else kind,
            "privacy": "public", "_panel_fingerprint": fingerprint,
        }
        for name in ("files", "title", "acceptance_test"):
            if name in payload:
                job[name] = payload[name]
        if target != "github":
            job["code_target"] = self._config.get("github_lane", {}).get("repo", "")
        return self.queue.enqueue(job)

    def depth(self):
        return self.queue.depth()

    def register_lane(self, name, resources, timeout=None):
        """Register or reconnect a resource lane and persist its heartbeat."""
        lane = self.registry.register(
            name, resources,
            self._lease_seconds * 2 if timeout is None else timeout,
            queue_lane=("phone", "github") if name == "phone" else (
                ("local", "github", "phone") if name == "browser" else name
            ),
        )
        if name not in self._builtin_lanes:
            self._managed_lanes.discard(name)
        self.watchdog.persist()
        self._persist_live_lanes()
        return lane

    def heartbeat_lane(self, name):
        if not self.registry.heartbeat(name):
            return False
        self.watchdog.persist()
        self._persist_live_lanes()
        return True

    def _persist_live_lanes(self):
        if self.job_store is not None:
            self.job_store.record_live_lanes(self.registry.snapshot())

    def result(self, job_id):
        row = self.queue.get(job_id)
        if row is None or row["job"].get("origin") != "panel":
            return None
        result = row["result"] if row["state"] == "completed" else row["job"].get("_last_result")
        return dict(result) if result is not None else None

    def _assert_lease(self):
        context = getattr(self._lease_context, "value", None)
        if context is not None:
            claim, lost = context
            if lost.is_set() or not self.queue.renew(
                    claim["job"]["id"], claim["lease_token"], self._lease_seconds):
                lost.set()
                raise _LeaseLost("job lease lost")

    def _checkpoint(self, job_id, remaining_seconds):
        self._assert_lease()
        note = self.controls.checkpoint(job_id, remaining_seconds)
        self._assert_lease()
        if note:
            self._pipeline_ledger.steered(job_id)
        return note

    def drain_once(self):
        """Claim and execute one eligible job through the shared queue."""
        claim = self._claim()
        if claim is None:
            return None
        return self._execute_claimed(claim, 0.5, raise_errors=True)

    def _run_job(self, job):
        self._assert_lease()
        if job.get("_chatgpt_wake") is True:
            return self._run_chatgpt_wake(job)
        if self._lane(job) == "browser":
            return self._run_browser_job(job)
        if self._lane(job) == "phone":
            if self.phone_bridge is None:
                return self._wait(job, "phone bridge unavailable")
            if job.get("privacy") != "public":
                return self._wait(job, "phone handoff requires public content")
            if job.get("kind") == "code":
                target_repo = self._config.get("github_lane", {}).get("repo", "")
                if (not target_repo or job.get("code_target") != target_repo
                        or not self._safe_phone_files(job.get("files"))):
                    return self._wait(job, "phone code paths require owner review")
            try:
                self._assert_lease()
                ticket = self.phone_bridge.submit(job)
            except _LeaseLost:
                raise
            except Exception:
                return self._wait(job, "phone bridge unavailable")
            if not ticket.get("queued"):
                return self._wait(job, ticket.get("reason", "phone handoff refused"))
            self._assert_lease()
            bridge_result = self.phone_bridge.poll_result(job, ticket.get("issue_number"))
            if bridge_result.get("status") == "stalled":
                return self._wait(job, "phone handoff stalled for one day",
                                  issue_number=ticket.get("issue_number"), stalled=True)
            if bridge_result.get("status") == "text":
                self._assert_lease()
                if not self.phone_bridge.complete(job["id"], confirmed=True):
                    return self._wait(job, "phone handoff completion pending")
                return {"id": job["id"], "status": "done",
                        "reply": bridge_result["reply"]}
            if bridge_result.get("status") == "code" and self.github_lane:
                try:
                    self._assert_lease()
                    proof = self.github_lane.reconcile_phone_pr(
                        job, bridge_result["number"], ticket["issue_number"],
                        review_helper=lambda pull: self.review_chain.advance(
                            self.github_lane._repo, pull["number"], author_lane="qwen4",
                        ) if self.review_chain else None,
                    )
                except _LeaseLost:
                    raise
                except Exception:
                    return self._wait(job, "phone PR verification unavailable")
                if proof.get("status") == "proof-green":
                    self._assert_lease()
                    if not self.phone_bridge.complete(job["id"], confirmed=True):
                        return self._wait(job, "phone handoff completion pending")
                    review = proof.get("review") or {}
                    if review.get("status") in ("reviewed_pass", "owner_notified"):
                        return {
                            "id": job["id"], "status": "done",
                            "pull_request": bridge_result["url"],
                            "head": proof.get("head"),
                            "review": review["status"],
                        }
                return self._wait(job, "phone PR awaiting review",
                                  phase=proof.get("status", "waiting"),
                                  review=(proof.get("review") or {}).get("status"),
                                  pull_request=bridge_result["url"])
            return self._wait(job, "phone handoff awaiting result",
                              issue_number=ticket.get("issue_number"))
        if self._lane(job) == "github":
            if self.github_lane is None or not os.environ.get(self._github_token_env):
                return self._wait(job, "GitHub lane waiting for token")
            try:
                if not job.get("number"):
                    self._assert_lease()
                    issue = self.github_lane.create_job_issue(job, assign=False)
                    if not issue or not issue.get("number"):
                        return self._wait(job, "Copilot issue creation pending")
                    job["number"] = issue["number"]
                self._assert_lease()
                job.setdefault("code_target", self._config.get("github_lane", {}).get("repo", ""))
                reason = clarify(self.github_lane, job)
                if reason:
                    return self._wait(job, reason)
                self._assert_lease()
                assignment = self.github_lane.assign_issue(job["number"])
                if assignment.get("status") != "assigned":
                    return self._wait(job, "Copilot assignment pending")
                self._assert_lease()
                result = self.github_lane.reconcile_job(
                    job,
                    review_helper=lambda pull: self.review_chain.advance(
                        self.github_lane._repo, pull["number"], author_lane="copilot",
                    ) if self.review_chain else None,
                )
            except _LeaseLost:
                raise
            except Exception:
                if self.browser_lane_enabled and self.browser_lane is not None:
                    job["required_resources"] = ["browser"]
                    return self._wait(job, "web lane unavailable; browser fallback queued")
                return self._wait(job, "GitHub handoff unavailable")
            if result.get("status") == "terminal":
                return {
                    "id": job["id"],
                    "status": "done",
                    "outcome": result["outcome"],
                    "score": result.get("score"),
                    "pull_request": result.get("pull_request"),
                }
            return self._wait(job, "GitHub handoff awaiting review",
                              phase=result.get("status", "waiting"),
                              pull_request=result.get("url") or result.get("pull_request"))
        self.controls.start(job["id"])
        try:
            self.chatbot.begin_job()
            try:
                result = self.pipeline.run(job)
            except _LeaseLost:
                raise
            except Exception:
                if (self.chatbot.failed() and self.browser_lane_enabled
                        and self.browser_lane is not None):
                    job["required_resources"] = ["browser"]
                    return self._wait(job, "chatbot unavailable; browser fallback queued")
                raise
        finally:
            self.controls.finish(job["id"])
            self._pipeline_ledger.finish(job["id"])
        self._assert_lease()
        try:
            self.publisher.publish(job, result)
        except PublishRefused as exc:
            self.ledger.record(
                job["id"],
                "publish-refused",
                str(exc),
            )
        proposal = self.self_audit.run()
        proposals = self.self_audit.feedback_proposals()
        if proposal is not None:
            proposals.append(proposal)
        for item in proposals:
            if not self.queue.contains(item["id"]):
                self.queue.enqueue(item)
        return result

    @staticmethod
    def _routing_disagreements():
        try:
            from panel.register import LaneScoreStore, default_lane_score_path
            path = default_lane_score_path()
            if path.is_file():
                return LaneScoreStore(path).repeated_disagreements()
        except (ImportError, OSError):
            pass
        return []

    def _run_browser_job(self, job):
        if not self.browser_lane_enabled or self.browser_lane is None:
            return self._wait(job, "browser lane unavailable")
        if job.get("privacy") != "public":
            return self._wait(job, "browser handoff requires public content")
        if job.get("kind") == "code":
            target_repo = self._config.get("github_lane", {}).get("repo", "")
            if (not target_repo or job.get("code_target") != target_repo
                    or not self._safe_phone_files(job.get("files"))):
                return self._wait(job, "browser code paths require owner review")
        try:
            self._assert_lease()
            ticket = self.browser_lane.submit(job)
        except _LeaseLost:
            raise
        except Exception:
            return self._wait(job, "browser bridge unavailable")
        if not ticket.get("queued"):
            return self._wait(job, ticket.get("reason", "browser handoff refused"))
        self._assert_lease()
        result = self.browser_lane.poll_result(job, ticket.get("issue_number"))
        if result.get("status") == "text":
            self._assert_lease()
            if not self.browser_lane.complete(job["id"], confirmed=True):
                return self._wait(job, "browser handoff completion pending")
            return {"id": job["id"], "status": "done", "reply": result["reply"]}
        if result.get("status") == "code" and self.github_lane:
            try:
                self._assert_lease()
                proof = self.github_lane.reconcile_phone_pr(
                    job, result["number"], ticket["issue_number"],
                    review_helper=lambda pull: self.review_chain.advance(
                        self.github_lane._repo, pull["number"], author_lane="deepseek",
                    ) if self.review_chain else None,
                )
            except _LeaseLost:
                raise
            except Exception:
                return self._wait(job, "browser PR verification unavailable")
            if proof.get("status") == "proof-green":
                self._assert_lease()
                if not self.browser_lane.complete(job["id"], confirmed=True):
                    return self._wait(job, "browser handoff completion pending")
                review = proof.get("review") or {}
                if review.get("status") in ("reviewed_pass", "owner_notified"):
                    return {
                        "id": job["id"], "status": "done",
                        "pull_request": result["url"],
                        "head": proof.get("head"),
                        "review": review["status"],
                    }
            return self._wait(job, "browser PR awaiting review",
                              phase=proof.get("status", "waiting"),
                              review=(proof.get("review") or {}).get("status"),
                              pull_request=result["url"])
        return self._wait(job, "browser handoff awaiting result",
                          issue_number=ticket.get("issue_number"))

    def _safe_phone_files(self, files):
        if not isinstance(files, list) or not files:
            return False
        protected = self._config.get("gates", {}).get("protected_paths", [])
        for name in files:
            if (not isinstance(name, str) or not name or "\\" in name
                    or any(c in name for c in "*?[]")
                    or name.startswith("/") or any(part in ("", ".", "..")
                                                    for part in name.split("/"))):
                return False
            path = PurePosixPath(name).as_posix()
            if any(path == prefix.rstrip("/") or path.startswith(prefix.rstrip("/") + "/")
                   for prefix in protected if prefix):
                return False
        return True

    def _run_chatgpt_wake(self, job):
        if self.chatgpt_dispatch is None:
            return self._wait(job, "ChatGPT wake disabled")
        claim, _ = self._lease_context.value
        job.setdefault("_chatgpt_deadline",
                       job["_queued"] + self._config["chatgpt_wake"]["deadline_seconds"])
        outcome = self.chatgpt_dispatch.process(claim)
        status = outcome["status"]
        if status == "deadline":
            return self._chatgpt_fallback(job)
        if status == "result_recorded":
            return {"id": job["id"], "status": status, "comment_id": outcome["comment_id"]}
        return self._wait(job, "ChatGPT wake: " + status)

    def _chatgpt_fallback(self, job):
        class NoPayloadLedger:
            def append(self, **kwargs):
                pass

        lanes = load_register()
        source = next((lane for lane in lanes if lane["name"] == "chatgpt"), None)
        backup = source.get("backup") if source else None
        candidates = [lane for lane in lanes if lane["name"] == backup]
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        envelope = {
            "version": "adapter/1", "id": job["id"], "idempotency_key": job["id"],
            "kind": job["kind"], "target": "panel", "privacy": "public",
            "payload": {}, "payload_ref": None, "priority": 0, "deadline": None,
            "approval": "none", "reply_to": "queue", "created": now,
        }
        choice = Router(candidates, NoPayloadLedger()).route(envelope, legal=True)
        if choice.get("status") == "manual":
            result = {"id": job["id"], "status": "manual_handoff",
                      "lane": choice["lane"], "issue_number": job["issue_number"]}
        else:
            result = {"id": job["id"], "status": "handoff_blocked",
                      "reason": "no eligible manual backup", "issue_number": job["issue_number"]}
        self.ledger.record(job["id"], result["status"], "ChatGPT wake deadline")
        return result

    def _wait(self, job, reason, **details):
        job["_retry_after"] = time.time() + max(1.0, self._github_interval)
        if job.get("_last_wait_reason") != reason:
            self.ledger.record(job["id"], "waiting", reason)
            job["_last_wait_reason"] = reason
        return {"id": job["id"], "status": "waiting", "reason": reason, **details}

    @staticmethod
    def _lane(job):
        resources = job.get("required_resources")
        if isinstance(resources, list):
            if "phone" in resources:
                return "phone"
            if "browser" in resources:
                return "browser"
            if "github" in resources:
                return "github"
            if "local" in resources:
                return "local"
        target = str(job.get("target", "generic")).lower()
        if target in ("qwen", "qwen4", "qwen-4"):
            return "phone"
        if job.get("origin") == "github" or job.get("target") == "github":
            return "github"
        return "phone" if target != "generic" else "local"

    def _claim(self):
        with self._active_lock:
            if sum(self._active.values()) >= self._worker_count:
                return None

            for name in self._managed_lanes:
                self.registry.heartbeat(name)
            self.watchdog.check()
            self._persist_live_lanes()
            claim = self.registry.claim(
                self.queue,
                self._lease_seconds,
                eligible=lambda job: job.get("_retry_after", 0) <= time.time(),
            )
            if claim is not None:
                lane = claim["lane"]
                self._active[lane] = self._active.get(lane, 0) + 1
            return claim

    def _execute_claimed(self, claim, interval, raise_errors=False):
        job = claim["job"]
        lane = claim["lane"]
        stop = threading.Event()
        lost = threading.Event()

        def renew():
            while not stop.wait(self._lease_seconds / 3):
                try:
                    if not self.queue.renew(job["id"], claim["lease_token"], self._lease_seconds):
                        lost.set()
                        return
                    if not self.registry.heartbeat(claim["registry_lane"]):
                        lost.set()
                        return
                except Exception:
                    lost.set()
                    return

        heartbeat = threading.Thread(target=renew, daemon=True)
        heartbeat.start()
        self._lease_context.value = (claim, lost)
        try:
            self._assert_lease()
            result = self._run_job(job)
            self._assert_lease()
            if isinstance(result, dict) and result.get("status") == "waiting":
                job["_last_result"] = result
                accepted = self.queue.requeue(job["id"], claim["lease_token"], job=job)
            else:
                accepted = self.queue.complete(job["id"], claim["lease_token"], result)
            if not accepted:
                raise _LeaseLost("job lease lost")
            return result
        except _LeaseLost:
            return None
        except Exception:
            job["_retry_after"] = time.time() + max(interval, 1)
            if not lost.is_set():
                self.queue.requeue(job["id"], claim["lease_token"], job=job)
            self.ledger.record(job.get("id", "worker"), "error", "job processing failed")
            if raise_errors:
                raise
        finally:
            stop.set()
            heartbeat.join()
            self.registry.release(
                claim["registry_lane"], job["id"], claim["lease_token"],
            )
            del self._lease_context.value
            with self._active_lock:
                self._active[lane] -= 1

    def start_worker(self, interval=0.5):
        """Start isolated queue and intake loops without duplicating live threads."""
        def poll(callback, delay):
            while not self._stop.is_set():
                try:
                    callback()
                except Exception:
                    try:
                        self.ledger.record("worker", "error", "intake polling failed")
                    except Exception:
                        return
                self._stop.wait(delay)

        def loop():
            with ThreadPoolExecutor(max_workers=self._worker_count) as pool:
                while not self._stop.is_set():
                    job = self._claim()
                    if job is None:
                        self._stop.wait(interval)
                    else:
                        pool.submit(self._execute_claimed, job, interval)

        def guarded_loop():
            try:
                loop()
            except Exception:
                return

        with self._worker_lock:
            if self._stop.is_set():
                raise RuntimeError("factory worker has been stopped")
            pollers = [
                ("watcher", self.poll_watcher_once, interval),
                ("github", self.poll_github_once, max(self._github_interval, interval)),
            ]
            if self.change_watcher is not None:
                pollers.append(("changes", self.change_watcher.run_nightly, 3600))
            for name, callback, delay in pollers:
                if name == "github" and not self._github_enabled:
                    continue
                thread = self._poll_threads.get(name)
                if thread is None or not thread.is_alive():
                    thread = threading.Thread(
                        target=poll, args=(callback, delay), daemon=True,
                        name=f"factory-{name}-poller",
                    )
                    self._poll_threads[name] = thread
                    thread.start()
            if self._worker_thread is None or not self._worker_thread.is_alive():
                self._worker_thread = threading.Thread(
                    target=guarded_loop, daemon=True, name="factory-queue-worker",
                )
                self._worker_thread.start()
            return self._worker_thread

    @property
    def worker_thread(self):
        return self._worker_thread

    @property
    def worker_threads(self):
        return {**self._poll_threads, "queue": self._worker_thread}

    def stop_worker(self, timeout=None):
        """Stop all loops and wait for active jobs and intake polls to finish."""
        self._stop.set()
        threads = list(self.worker_threads.values())
        deadline = None if timeout is None else time.monotonic() + timeout
        for thread in threads:
            if thread is not None and thread is not threading.current_thread():
                thread.join(None if deadline is None else max(0, deadline - time.monotonic()))
        return all(thread is None or not thread.is_alive() for thread in threads)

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
            queue_lane = "phone" if self._lane(job) == "phone" else None
            ticket = self.queue.enqueue(job, lane=queue_lane)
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
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        app.stop_worker()


if __name__ == "__main__":
    main()
