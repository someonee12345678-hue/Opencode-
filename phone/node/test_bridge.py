"""Focused transport, reconciliation and panel integration tests."""

import json
import os
import shutil
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from panel.adapters.phone_node import PhoneNodeAdapter
from panel.controller import Controller
from factory.core.factory.adapters.phone_bridge import PhoneBridgeLane
from phone.node import bridge as bridge_module
from phone.node.bridge import Bridge, BridgeError, GitHubClient, encode_job
from phone.node.heartbeat import sign_heartbeat, verify_heartbeat
from phone.node.night_jobs import NightWorker


def job(**changes):
    value = {
        "version": "adapter/1", "id": str(uuid4()), "kind": "scrape",
        "target": "phone", "privacy": "public", "payload": {"action": "scrape"},
        "payload_ref": None, "priority": 1,
        "idempotency_key": str(uuid4()), "deadline": None, "approval": "none",
        "reply_to": "issue", "created": "2026-01-01T00:00:00Z",
    }
    value.update(changes)
    return value


class FakeGitHub:
    def __init__(self):
        self.private = True
        self.login = "owner"
        self.issues = []
        self.comments = {}
        self.create_calls = 0
        self.comment_calls = 0
        self.comment_list_calls = 0
        self.update_calls = 0
        self.create_failure = None
        self.comment_failure = None
        self.update_failure = None
        self.list_failure = False
        self.issue_list_calls = 0
        self.issue_failure = False
        self.comments_failure = False
        self.close_failure = None
        self.close_calls = 0

    def is_private(self, repo):
        return self.private

    def authenticated_user(self):
        return self.login

    def list_issues(self, repo):
        self.issue_list_calls += 1
        if self.list_failure:
            raise RuntimeError("sensitive exception")
        return list(self.issues)

    def get_issue(self, repo, number):
        if self.issue_failure:
            raise RuntimeError("sensitive exception")
        return next(issue for issue in self.issues if issue["number"] == number)

    def get_comments(self, repo, number):
        self.comment_list_calls += 1
        if self.comments_failure:
            raise RuntimeError("sensitive exception")
        return list(self.comments.get(number, []))

    def create_issue(self, repo, title, body):
        self.create_calls += 1
        if self.create_failure == "before":
            raise RuntimeError("sensitive exception")
        issue = {"number": len(self.issues) + 1, "title": title, "body": body,
                 "state": "open", "user": {"login": "owner"}}
        self.issues.append(issue)
        if self.create_failure == "after":
            raise RuntimeError("sensitive exception")
        return issue

    def create_comment(self, repo, number, body):
        self.comment_calls += 1
        if self.comment_failure == "before":
            raise RuntimeError("sensitive exception")
        comment = {"id": self.comment_calls, "body": body, "user": {"login": "owner"},
                   "issue_url": "https://api.github.com/repos/%s/issues/%d" % (repo, number)}
        self.comments.setdefault(number, []).append(comment)
        if self.comment_failure == "after":
            raise RuntimeError("sensitive exception")
        return comment

    def get_comment(self, repo, comment_id):
        return next(c for comments in self.comments.values() for c in comments
                    if c.get("id") == comment_id)

    def update_comment(self, repo, comment_id, body):
        self.update_calls += 1
        if self.update_failure == "before":
            raise RuntimeError("sensitive exception")
        self.get_comment(repo, comment_id)["body"] = body
        if self.update_failure == "after":
            raise RuntimeError("sensitive exception")

    def close_issue(self, repo, number):
        self.close_calls += 1
        if self.close_failure == "before":
            raise RuntimeError("sensitive exception")
        self.get_issue(repo, number)["state"] = "closed"
        if self.close_failure == "after":
            raise RuntimeError("sensitive exception")


