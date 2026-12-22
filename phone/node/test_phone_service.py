"""Focused opt-in panel poller tests without network or external files."""

import json
import io
import os
import shutil
import sqlite3
import unittest
from datetime import datetime, timedelta, timezone
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from panel.adapters.phone_node import PhoneNodeAdapter
from panel.controller import Controller
from panel.phone_service import PhoneService, main, read_allowance
from panel.router import Router
from phone.node.bridge import BridgeError, HEARTBEAT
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
    def append(self, **kwargs):
        pass


class FakeController:
    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.router = Router([PHONE], Ledger())
        self.task = job()
        self.state = "queued"
        self.last = None
        self.called = 0

    def run_once(self, *, execute, allowance, legal):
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

    def receive_heartbeat(self, controller, *, skip_duplicate):
        if not skip_duplicate or self.heartbeat_error:
            raise BridgeError("unavailable")

    def run(self, value):
        self.calls += 1
        return {"status": self.status, "retry_safe": self.status == "failed"}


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
        self.assertEqual(self.controller.state, "uncertain")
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
        with self.assertRaises(BridgeError):
            self.service.tick()
        self.assertEqual(self.controller.called, 1)

    def test_duplicate_heartbeat_does_not_refresh_and_invalid_is_not_suppressed(self):
        key = b"x" * 32
        heartbeat = {"node_id": "phone", "model_id": None, "tier": None, "queue_depth": 0,
                     "current_job": None, "power": None, "disk": None, "ram": None,
                     "last_error": None, "allowance_state": None, "sequence": 1,
                     "progress_version": 1}
        heartbeat["signature"] = sign_heartbeat(heartbeat, key)
        comments = [{"id": 1, "user": {"login": "owner"},
                     "body": json.dumps(heartbeat) + "\n" + HEARTBEAT}]
        bridge = type("Bridge", (), {
            "heartbeat_issue": 1, "owner": "owner", "_verify": lambda self: None,
            "_issue": lambda self, number: None, "_comments": lambda self, number: comments,
        })()
        adapter = PhoneNodeAdapter.__new__(PhoneNodeAdapter)
        adapter.bridge = bridge
        controller = Controller.__new__(Controller)
        controller.db = sqlite3.connect(":memory:")
        self.addCleanup(controller.db.close)
        controller.db.execute("CREATE TABLE nodes (id TEXT PRIMARY KEY, heartbeat TEXT, "
                              "seen TEXT, progress TEXT, progress_version INTEGER, sequence INTEGER)")
        controller.heartbeat_verifier = lambda value: verify_heartbeat(value, key)
        controller.clock = lambda: NOW
        controller._notified_stalls = set()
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


if __name__ == "__main__":
    unittest.main()
