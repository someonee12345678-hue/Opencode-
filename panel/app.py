"""Single-process launcher for the local builder panel services."""

import argparse
import copy
import json
import math
import os
import queue
import signal
import stat
import sys
import threading
import time
from concurrent.futures import Future
from http.server import HTTPServer
from pathlib import Path
from urllib.parse import urlsplit

_REPOSITORY = Path(__file__).resolve().parents[1]
_FACTORY_CORE = _REPOSITORY / "factory" / "core"
if str(_FACTORY_CORE) not in sys.path:
    sys.path.insert(0, str(_FACTORY_CORE))
_existing_factory = sys.modules.get("factory")
if (_existing_factory is not None
        and getattr(_existing_factory, "__file__", None) is None
        and any(Path(item).resolve() == _REPOSITORY / "factory"
                for item in getattr(_existing_factory, "__path__", ()))):
    sys.modules.pop("factory", None)

from panel.api import PanelData, create_server
from panel.controller import Controller
from panel.flow_runner import FlowRunner


_MAX_CONFIG_BYTES = 1024 * 1024
_LOOPBACK = {"localhost", "127.0.0.1"}


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate configuration key")
        value[key] = item
    return value


def _default_factory_settings(state_dir):
    root = Path(state_dir) / "factory"
    data = root / "data"
    return {
        "chatbot": {"adapter": "mock"},
        "telephony": {"adapter": "mock"},
        "storage": {
            "ledger": str(data / "ledger.jsonl"),
            "fingerprints": str(data / "fingerprints.json"),
            "queue": str(data / "queue.json"),
            "lane_registry": str(data / "lane-registry.json"),
        },
        "publish": {"artifacts": str(data / "artifacts")},
        "github": {"enabled": False},
        "github_lane": {"enabled": False},
        "watcher": {
            "inbox": str(data / "inbox"),
            "processed": str(data / "processed"),
            "quarantine": str(data / "quarantine"),
            "debounce_seconds": 0.2,
        },
        "sandbox": {"allow_host_exec": False},
        "workers": {"lane_caps": {"local": 1, "github": 1, "phone": 1}},
        "server": {"host": "127.0.0.1", "port": 8085},
    }


def default_config(state_dir):
    return {
        "panel": {"host": "127.0.0.1", "port": 8765},
        "controller": {"poll_seconds": 1, "restart_backoff_seconds": 0.25,
                       "stall_after_failures": 3},
        "factory": {
            "enabled": True,
            "server": {"host": "127.0.0.1", "port": 8085},
            "webhook": {"enabled": False},
            "settings": _default_factory_settings(state_dir),
        },
        "phone": {"enabled": False},
    }


def _secure_directory(path):
    candidate = Path(path).expanduser()
    if candidate.is_symlink():
        raise ValueError("state directory must not be a symlink")
    created = False
    try:
        candidate.mkdir(mode=0o700, parents=True, exist_ok=False)
        created = True
    except FileExistsError:
        pass
    resolved = candidate.resolve()
    if resolved == _REPOSITORY or resolved.is_relative_to(_REPOSITORY):
        raise ValueError("state directory must be outside the repository")
    if not resolved.is_dir():
        raise ValueError("state path must be a directory")
    info = resolved.stat()
    if hasattr(os, "getuid") and info.st_uid != os.getuid():
        raise ValueError("state directory must be owned by this user")
    if created:
        os.chmod(resolved, 0o700)
    elif stat.S_IMODE(info.st_mode) & 0o077:
        raise ValueError("state directory must have private permissions")
    return resolved


def _read_config(path):
    config_path = Path(path).expanduser()
    if config_path.is_symlink():
        raise ValueError("configuration file must not be a symlink")
    with config_path.open("rb") as source:
        raw = source.read(_MAX_CONFIG_BYTES + 1)
    if len(raw) > _MAX_CONFIG_BYTES:
        raise ValueError("configuration file is too large")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    if not isinstance(data, dict):
        raise ValueError("configuration must be a JSON object")
    return data