class Ledger:
    def append(self, **kwargs):
        pass


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(".bridge-test-" + uuid4().hex)
        self.path.mkdir()
        self.addCleanup(shutil.rmtree, self.path)
        self.actual_root = bridge_module._REPO_ROOT
        self.root_patch = patch.object(bridge_module, "_REPO_ROOT", self.path.resolve() / "checkout")
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)
        self.client = FakeGitHub()
        self.bridge = Bridge("owner/private", "owner", self.client,
                             state_dir=self.path / "worker", heartbeat_issue=100)
        self.adapter = self.make_adapter()

    def make_adapter(self):
        return PhoneNodeAdapter("phone", Ledger(), bridge=self.bridge,
                                state_dir=self.path / "panel")

    def submit(self, value):
        return self.adapter.run(value)

    def test_roundtrip_and_result_owner_filter(self):
        value = job()
        queued = self.submit(value)
        self.assertEqual(queued["status"], "queued")
        self.assertEqual(self.bridge.pending(), [(1, value)])
        self.client.comments[1] = [{"user": {"login": "other"},
                                    "body": "fake\n<!-- deepseek-phone-bridge-result:1:0000000000000000 -->"}]
        self.assertIsNone(self.bridge.result(1))
        finished = {"status": "done", "output": {"answer": "example"}}
        self.assertEqual(self.bridge.publish_result(1, finished), finished)
        self.assertTrue(self.client.comments[1][-1]["body"].startswith("Chatbot reply for request #1:\n"))
        self.assertEqual(self.client.get_issue("owner/private", 1)["state"], "closed")
        self.assertEqual(self.bridge.publish_result(1, finished), finished)
        self.assertEqual(self.client.comment_calls, 1)
        self.assertEqual(self.bridge.pending(), [])
        self.assertEqual(self.make_adapter().run(value)["status"], "done")

    def test_reconcile_only_reads_the_recorded_issue(self):
        value = job()
        self.assertEqual(self.adapter.reconcile(value)["status"], "uncertain")
        self.assertEqual(self.client.create_calls, 0)
        self.assertEqual(self.submit(value)["status"], "queued")
        list_calls = self.client.issue_list_calls
        self.assertEqual(self.adapter.reconcile(value)["status"], "queued")
        self.assertEqual(self.client.issue_list_calls, list_calls)
        self.assertEqual(self.client.create_calls, 1)
        altered = dict(value, payload={"action": "different"})
        self.assertEqual(self.adapter.reconcile(altered)["status"], "uncertain")
        self.bridge.publish_result(1, {"status": "failed", "retry_safe": True})
        outcome = self.adapter.reconcile(value)
        self.assertEqual(outcome["status"], "failed")
        self.assertIs(outcome["retry_safe"], True)
        self.assertEqual(self.client.create_calls, 1)

    def test_read_only_reconciliation_retries_unavailability_not_conflict(self):
        value = job()
        self.submit(value)
        for field in ("issue_failure", "comments_failure"):
            setattr(self.client, field, True)
            answer = self.adapter.reconcile(value)
            self.assertEqual(answer["status"], "queued")
            self.assertEqual(answer["error"], "bridge_reconciliation_unavailable")
            self.assertNotIn("sensitive", str(answer))
            setattr(self.client, field, False)
        self.assertEqual(self.adapter.reconcile(value)["status"], "queued")
        self.client.issues[0]["title"] = "changed"
        self.assertEqual(self.adapter.reconcile(value)["status"], "uncertain")
        self.assertEqual(self.client.create_calls, 1)

    def test_scrape_code_and_provider_owner_filter(self):
        for value in (job(), job(kind="code")):
            self.assertEqual(self.submit(value)["status"], "queued")
        qwen = self.client.create_issue("owner/private", "other",
                                       encode_job(job()).replace("phone-node", "qwen4", 1))
        other = self.client.create_issue("owner/private", "other", encode_job(job()))
        other["user"]["login"] = "stranger"
        self.assertEqual([n for n, _ in self.bridge.pending()], [1, 2])
        self.assertEqual(qwen["number"], 3)

    def test_private_and_identity_fail_closed_without_leaking(self):
        value = job()
        for private, login in ((False, "owner"), (True, "other")):
            self.client.private, self.client.login = private, login
            answer = self.submit(value)
            self.assertEqual(answer["status"], "failed")
            self.assertIs(answer["retry_safe"], True)
            with self.assertRaises(BridgeError):
                self.bridge.pending()
        self.client.private, self.client.login = True, "owner"
        self.client.list_failure = True
        answer = self.submit(value)
        self.assertNotIn("sensitive", str(answer))
        self.assertEqual(answer["status"], "failed")
        self.assertIs(answer["retry_safe"], True)
        self.assertEqual(self.client.create_calls, 0)

    def test_create_uncertain_then_reconcile_or_never_retry(self):
        value = job()
        self.client.create_failure = "after"
        self.assertEqual(self.submit(value)["status"], "queued")
        self.assertEqual(self.make_adapter().run(value)["status"], "queued")
        self.assertEqual(self.client.create_calls, 1)
        value2 = job()
        self.client.create_failure = "before"
        self.assertEqual(self.submit(value2)["status"], "uncertain")
        self.client.create_failure = None
        self.assertEqual(self.make_adapter().run(value2)["status"], "uncertain")
        self.assertEqual(self.client.create_calls, 2)

    def test_existing_intent_does_not_report_transport_error_retry_safe(self):
        value = job()
        self.assertEqual(self.submit(value)["status"], "queued")
        self.client.private = False
        self.assertEqual(self.submit(value)["status"], "uncertain")
        self.assertEqual(self.adapter.reconcile(value)["status"], "uncertain")
        self.assertEqual(self.client.create_calls, 1)

    def test_idempotency_conflicts_duplicates_and_concurrency(self):
        value = job()
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.make_adapter().run(value), range(4)))
        self.assertEqual([r["status"] for r in results], ["queued"] * 4)
        self.assertEqual(self.client.create_calls, 1)
        changed = dict(value, payload={"action": "changed"})
        self.assertEqual(self.submit(changed)["status"], "failed")
        self.client.create_issue("owner/private", "[Phone-Node] scrape", encode_job(value))
        self.assertEqual(self.submit(value)["status"], "uncertain")
        with self.assertRaises(BridgeError):
            self.bridge.pending()

    def test_result_ambiguous_never_reposts_and_conflicts_raise(self):
        self.submit(job())
        finished = {"status": "done", "output": {}}
        self.client.comment_failure = "before"
        with self.assertRaises(BridgeError):
            self.bridge.publish_result(1, finished)
        self.client.comment_failure = None
        with self.assertRaises(BridgeError):
            self.bridge.publish_result(1, finished)
        self.assertEqual(self.client.comment_calls, 1)
        self.client.create_comment("owner/private", 1,
                                   "Chatbot reply for request #1:\n" + json.dumps(finished) + "\n"
                                   "<!-- deepseek-phone-bridge-result:1:1234567890abcdef -->")
        self.assertEqual(self.bridge.publish_result(1, finished), finished)
        self.client.create_comment("owner/private", 1,
                                   "Chatbot reply for request #1:\n" + json.dumps(finished) + "\n"
                                   "<!-- deepseek-phone-bridge-result:1:1234567890abcdef -->")
        with self.assertRaises(BridgeError):
            self.bridge.result(1)

    def test_after_accepted_result_and_failed_status(self):
        value = job()
        self.submit(value)
        self.client.comment_failure = "after"
        self.assertEqual(self.bridge.publish_result(1, {"status": "failed"}), {"status": "failed"})
        self.assertEqual(self.submit(value)["status"], "failed")
        self.assertNotIn("retry_safe", self.submit(value))
        self.assertEqual(self.client.comment_calls, 1)

    def test_uncertain_and_explicit_retry_safety(self):
        first, second = job(), job()
        self.submit(first)
        self.submit(second)
        self.bridge.publish_result(1, {"status": "uncertain"})
        self.bridge.publish_result(2, {"status": "failed", "retry_safe": True})
        self.assertEqual(self.submit(first)["status"], "uncertain")
        self.assertIs(self.submit(second)["retry_safe"], True)

    def test_private_and_referenced_jobs_fail_closed(self):
        for value in (job(privacy="micah", payload_ref="node:ref"), job(privacy="micah"),
                      job(payload_ref="node:ref")):
            self.assertEqual(self.submit(value)["status"], "failed")
        self.assertEqual(self.client.create_calls, 0)

    def test_owner_malformed_or_conflicting_result_is_uncertain(self):
        value = job()
        self.submit(value)
        self.client.comments[1] = [
            {"user": {"login": "owner"}, "body": "bad <!-- deepseek-phone-bridge-result:1:bad -->"}
        ]
        with self.assertRaises(BridgeError):
            self.bridge.result(1)
        self.assertEqual(self.submit(value)["status"], "uncertain")

    def test_state_required_for_result_publication(self):
        self.submit(job())
        bridge = Bridge("owner/private", "owner", self.client)
        with self.assertRaises(BridgeError):
            bridge.publish_result(1, {"status": "done"})
        self.assertEqual(self.client.comment_calls, 0)

    def test_insecure_state_directory_is_rejected(self):
        state = self.path / "insecure"
        state.mkdir(mode=0o755)
        state.chmod(0o755)
        with self.assertRaises(ValueError):
            Bridge("owner/private", "owner", self.client, state_dir=state)

    def test_state_rejects_checkout_symlinks_and_wrong_owner(self):
        state = self.path / "state"
        state.mkdir(mode=0o700)
        alias = self.path / "alias"
        alias.symlink_to(state.resolve(), target_is_directory=True)
        with self.assertRaises(ValueError):
            Bridge("owner/private", "owner", self.client, state_dir=alias)
        with patch.object(bridge_module.os, "geteuid", return_value=os.geteuid() + 1):
            with self.assertRaises(ValueError):
                Bridge("owner/private", "owner", self.client, state_dir=state)
        with patch.object(bridge_module, "_REPO_ROOT", self.actual_root):
            with self.assertRaises(ValueError):
                Bridge("owner/private", "owner", self.client, state_dir=state)

    def test_factory_compatibility_and_closure_reconciliation(self):
        self.submit(job())
        self.client.close_failure = "before"
        result = {"status": "done", "output": {"answer": "example"}}
        with self.assertRaises(BridgeError):
            self.bridge.publish_result(1, result)
        self.assertEqual(self.client.comment_calls, 1)
        self.assertEqual(self.client.get_issue("owner/private", 1)["state"], "open")
        self.client.close_failure = "after"
        self.assertEqual(self.bridge.result(1), result)
        self.assertEqual(self.client.comment_calls, 1)
        factory = PhoneBridgeLane(self.path / "in", self.path / "out", self.path / "run",
                                  bridge_repo="owner/private", client=self.client, owner="owner")
        poll = factory.poll_result({"kind": "text"}, 1)
        self.assertEqual(poll["status"], "text")
        self.assertEqual(json.loads(poll["reply"]), result)

    def test_from_config_uses_named_environment_variable(self):
        config = {"repo": "owner/private", "owner": "owner", "token_env": "TEST_BRIDGE_ENV",
                  "state_dir": self.path / "configured", "heartbeat_issue": 4}
        with patch.dict(os.environ, {"TEST_BRIDGE_ENV": "placeholder"}):
            bridge = Bridge.from_config(config)
            self.assertIsInstance(bridge.client, GitHubClient)
            self.assertEqual(bridge.heartbeat_issue, 4)
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(BridgeError):
                Bridge.from_config(config)

    def test_worker_end_to_end(self):
        value = job(payload={"url": "https://example.invalid/"})
        self.assertEqual(self.submit(value)["status"], "queued")
        state = self.path / "night"
        state.mkdir(mode=0o700)
        with patch("phone.node.night_jobs._private_state", return_value=state):
            worker = NightWorker({"state_dir": state, "sites": {}, "night_start": "00:00",
                                  "night_end": "23:59"}, self.bridge,
                                 telemetry=lambda: {"charging": True, "wifi": True},
                                 clock=lambda: datetime(2026, 1, 1, 12, tzinfo=timezone.utc),
                                 safety=lambda: True,
                                 scrape=lambda url, sites, check: {"text": "example"})
        issue, envelope = self.bridge.pending()[0]
        self.assertEqual(worker.process(issue, envelope)["status"], "done")
        self.assertEqual(self.submit(value)["status"], "done")
        self.assertEqual(self.bridge.pending(), [])

    def test_heartbeat_uses_controller_verification_and_replay_protection(self):
        self.client.issues.append({"number": 100, "state": "open", "body": "heartbeat",
                                   "user": {"login": "owner"}})
        controller = Controller.__new__(Controller)
        controller.db = sqlite3.connect(":memory:")
        controller.db.execute("CREATE TABLE nodes (id TEXT PRIMARY KEY, heartbeat TEXT, "
                              "seen TEXT, progress TEXT, progress_version INTEGER, sequence INTEGER)")
        key = b"x" * 32
        controller.heartbeat_verifier = lambda item: verify_heartbeat(item, key)
        controller.clock = lambda: datetime.now(timezone.utc)
        controller._notified_stalls = set()
        self.addCleanup(controller.db.close)
        snapshot = {"node_id": "phone", "model_id": "example", "tier": "local",
                    "queue_depth": 0, "current_job": None, "power": "ac", "disk": "ok",
                    "ram": "ok", "last_error": None, "allowance_state": "unknown",
                    "sequence": 1, "progress_version": 1}
        snapshot["signature"] = sign_heartbeat(snapshot, b"y" * 32)
        with self.assertRaises(BridgeError):
            self.bridge.heartbeat(dict(snapshot, unexpected="not allowed"))
        self.assertEqual(self.client.comment_calls, 0)
        self.bridge.heartbeat(snapshot)
        with self.assertRaises(BridgeError):
            self.adapter.receive_heartbeat(controller)
        list_calls = self.client.comment_list_calls
        del snapshot["signature"]
        snapshot["sequence"] = 2
        snapshot["signature"] = sign_heartbeat(snapshot, key)
        self.bridge.heartbeat(snapshot)
        self.assertTrue(self.adapter.receive_heartbeat(controller))
        self.assertEqual(self.client.comment_list_calls, list_calls)
        self.assertEqual(self.client.comment_calls, 1)
        self.assertEqual(self.client.update_calls, 1)
        self.assertEqual(controller.db.execute("SELECT id FROM nodes").fetchone()[0], "phone")
        self.assertFalse(self.adapter.receive_heartbeat(controller))
        original_body = self.client.comments[100][0]["body"]
        conflicting = dict(snapshot, power="battery")
        del conflicting["signature"]
        conflicting["signature"] = sign_heartbeat(conflicting, key)
        self.client.comments[100][0]["body"] = (
            bridge_module._json(conflicting) + "\n" + bridge_module.HEARTBEAT
        )
        with self.assertRaises(BridgeError):
            self.adapter.receive_heartbeat(controller, skip_duplicate=True)
        self.client.comments[100][0]["body"] = original_body
        self.client.comments[100][0]["user"]["login"] = "stranger"
        with self.assertRaises(BridgeError):
            self.adapter.receive_heartbeat(controller, skip_duplicate=True)
        del snapshot["signature"]
        snapshot["sequence"] = 3
        snapshot["signature"] = sign_heartbeat(snapshot, key)
        with self.assertRaises(BridgeError):
            self.bridge.heartbeat(snapshot)
        self.assertEqual(self.client.update_calls, 1)

    def test_heartbeat_creation_and_updates_reconcile_without_duplicates(self):
        self.client.issues.append({"number": 100, "state": "open", "body": "heartbeat",
                                   "user": {"login": "owner"}})
        heartbeat = {"node_id": "phone", "model_id": None, "tier": None, "queue_depth": 0,
                     "current_job": None, "power": None, "disk": None, "ram": None,
                     "last_error": None, "allowance_state": None, "sequence": 1,
                     "progress_version": 1, "signature": "test"}
        self.client.comment_failure = "after"
        self.bridge.heartbeat(heartbeat)
        self.assertEqual(self.client.comment_calls, 1)
        heartbeat["sequence"] = 2
        self.client.update_failure = "after"
        self.bridge.heartbeat(heartbeat)
        self.assertEqual(self.client.update_calls, 1)
        self.assertEqual(self.client.comment_calls, 1)
        before = self.client.comment_list_calls
        heartbeat["sequence"] = 3
        self.client.update_failure = None
        self.bridge.heartbeat(heartbeat)
        self.assertEqual(self.client.comment_list_calls, before)
        with self.assertRaises(BridgeError):
            self.bridge.heartbeat(dict(heartbeat, sequence=2))

    def test_uncertain_heartbeat_create_or_patch_is_not_blindly_retried(self):
        self.client.issues.append({"number": 100, "state": "open", "body": "heartbeat",
                                   "user": {"login": "owner"}})
        heartbeat = {"node_id": "phone", "model_id": None, "tier": None, "queue_depth": 0,
                     "current_job": None, "power": None, "disk": None, "ram": None,
                     "last_error": None, "allowance_state": None, "sequence": 1,
                     "progress_version": 1, "signature": "test"}
        self.client.comment_failure = "before"
        with self.assertRaises(BridgeError):
            self.bridge.heartbeat(heartbeat)
        self.client.comment_failure = None
        with self.assertRaises(BridgeError):
            self.bridge.heartbeat(heartbeat)
        self.assertEqual(self.client.comment_calls, 1)
        self.client.issues.append({"number": 101, "state": "open", "body": "heartbeat",
                                   "user": {"login": "owner"}})
        second = Bridge("owner/private", "owner", self.client,
                        state_dir=self.path / "worker", heartbeat_issue=101)
        second.heartbeat(heartbeat)
        heartbeat["sequence"] = 2
        self.client.update_failure = "before"
        with self.assertRaises(BridgeError):
            second.heartbeat(heartbeat)
        self.client.update_failure = None
        with self.assertRaises(BridgeError):
            second.heartbeat(heartbeat)
        self.assertEqual(self.client.update_calls, 1)

    def test_client_pagination_and_private_visibility(self):
        client = GitHubClient("placeholder")
        calls = []

        def request(path):
            calls.append(path)
            return [{}] * 100 if len(calls) == 1 else [{"number": 101}]

        client._request = request
        self.assertEqual(len(client.list_issues("owner/private")), 101)
        self.assertIn("page=2", calls[1])
        client._request = lambda path: {"private": True, "visibility": "internal"}
        self.assertFalse(client.is_private("owner/private"))


if __name__ == "__main__":
    unittest.main()
