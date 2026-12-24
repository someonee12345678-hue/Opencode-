"""Focused opt-in panel poller tests without network or external files."""

import json
import io
import os
import shutil
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from panel.adapters.phone_node import PhoneNodeAdapter
from panel.controller import Controller
from panel.jobs import JobStore
from panel.phone_service import PhoneService, main, read_allowance
from panel.router import Router
from phone.node.bridge import BridgeError, HEARTBEAT
from phone.node import bridge as bridge_module
from phone.node.heartbeat import sign_heartbeat, verify_heartbeat


NOW = datetime(2026, 1, 2, 12, 0, tzinfo=timezone.utc)
BUDGET = {"daily_token_budget": 100, "daily_request_budget": 5, "used_tokens": 1,
          "used_requests": 1, "projected_tokens": 5, "reserve_tokens": 5}
PHONE = {"name": "phone", "provider": "phone-node", "target": "phone", "on": True,
         "kid_safe": False, "automatic": True, "backup": None,
         "capabilities": {"code": "ok", "scrape": "ok"}}


def job():
    return {"version": "adapter/1", "id": str(uuid4()), "kind": "scrape", "target": "phone",
            "privacy": "public", "payload": {}, "payload_ref": None, "priority": 1,
            "idempotency_key": str(uuid4()), "deadline": None, "approval": "none",
            "reply_to": "issue", "created": "2026-01-02T00:00:00Z"}


def snapshot():
    return {"as_of": NOW.isoformat(), "expires_at": (NOW + timedelta(minutes=1)).isoformat(),
            "lanes": {"phone": dict(BUDGET)}}


class Ledger:
    def __init__(self):
        self.records = []

    def append(self, **kwargs):
        self.records.append(kwargs)


class FakeController:
    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.router = Router([PHONE], Ledger())
        self.task = job()
        self.state = "queued"
        self.last = None
        self.called = 0

    def run_once(self, *, execute, allowance, legal, reconcile):
        self.called += 1
        self.execute = execute
        if self.state in {"queued", "blocked"}:
            self.last = self.router.route(self.task, execute=execute, allowance=allowance,
                                          legal=legal, reconcile_failures=True)
            self.state = {"stalled": "blocked"}.get(self.last["status"], self.last["status"])


class FakeAdapter:
    def __init__(self):
        self.bridge = type("Bridge", (), {"repo": "owner/private"})()
        self.calls = 0
        self.status = "queued"
        self.heartbeat_error = False
        self.reconciled = {"status": "queued"}
        self.reconcile_calls = 0

    def receive_heartbeat(self, controller, *, skip_duplicate):
        if not skip_duplicate or self.heartbeat_error:
            raise BridgeError("unavailable")

    def run(self, value):
        self.calls += 1
        return {"status": self.status, "retry_safe": self.status == "failed"}

    def reconcile(self, value):
        self.reconcile_calls += 1
        if isinstance(self.reconciled, Exception):
            raise self.reconciled
        return self.reconciled


class PhoneServiceTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(".phone-service-test-" + uuid4().hex)
        self.path.mkdir()
        self.addCleanup(shutil.rmtree, self.path)
        self.allowance = self.path / "allowance.json"
        self.controller = FakeController()
        self.addCleanup(self.controller.db.close)
        self.adapter = FakeAdapter()
        self.service = PhoneService(self.controller, self.adapter, self.allowance, clock=lambda: NOW)

    def write(self, data):
        self.allowance.write_text(json.dumps(data), encoding="utf-8")

    def test_missing_and_invalid_budget_fail_closed(self):
        self.assertFalse(self.service.tick())
        self.assertEqual(self.adapter.calls, 0)
        variants = []
        for field in ("used_tokens", "daily_token_budget", "reserve_tokens"):
            bad = snapshot()
            del bad["lanes"]["phone"][field]
            variants.append(bad)
        for field, value in (("used_tokens", True), ("used_requests", -1),
                             ("projected_tokens", 1.5)):
            bad = snapshot()
            bad["lanes"]["phone"][field] = value
            variants.append(bad)
        for observed, expires in ((NOW - timedelta(minutes=6), NOW + timedelta(minutes=1)),
                                  (NOW + timedelta(seconds=1), NOW + timedelta(minutes=1)),
                                  (NOW - timedelta(minutes=1), NOW)):
            bad = snapshot()
            bad.update(as_of=observed.isoformat(), expires_at=expires.isoformat())
            variants.append(bad)
        for bad in variants:
            self.write(bad)
            self.assertFalse(self.service.tick())
            self.assertEqual(self.adapter.calls, 0)
        self.allowance.write_text('{"as_of":1,"as_of":2}', encoding="utf-8")
        self.assertIsNone(read_allowance(self.allowance, NOW))

    def test_fresh_budget_executes_and_rereads_each_cycle(self):
        self.write(snapshot())
        self.assertTrue(self.service.tick())
        self.assertEqual(self.adapter.calls, 1)
        self.assertEqual(self.controller.state, "queued")
        self.assertTrue(self.service.tick())
        self.assertEqual(self.adapter.calls, 2)
        self.allowance.unlink()
        self.assertFalse(self.service.tick())
        self.assertEqual(self.adapter.calls, 2)

    def test_snapshot_claim_is_durable_and_single_job(self):
        self.write(snapshot())
        self.service.tick()
        first = self.controller.task
        self.controller.task = job()
        self.service = PhoneService(self.controller, self.adapter, self.allowance, clock=lambda: NOW)
        self.service.tick()
        self.assertEqual(self.adapter.calls, 1)
        self.assertEqual(self.controller.state, "blocked")
        self.controller.state = "queued"
        self.controller.task = first
        self.service.tick()
        self.assertEqual(self.adapter.calls, 2)

    def test_uncertain_result_does_not_retry_or_fallback(self):
        self.write(snapshot())
        self.adapter.status = "uncertain"
        self.service.tick()
        self.assertEqual(self.controller.state, "uncertain")
        self.service.tick()
        self.assertEqual(self.adapter.calls, 1)
        self.assertEqual(self.controller.execute({"name": "other"}, job())["status"], "uncertain")

    def test_explicit_fallback_requires_external_allowance(self):
        self.write(snapshot())
        backup = dict(PHONE, name="backup", provider="other")
        self.controller.router = Router([PHONE, backup], Ledger())
        self.adapter.status = "failed"
        calls = []

        def execute(lane, value):
            calls.append(lane["name"])
            return {"status": "done"}

        self.service = PhoneService(self.controller, self.adapter, self.allowance,
                                    clock=lambda: NOW, fallback_executor=execute)
        self.service.tick()
        self.assertEqual(calls, [])
        self.controller.state = "queued"
        self.service = PhoneService(self.controller, self.adapter, self.allowance, clock=lambda: NOW,
                                    fallback_executor=execute, fallback_allowance=lambda lane: BUDGET)
        self.service.tick()
        self.assertEqual(calls, ["backup"])
        self.assertEqual(self.controller.state, "done")

    def test_exhaustion_and_heartbeat_failure(self):
        data = snapshot()
        data["lanes"]["phone"]["used_requests"] = data["lanes"]["phone"]["daily_request_budget"]
        self.write(data)
        self.service.tick()
        self.assertEqual(self.adapter.calls, 0)
        self.adapter.heartbeat_error = True
        self.assertFalse(self.service.tick())
        self.assertEqual(self.controller.called, 2)

    def test_duplicate_heartbeat_does_not_refresh_and_invalid_is_not_suppressed(self):
        key = b"x" * 32
        heartbeat = {"node_id": "phone", "model_id": None, "tier": None, "queue_depth": 0,
                     "current_job": None, "power": None, "disk": None, "ram": None,
                     "last_error": None, "allowance_state": None, "sequence": 1,
                     "progress_version": 1}
        heartbeat["signature"] = sign_heartbeat(heartbeat, key)
        comments = [{"id": 1, "user": {"login": "owner"},
                     "issue_url": "https://api.github.com/repos/owner/private/issues/1",
                     "body": json.dumps(heartbeat) + "\n" + HEARTBEAT}]
        client = type("Client", (), {"get_comment": lambda self, repo, number: comments[0]})()
        bridge = type("Bridge", (), {
            "heartbeat_issue": 1, "owner": "owner", "repo": "owner/private", "client": client,
            "_verify": lambda self: None,
            "_issue": lambda self, number: None, "_comments": lambda self, number: comments,
        })()
        adapter = PhoneNodeAdapter.__new__(PhoneNodeAdapter)
        adapter.bridge = bridge
        with patch.object(bridge_module, "_REPO_ROOT", self.path.resolve() / "checkout"):
            adapter.state = bridge_module.State(self.path / "receiver")
        controller = Controller.__new__(Controller)
        controller.score_store = None
        controller.db = sqlite3.connect(":memory:")
        self.addCleanup(controller.db.close)
        controller.db.execute("CREATE TABLE nodes (id TEXT PRIMARY KEY, heartbeat TEXT, "
                              "seen TEXT, progress TEXT, progress_version INTEGER, sequence INTEGER)")
        controller.heartbeat_verifier = lambda value: verify_heartbeat(value, key)
        controller.clock = lambda: NOW
        controller._notified_stalls = set()
        with patch.object(bridge_module, "_REPO_ROOT", self.path.resolve() / "checkout"):
            self.assertTrue(adapter.receive_heartbeat(controller, skip_duplicate=True))
            before = controller.db.execute("SELECT seen FROM nodes").fetchone()
            controller.clock = lambda: NOW + timedelta(minutes=2)
            self.assertFalse(adapter.receive_heartbeat(controller, skip_duplicate=True))
            self.assertEqual(controller.db.execute("SELECT seen FROM nodes").fetchone(), before)
            changed = dict(heartbeat, signature="invalid")
            comments[0]["body"] = json.dumps(changed) + "\n" + HEARTBEAT
            with self.assertRaises(BridgeError):
                adapter.receive_heartbeat(controller, skip_duplicate=True)
            del changed["signature"]
            changed["queue_depth"] = 1
            changed["signature"] = sign_heartbeat(changed, key)
            comments[0]["body"] = json.dumps(changed) + "\n" + HEARTBEAT
            with self.assertRaises(BridgeError):
                adapter.receive_heartbeat(controller, skip_duplicate=True)

    def test_cli_wires_controller_bridge_and_key(self):
        config = {"bridge": {"repo": "owner/private", "owner": "owner",
                             "token_env": "TEST_TOKEN_NAME", "state_dir": "unused",
                             "heartbeat_issue": 1},
                  "heartbeat_key_env": "TEST_HEARTBEAT_NAME",
                  "allowance_file": str(self.allowance)}
        config_path = self.path / "config.json"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        with patch.dict(os.environ, {"TEST_HEARTBEAT_NAME": "x" * 32}), \
                patch("panel.phone_service.Bridge.from_config") as make_bridge, \
                patch("panel.phone_service.Controller") as make_controller, \
                patch("panel.phone_service.PhoneNodeAdapter"), \
                patch("panel.phone_service.PhoneService") as service:
            make_controller.return_value.state_dir = self.path
            service.return_value.tick.return_value = True
            self.assertEqual(main(["--config", str(config_path), "--state-dir", str(self.path),
                                   "--once"]), 0)
            make_bridge.assert_called_once_with(config["bridge"])
            kwargs = make_controller.call_args.kwargs
            self.assertEqual([lane["name"] for lane in kwargs["lanes"]], ["phone"])
            value = {"node_id": "phone"}
            value["signature"] = sign_heartbeat(value, b"x" * 32)
            self.assertTrue(kwargs["heartbeat_verifier"](value))
            make_controller.return_value.close.assert_called_once()

    def test_long_running_service_retries_redacted_tick_failures(self):
        config = {"bridge": {}, "allowance_file": str(self.allowance)}
        errors = io.StringIO()
        with patch("panel.phone_service._config", return_value=(config, b"x" * 32, 7)), \
                patch("panel.phone_service.Bridge.from_config"), \
                patch("panel.phone_service.Controller") as controller, \
                patch("panel.phone_service.PhoneNodeAdapter"), \
                patch("panel.phone_service.PhoneService") as service, \
                patch("panel.phone_service.time.sleep", side_effect=[None, KeyboardInterrupt]) as sleep, \
                redirect_stderr(errors):
            controller.return_value.state_dir = self.path
            service.return_value.tick.side_effect = [RuntimeError("sensitive content"), True]
            self.assertEqual(main(["--config", "unused", "--state-dir", str(self.path)]), 0)
            self.assertEqual(service.return_value.tick.call_count, 2)
            self.assertEqual(sleep.call_count, 2)
            self.assertTrue(all(call.args == (7,) for call in sleep.call_args_list))
            self.assertIn("phone service: cycle failed", errors.getvalue())
            self.assertNotIn("sensitive content", errors.getvalue())
            controller.return_value.close.assert_called_once()

    def test_once_returns_failure_for_tick_exception(self):
        config = {"bridge": {}, "allowance_file": str(self.allowance)}
        errors = io.StringIO()
        with patch("panel.phone_service._config", return_value=(config, b"x" * 32, 7)), \
                patch("panel.phone_service.Bridge.from_config"), \
                patch("panel.phone_service.Controller") as controller, \
                patch("panel.phone_service.PhoneNodeAdapter"), \
                patch("panel.phone_service.PhoneService") as service, \
                patch("panel.phone_service.time.sleep") as sleep, redirect_stderr(errors):
            controller.return_value.state_dir = self.path
            service.return_value.tick.side_effect = RuntimeError("sensitive content")
            self.assertEqual(main(["--config", "unused", "--state-dir", str(self.path), "--once"]), 1)
            sleep.assert_not_called()
            self.assertNotIn("sensitive content", errors.getvalue())
            controller.return_value.close.assert_called_once()


class PinnedPhoneTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(".phone-pin-test-" + uuid4().hex)
        self.path.mkdir()
        self.addCleanup(shutil.rmtree, self.path)
        self.allowance = self.path / "allowance.json"
        self.allowance.write_text(json.dumps(snapshot()), encoding="utf-8")
        self.controller = Controller.__new__(Controller)
        self.controller.score_store = None
        self.controller.shared_job_store = None
        job_dir = tempfile.TemporaryDirectory()
        self.addCleanup(job_dir.cleanup)
        self.controller.job_store = JobStore(Path(job_dir.name) / "jobs.sqlite3")
        self.addCleanup(self.controller.job_store.close)
        self.controller.db = sqlite3.connect(":memory:")
        self.addCleanup(self.controller.db.close)
        self.controller.db.execute(
            "CREATE TABLE jobs (id TEXT PRIMARY KEY, idempotency_key TEXT UNIQUE, envelope TEXT, "
            "state TEXT, lane TEXT, created TEXT, progress TEXT, approved INTEGER DEFAULT 0, result TEXT, "
            "takeover_lane TEXT, handoff_note TEXT, requested_by TEXT, approval_effect TEXT)"
        )
        # Mirrors Controller.__init__'s flow policy table, which run_queue reads.
        self.controller.db.execute(
            "CREATE TABLE flow_job_policy (job_id TEXT PRIMARY KEY, classification TEXT NOT NULL, "
            "declared_engine INTEGER NOT NULL DEFAULT 0, declared_job_legal INTEGER NOT NULL DEFAULT 0, "
            "requested_lane TEXT, retry_safe INTEGER NOT NULL DEFAULT 0)"
        )
        self.backup = dict(PHONE, name="backup", provider="other", target="panel")
        self.controller.lanes = [PHONE, self.backup]
        self.controller.router = Router(self.controller.lanes, Ledger())
        self.controller.meters = {}
        self.controller.clock = lambda: NOW
        self.controller.notifier = None
        self.controller._notified_stalls = set()
        self.node_status = "green"
        self.controller.nodes = lambda: {"phone": {"status": self.node_status}}
        self.controller.run_once = lambda **kwargs: self.controller.run_queue(**kwargs)
        self.adapter = FakeAdapter()
        self.backup_calls = []
        self.service = PhoneService(
            self.controller, self.adapter, self.allowance, clock=lambda: NOW,
            fallback_executor=lambda lane, value: self.backup_calls.append(lane["name"])
            or {"status": "done"},
            fallback_allowance=lambda lane: dict(BUDGET))
        value = job()
        value["target"] = "any"
        self.controller.submit(value)
        self.service.tick()
        self.assertEqual(self.state(), ("queued", "phone"))
        self.assertEqual(self.adapter.calls, 1)

    def state(self):
        return self.controller.db.execute("SELECT state,lane FROM jobs").fetchone()

    def test_stale_heartbeat_and_unknown_allowance_still_reconcile(self):
        self.node_status = "grey"
        self.allowance.unlink()
        self.service.tick()
        self.assertEqual(self.state(), ("queued", "phone"))
        self.assertEqual(self.adapter.reconcile_calls, 1)
        self.assertEqual(self.adapter.calls, 1)
        self.assertEqual(self.backup_calls, [])
        self.adapter.reconciled = {"status": "done"}
        self.service.tick()
        self.assertEqual(self.state(), ("done", "phone"))
        self.assertEqual(self.adapter.calls, 1)
        self.assertEqual(self.backup_calls, [])

    def test_unknown_allowance_does_not_bypass_healthy_phone(self):
        self.allowance.unlink()
        self.service.tick()
        self.assertEqual(self.state(), ("queued", "phone"))
        self.assertEqual(self.backup_calls, [])
        self.assertEqual(self.adapter.reconcile_calls, 1)

    def test_verified_safe_failure_allows_policy_checked_fallback_once(self):
        self.node_status = "grey"
        self.allowance.unlink()
        self.adapter.reconciled = {"status": "failed", "retry_safe": True}
        self.service.tick()
        self.assertEqual(self.state(), ("done", "backup"))
        self.assertEqual(self.backup_calls, ["backup"])
        self.assertEqual(self.adapter.calls, 1)
        self.service.tick()
        self.assertEqual(self.backup_calls, ["backup"])

    def test_unavailable_or_unsafe_reconciliation_never_falls_back(self):
        self.node_status = "grey"
        alerts = []
        self.controller.notifier = alerts.extend
        self.adapter.reconciled = RuntimeError("unavailable")
        self.service.tick()
        self.assertEqual(self.state(), ("uncertain", "phone"))
        self.assertEqual(self.backup_calls, [])
        self.assertEqual(alerts[0]["error"], "phone_reconciliation_uncertain")
        self.assertEqual(self.controller.db.execute("SELECT result FROM jobs").fetchone()[0],
                         "phone_reconciliation_uncertain")
        self.service.tick()
        self.assertEqual(self.adapter.reconcile_calls, 1)

    def test_transient_reconciliation_is_reported_then_retried_read_only(self):
        self.node_status = "grey"
        self.allowance.unlink()
        alerts = []
        self.controller.notifier = alerts.extend
        self.adapter.reconciled = {"status": "queued", "error": "bridge_reconciliation_unavailable"}
        self.service.tick()
        self.service.tick()
        self.assertEqual(self.state(), ("queued", "phone"))
        self.assertEqual(self.controller.db.execute("SELECT result FROM jobs").fetchone()[0],
                         "bridge_reconciliation_unavailable")
        self.assertEqual([alert["error"] for alert in alerts], ["bridge_reconciliation_unavailable"])
        self.assertEqual(self.adapter.calls, 1)
        self.assertEqual(self.adapter.reconcile_calls, 2)
        self.assertEqual(self.backup_calls, [])
        self.adapter.reconciled = {"status": "done"}
        self.service.tick()
        self.assertEqual(self.state(), ("done", "phone"))
        self.assertEqual(self.adapter.calls, 1)

    def test_heartbeat_error_still_reconciles_and_allows_safe_backup(self):
        self.node_status = "grey"
        self.adapter.heartbeat_error = True
        self.adapter.reconciled = {"status": "failed", "retry_safe": True}
        self.assertFalse(self.service.tick())
        self.assertEqual(self.adapter.reconcile_calls, 1)
        self.assertEqual(self.state(), ("done", "backup"))
        self.assertEqual(self.backup_calls, ["backup"])

    def test_no_reconciler_remains_pinned(self):
        self.node_status = "grey"
        self.controller.run_queue(execute=lambda *_: self.fail("unexpected execution"),
                                  allowance=lambda _: BUDGET)
        self.assertEqual(self.state(), ("queued", "phone"))

    def test_selection_without_execution_does_not_create_a_pin(self):
        self.controller.db.execute("DELETE FROM jobs")
        self.controller.db.commit()
        value = job()
        value["target"] = "any"
        self.controller.submit(value)
        self.controller.run_queue()
        self.assertEqual(self.state(), ("queued", None))
        refreshed = snapshot()
        refreshed["as_of"] = (NOW - timedelta(seconds=1)).isoformat()
        self.allowance.write_text(json.dumps(refreshed), encoding="utf-8")
        self.service.tick()
        self.assertEqual(self.state(), ("queued", "phone"))
        self.assertEqual(self.adapter.calls, 2)
        self.assertEqual(self.adapter.reconcile_calls, 0)

    def test_non_phone_selection_without_execution_keeps_its_lane(self):
        self.controller.db.execute("DELETE FROM jobs")
        self.controller.db.commit()
        value = job()
        value["target"] = "any"
        self.controller.submit(value)
        self.node_status = "grey"
        self.controller.run_queue()
        self.assertEqual(self.state(), ("queued", "backup"))


if __name__ == "__main__":
    unittest.main()