def _load_settings(state_dir, config_path=None, config=None):
    state_dir = _secure_directory(state_dir)
    chosen_path = Path(config_path).expanduser() if config_path else state_dir / "config.json"
    if chosen_path.is_symlink():
        raise ValueError("configuration file must not be a symlink")
    chosen_resolved = chosen_path.resolve()
    if chosen_resolved == _REPOSITORY or chosen_resolved.is_relative_to(_REPOSITORY):
        raise ValueError("configuration file must be outside the repository")
    created = False
    if config is not None:
        if not isinstance(config, dict):
            raise ValueError("configuration must be an object")
        data = copy.deepcopy(config)
    elif chosen_path.exists():
        data = _read_config(chosen_path)
    else:
        data = default_config(state_dir)
        chosen_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(chosen_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as output:
                json.dump(data, output, indent=2)
                output.write("\n")
        except Exception:
            try:
                os.unlink(chosen_path)
            except OSError:
                pass
            raise
        created = True
    return state_dir, chosen_resolved, data, created


def _port(value, label):
    if type(value) is not int or not 0 <= value <= 65535:
        raise ValueError(f"{label} port must be an integer from 0 to 65535")
    return value


def _loopback_host(value, label):
    if not isinstance(value, str) or value not in _LOOPBACK:
        raise ValueError(f"{label} host must be localhost or 127.0.0.1")
    return value


def _private_path(path, root, label):
    candidate = Path(path).expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate
    candidate = candidate.resolve()
    if candidate == _REPOSITORY or candidate.is_relative_to(_REPOSITORY):
        raise ValueError(f"{label} must be outside the repository")
    return str(candidate)


def _factory_server_classes():
    from factory.server import FactoryApp, make_handler
    return FactoryApp, make_handler


def _factory_settings(config, state_dir, environ=None):
    environ = os.environ if environ is None else environ
    factory = config.get("factory", {})
    if not isinstance(factory, dict):
        raise ValueError("factory settings must be an object")
    settings = factory.get("settings")
    if settings is None:
        settings = _default_factory_settings(state_dir)
    if not isinstance(settings, dict):
        raise ValueError("factory settings must be an object")
    settings = copy.deepcopy(settings)
    root = state_dir / "factory"
    storage = settings.setdefault("storage", {})
    if not isinstance(storage, dict):
        raise ValueError("factory storage settings must be an object")
    for key, default in {
        "ledger": root / "data" / "ledger.jsonl",
        "fingerprints": root / "data" / "fingerprints.json",
        "queue": root / "data" / "queue.json",
        "lane_registry": root / "data" / "lane-registry.json",
    }.items():
        storage[key] = _private_path(storage.get(key, default), root, f"factory {key}")
    publish = settings.setdefault("publish", {})
    if not isinstance(publish, dict):
        raise ValueError("factory publish settings must be an object")
    publish["artifacts"] = _private_path(
        publish.get("artifacts", root / "data" / "artifacts"), root, "factory artifacts",
    )
    watcher = settings.setdefault("watcher", {})
    if not isinstance(watcher, dict):
        raise ValueError("factory watcher settings must be an object")
    for key in ("inbox", "processed", "quarantine"):
        watcher[key] = _private_path(
            watcher.get(key, root / "data" / key), root, f"factory watcher {key}",
        )
    for key in ("github", "github_lane"):
        if key not in settings:
            settings[key] = {}
        if not isinstance(settings[key], dict):
            raise ValueError(f"factory {key} settings must be an object")
        settings[key]["enabled"] = settings[key].get("enabled", False) is True
    settings["server"] = {
        "host": _loopback_host(factory.get("server", {}).get("host", "127.0.0.1"),
                               "factory"),
        "port": _port(factory.get("server", {}).get("port", 8085), "factory"),
    }
    webhook = factory.get("webhook", {})
    if not isinstance(webhook, dict):
        raise ValueError("factory webhook settings must be an object")
    webhook_enabled = webhook.get("enabled", False) is True
    secret_name = webhook.get("secret_env", "FACTORY_WEBHOOK_SECRET")
    if (not isinstance(secret_name, str) or not secret_name
            or len(environ.get(secret_name, "").encode("utf-8")) < 32):
        webhook_enabled = False
    telephony = settings.setdefault("telephony", {})
    if not isinstance(telephony, dict):
        raise ValueError("factory telephony settings must be an object")
    telephony["webhook_secret"] = environ.get(secret_name, "") if webhook_enabled else ""
    return settings, webhook_enabled


class PanelApplication:
    """Own the local services, their restart loops, and their shared live view."""

    def __init__(self, state_dir=None, *, config_path=None, config=None, environ=None):
        self.environ = os.environ if environ is None else environ
        if state_dir is None:
            state_dir = _default_state_dir(self.environ)
        self.state_dir, self.config_path, self.config, self.config_created = _load_settings(
            state_dir, config_path=config_path, config=config,
        )
        controller_state = self.environ.get("PANEL_CONTROLLER_STATE_DIR")
        self.controller_state_dir = (
            _secure_directory(controller_state) if controller_state else self.state_dir
        )
        self.stop_event = threading.Event()
        self._data_lock = threading.RLock()
        self._commands = queue.Queue()
        self._owner_thread_id = None
        self._controller_failures = 0
        self._factory_failures = 0
        self._controller = None
        self.flow_runner = None
        self.phone_service = None
        self.factory_app = None
        self.factory_server = None
        self.api_server = None
        self._threads = {}
        self._started = False
        self._stopping = False
        panel = self.config.get("panel", {})
        if not isinstance(panel, dict):
            raise ValueError("panel settings must be an object")
        self.panel_host = _loopback_host(panel.get("host", "127.0.0.1"), "panel")
        self.panel_port = _port(panel.get("port", 8765), "panel")
        configured_port = self.environ.get("PANEL_PORT")
        if configured_port is None:
            configured_port = self.environ.get("PANEL_API_PORT")
        if configured_port is not None:
            if not isinstance(configured_port, str) or not configured_port.isdecimal():
                raise ValueError("PANEL_PORT must be an integer from 0 to 65535")
            self.panel_port = _port(int(configured_port), "panel")
        controller = self.config.get("controller", {})
        if not isinstance(controller, dict):
            raise ValueError("controller settings must be an object")
        self.poll_seconds = controller.get("poll_seconds", 1)
        self.phone_poll_seconds = self.poll_seconds
        self.restart_backoff = controller.get("restart_backoff_seconds", 0.25)
        self.stall_after = controller.get("stall_after_failures", 3)
        self.recovery_stable_seconds = controller.get(
            "stable_recovery_seconds", max(1.0, float(self.poll_seconds) * 2)
        )
        if (type(self.poll_seconds) not in (int, float)
                or not math.isfinite(self.poll_seconds) or not 0 < self.poll_seconds <= 3600
                or type(self.restart_backoff) not in (int, float)
                or not math.isfinite(self.restart_backoff) or not 0 < self.restart_backoff <= 30
                or type(self.recovery_stable_seconds) not in (int, float)
                or not math.isfinite(self.recovery_stable_seconds)
                or not 0 < self.recovery_stable_seconds <= 3600
                or type(self.stall_after) is not int or not 1 <= self.stall_after <= 100):
            raise ValueError("invalid controller recovery settings")
        self.data = PanelData(
            ledger_path=self.controller_state_dir / "routing.jsonl",
            controller_state_dir=self.controller_state_dir,
        )
        for component in ("controller", "flow_runner", "factory", "phone_service"):
            self.data.set_component_health(component, "restarting", 0)

    def _set_health(self, component, state, failures):
        self.data.set_component_health(component, state, failures)

    def dispatch(self, callback, timeout=30):
        if not callable(callback):
            raise ValueError("dispatcher callback must be callable")
        if threading.get_ident() == self._owner_thread_id:
            return callback()
        if self.stop_event.is_set():
            raise RuntimeError("panel controller is stopping")
        future = Future()
        self._commands.put((callback, future))
        try:
            return future.result(timeout=timeout)
        except TimeoutError:
            future.cancel()
            raise RuntimeError("panel controller dispatch timed out") from None

    def _resolve_commands(self):
        while True:
            try:
                callback, future = self._commands.get_nowait()
            except queue.Empty:
                return
            if not future.set_running_or_notify_cancel():
                continue
            try:
                future.set_result(callback())
            except BaseException as exc:
                future.set_exception(exc)

    def _reject_pending_commands(self):
        while True:
            try:
                _callback, future = self._commands.get_nowait()
            except queue.Empty:
                return
            if not future.done():
                future.set_exception(RuntimeError("panel controller restarted"))

    def _controller_owner_loop(self):
        controller = None
        runner = None
        self._owner_thread_id = threading.get_ident()
        try:
            controller = Controller(
                self.controller_state_dir,
                status_path=self.controller_state_dir / "status.md",
            )
            runner = FlowRunner(self.controller_state_dir / "flows", controller)
            with self._data_lock:
                self._controller = controller
                self.flow_runner = runner
                self.phone_service = self._make_phone_service(controller)
                if self.api_server is not None:
                    self.api_server.flow_runner = runner
                initial_state = (
                    "stalled" if self._controller_failures >= self.stall_after
                    else "restarting"
                )
                self._set_health("controller", initial_state, self._controller_failures)
                self._set_health("flow_runner", initial_state, self._controller_failures)
                if self.phone_service is None:
                    self._set_health("phone_service", "disabled", 0)
                else:
                    self._set_health("phone_service", initial_state, self._controller_failures)
            cycle_seconds = (
                self.phone_poll_seconds if self.phone_service is not None
                else self.poll_seconds
            )
            next_cycle = 0.0
            recovered_at = None
            while not self.stop_event.is_set():
                self._resolve_commands()
                now = time.monotonic()
                if now >= next_cycle:
                    if self.phone_service is not None:
                        self.phone_service.tick()
                    else:
                        controller.run_once()
                    self._refresh_live_data(controller)
                    if recovered_at is None:
                        recovered_at = time.monotonic()
                    if time.monotonic() - recovered_at >= max(
                            self.recovery_stable_seconds, 1.0):
                        self._controller_failures = 0
                        self._set_health("controller", "running", 0)
                        self._set_health("flow_runner", "running", 0)
                        if self.phone_service is not None:
                            self._set_health("phone_service", "running", 0)
                    next_cycle = time.monotonic() + cycle_seconds
                self.stop_event.wait(min(0.1, max(0.01, next_cycle - time.monotonic())))
        finally:
            self._reject_pending_commands()
            with self._data_lock:
                self._controller = None
                self.flow_runner = None
                self.phone_service = None
                if self.api_server is not None:
                    self.api_server.flow_runner = None
            if runner is not None:
                try:
                    runner.close()
                finally:
                    if controller is not None:
                        controller.close()
            elif controller is not None:
                controller.close()
            self._owner_thread_id = None

    def _make_phone_service(self, controller):
        phone = self.config.get("phone", {})
        if not isinstance(phone, dict):
            raise ValueError("phone settings must be an object")
        if phone.get("enabled") is not True:
            return None
        from panel.adapters.phone_node import PhoneNodeAdapter
        from panel.phone_service import PhoneService
        from phone.node.bridge import Bridge
        from phone.node.heartbeat import verify_heartbeat

        phone_config = phone.get("settings")
        if not isinstance(phone_config, dict):
            raise ValueError("enabled phone service requires phone settings")
        key_name = phone_config.get("heartbeat_key_env")
        allowance_file = phone_config.get("allowance_file")
        bridge_config = phone_config.get("bridge")
        interval = phone_config.get("poll_seconds", 30)
        if (not isinstance(key_name, str) or not key_name
                or not isinstance(allowance_file, str) or not allowance_file
                or not isinstance(bridge_config, dict)
                or not bridge_config.get("heartbeat_issue")
                or type(interval) not in (int, float) or not math.isfinite(interval)
                or not 0 < interval <= 3600):
            raise ValueError("invalid phone service settings")
        key = self.environ.get(key_name, "").encode("utf-8")
        if len(key) < 32:
            raise ValueError("phone heartbeat key is unavailable")
        self.phone_poll_seconds = interval
        controller.heartbeat_verifier = lambda heartbeat: verify_heartbeat(heartbeat, key)
        bridge = Bridge.from_config(bridge_config)
        adapter = PhoneNodeAdapter(
            "phone", controller.router.ledger, bridge=bridge,
            state_dir=self.state_dir / "phone-bridge",
        )
        return PhoneService(
            controller, adapter, allowance_file,
            clock=controller.clock,
        )

    @staticmethod
    def _api_status(status):
        return {
            "approval": "waiting",
            "denied": "failed",
            "selected": "queued",
            "manual": "waiting",
            "blocked": "stalled",
            "uncertain": "stalled",
        }.get(status, status if status in {
            "queued", "running", "waiting", "done", "failed", "stalled",
        } else "waiting")

    def _refresh_live_data(self, controller):
        jobs = []
        approvals = []
        for job_id, state, lane, created, encoded in controller.db.execute(
                "SELECT id,state,lane,created,envelope FROM jobs ORDER BY created,id"):
            try:
                envelope = json.loads(encoded)
            except (TypeError, ValueError):
                envelope = {}
            item = {
                "job_id": job_id,
                "lane": lane or "unassigned",
                "privacy": envelope.get("privacy", "unknown"),
                "status": self._api_status(state),
                "queued_at": created,
            }
            jobs.append(item)
            if state == "approval":
                approvals.append({
                    "id": job_id,
                    "kind": envelope.get("kind", "approval"),
                    "privacy": envelope.get("privacy", "unknown"),
                    "status": "pending",
                    "requested_at": created,
                })
        nodes = []
        for node_id, node in controller.nodes().items():
            heartbeat = node.get("heartbeat") or {}
            nodes.append({
                **heartbeat,
                "node_id": node_id,
                "model_id": heartbeat.get("model_id"),
                "last_seen": node.get("last_seen"),
                "queue_depth": heartbeat.get("queue_depth", 0),
                "current_job": heartbeat.get("current_job"),
            })
        factory = self.factory_app
        if factory is not None:
            for item in factory.queue.snapshot():
                jobs.append(item)
        self.data.set_nodes(nodes)
        self.data.set_queue(jobs[-1000:])
        self.data.set_approvals(approvals)

    def _controller_supervisor(self):
        while not self.stop_event.is_set():
            def run():
                try:
                    self._controller_owner_loop()
                except Exception:
                    return

            owner = threading.Thread(target=run, daemon=True, name="panel-controller-owner")
            self._threads["controller_owner"] = owner
            owner.start()
            while owner.is_alive() and not self.stop_event.is_set():
                owner.join(0.1)
            if self.stop_event.is_set():
                owner.join()
                break
            self._controller_failures += 1
            failures = self._controller_failures
            state = "stalled" if failures >= self.stall_after else "restarting"
            self._set_health("controller", state, failures)
            self._set_health("flow_runner", state, failures)
            if self.config.get("phone", {}).get("enabled") is True:
                self._set_health("phone_service", state, failures)
            self._reject_pending_commands()
            delay = min(self.restart_backoff * (2 ** min(failures - 1, 6)), 30)
            self.stop_event.wait(delay)

    def _factory_component(self, app, webhook_enabled):
        _factory_app, make_handler = _factory_server_classes()
        handler = make_handler(app)
        if not webhook_enabled:
            class ClosedWebhookHandler(handler):
                def do_POST(self):
                    if urlsplit(self.path).path == "/webhook":
                        self._reply(404, {"error": "not found"})
                        return
                    super().do_POST()

            handler = ClosedWebhookHandler
        return handler

    def _run_factory(self):
        FactoryApp, _make_handler = _factory_server_classes()
        settings, webhook_enabled = _factory_settings(
            self.config, self.state_dir, environ=self.environ,
        )
        app = FactoryApp(settings)
        self.factory_app = app
        server_config = settings["server"]
        server = HTTPServer(
            (server_config["host"], server_config["port"]),
            self._factory_component(app, webhook_enabled),
        )
        self.factory_server = server
        server_thread = None
        recovered_at = None
        clean = True
        try:
            app.start_worker()

            def serve():
                try:
                    server.serve_forever(poll_interval=0.1)
                except Exception:
                    return

            server_thread = threading.Thread(
                target=serve, daemon=True, name="factory-http",
            )
            server_thread.start()
            while not self.stop_event.is_set():
                if not server_thread.is_alive():
                    raise RuntimeError("factory server stopped")
                threads = app.worker_threads
                dead = [name for name, thread in threads.items()
                        if thread is not None and not thread.is_alive()]
                if dead:
                    recovered_at = None
                    self._factory_failures += 1
                    state = ("stalled" if self._factory_failures >= self.stall_after
                             else "restarting")
                    self._set_health("factory", state, self._factory_failures)
                    app.start_worker()
                    self.stop_event.wait(
                        min(self.restart_backoff
                            * (2 ** min(self._factory_failures - 1, 6)), 30))
                else:
                    if recovered_at is None:
                        recovered_at = time.monotonic()
                    if time.monotonic() - recovered_at >= max(
                            self.recovery_stable_seconds, 1.0):
                        self._factory_failures = 0
                        self._set_health("factory", "running", 0)
                    else:
                        state = ("stalled" if self._factory_failures >= self.stall_after
                                 else "restarting")
                        self._set_health("factory", state, self._factory_failures)
                    self.stop_event.wait(0.1)
        finally:
            clean = app.stop_worker()
            if server_thread is not None and server_thread.is_alive():
                server.shutdown()
                server_thread.join()
            server.server_close()
            self.factory_app = None
            self.factory_server = None
        if not clean:
            raise RuntimeError("factory worker threads did not stop")

    def _factory_supervisor(self):
        while not self.stop_event.is_set():
            try:
                self._run_factory()
                if self.stop_event.is_set():
                    break
                raise RuntimeError("factory supervisor returned")
            except Exception:
                if self.stop_event.is_set():
                    break
                self._factory_failures += 1
                failures = self._factory_failures
                self._set_health(
                    "factory", "stalled" if failures >= self.stall_after else "restarting",
                    failures,
                )
                self.stop_event.wait(
                    min(self.restart_backoff * (2 ** min(failures - 1, 6)), 30))

    def _api_supervisor(self):
        failures = 0
        while not self.stop_event.is_set():
            try:
                self.api_server.serve_forever(poll_interval=0.1)
                if self.stop_event.is_set():
                    break
                raise RuntimeError("panel API stopped")
            except Exception:
                if self.stop_event.is_set():
                    break
                failures += 1
                self._set_health(
                    "panel_api", "stalled" if failures >= self.stall_after else "restarting",
                    failures,
                )
                self.stop_event.wait(
                    min(self.restart_backoff * (2 ** min(failures - 1, 6)), 30))

    def start(self):
        if self._started:
            return self
        if self.stop_event.is_set():
            raise RuntimeError("panel application cannot be restarted after shutdown")
        self._started = True
        self._set_health("panel_api", "restarting", 0)
        controller_thread = threading.Thread(
            target=self._controller_supervisor, daemon=True, name="panel-controller-supervisor",
        )
        self._threads["controller_supervisor"] = controller_thread
        controller_thread.start()
        try:
            self.api_server = create_server(
                host=self.panel_host,
                port=self.panel_port,
                data=self.data,
                write_token=self.environ.get("PANEL_WRITE_TOKEN"),
                flow_state_dir=self.state_dir / "flows",
                flow_runner=self.flow_runner,
                flow_dispatcher=self.dispatch,
            )
            self.panel_port = self.api_server.server_address[1]
            self._set_health("panel_api", "running", 0)
            api_thread = threading.Thread(
                target=self._api_supervisor, daemon=True, name="panel-api",
            )
            self._threads["api"] = api_thread
            api_thread.start()
            factory = self.config.get("factory", {})
            if factory.get("enabled", True) is True:
                thread = threading.Thread(
                    target=self._factory_supervisor, daemon=True, name="panel-factory-supervisor",
                )
                self._threads["factory_supervisor"] = thread
                thread.start()
            else:
                self._set_health("factory", "disabled", 0)
            return self
        except Exception:
            self.stop()
            raise

    def stop(self, timeout=15):
        if self._stopping:
            return True
        self._stopping = True
        self.stop_event.set()
        if self.api_server is not None:
            try:
                self.api_server.shutdown()
            except (RuntimeError, OSError):
                pass
        deadline = time.monotonic() + timeout
        for thread in tuple(self._threads.values()):
            if thread is not threading.current_thread():
                thread.join(max(0, deadline - time.monotonic()))
        if self.api_server is not None:
            self.api_server.server_close()
            self.api_server = None
        return all(not thread.is_alive() for thread in self._threads.values())

    close = stop

    def run_forever(self):
        self.start()
        try:
            while not self.stop_event.wait(1):
                pass
        finally:
            self.stop()


def _default_state_dir(environ=None):
    environ = os.environ if environ is None else environ
    override = environ.get("PANEL_STATE_DIR") or environ.get("PANEL_CONTROLLER_STATE_DIR")
    if override:
        return Path(override).expanduser()
    root = Path(environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
    return root / "opencode-panel"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the unified local builder panel")
    parser.add_argument("--state-dir")
    parser.add_argument("--config")
    args = parser.parse_args(argv)
    app = None
    stopping = threading.Event()

    def request_stop(_signum, _frame):
        stopping.set()

    try:
        app = PanelApplication(args.state_dir, config_path=args.config)
        previous_int = signal.signal(signal.SIGINT, request_stop)
        previous_term = signal.signal(signal.SIGTERM, request_stop)
        try:
            if app.config_created:
                print(f"panel: created configuration at {app.config_path}", file=sys.stderr)
            app.start()
            print(f"panel listening at http://127.0.0.1:{app.panel_port}/", flush=True)
            while not stopping.wait(1):
                pass
        finally:
            signal.signal(signal.SIGINT, previous_int)
            signal.signal(signal.SIGTERM, previous_term)
            app.stop()
        return 0
    except KeyboardInterrupt:
        if app is not None:
            app.stop()
        return 0
    except Exception:
        if app is not None:
            app.stop()
        print("panel: startup or service failure", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
