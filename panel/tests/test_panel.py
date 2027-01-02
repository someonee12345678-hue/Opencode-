import json
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from panel.envelope import validate
from panel.ledger import Ledger
from panel.register import load_register
from panel.router import Router, cascade_estimate


def job(**changes):
    value = {
        "version": "adapter/1", "id": str(uuid4()), "kind": "code",
        "target": "any", "privacy": "public", "payload": {}, "payload_ref": None,
        "priority": 5, "idempotency_key": str(uuid4()), "deadline": None,
        "approval": "none", "reply_to": "queue", "created": "2026-01-01T00:00:00Z",
    }
    value.update(changes)
    return value


def certified_fixture(item):
    """Synthetic evidence for tests of behavior unrelated to certification."""
    from panel.task_types import TASK_TYPES
    return dict(item, tested="tested", capability_profile={
        "bars_version": "v0", "measured": {
            task: {"score": .95, "run_id": "CERT-synthetic", "hard_gates_passed": True}
            for task in TASK_TYPES
        }
    })


def fixture_register(*args, **kwargs):
    # Independent of tier ordering; dedicated capability tests cover tiers.
    return [certified_fixture(dict(item, tier="standard"))
            for item in load_register(*args, **kwargs)]


def lane(name, *, on=True, capability="ok", backup=None, target="panel",
         kid_safe=False, automatic=True, provider="example"):
    return certified_fixture({
        "name": name, "on": on, "capabilities": {"code": capability},
        "backup": backup, "target": target, "kid_safe": kid_safe,
        "automatic": automatic, "provider": provider,
    })


def available(_):
    return {"daily_token_budget": 100, "daily_request_budget": 10,
            "used_tokens": 0, "used_requests": 0, "projected_tokens": 1, "reserve_tokens": 1}


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "decisions.jsonl"
        self.ledger = Ledger(self.path)

    def records(self):
        return [json.loads(line) for line in self.path.read_text().splitlines()]

    def test_seed_register_is_conservative(self):
        lanes = load_register()
        by_name = {item["name"]: item for item in lanes}
        self.assertEqual({name for name, item in by_name.items() if item["on"]},
                         {"codex", "chatgpt", "copilot-agent", "factory", "folder-agent",
                          "qwen-paste", "phone"})
        # Off since 27 Dec 2026 (Micah: Hermes is not a job lane; "Yes, no Oathbreaker").
        for name in ("hermes", "hermes-backup", "glm-5.3"):
            self.assertFalse(by_name[name]["on"])
            self.assertFalse(by_name[name]["automatic"])
        for item in lanes:
            if item["on"] and item["backup"] is not None:
                self.assertIn(item["backup"], by_name)
                self.assertTrue(by_name[item["backup"]]["on"])
                self.assertNotEqual(item["name"], item["backup"])
        self.assertEqual(by_name["codex"]["backup"], "chatgpt")
        self.assertEqual(by_name["phone"]["target"], "phone")
        self.assertEqual(by_name["phone"]["backup"], "codex")
        self.assertEqual(by_name["phone"]["capabilities"]["scrape"], "ok")
        self.assertEqual(by_name["chatgpt"]["backup"], "codex")
        self.assertEqual(by_name["folder-agent"]["backup"], "codex")
        self.assertIn("folder-agent", by_name["muse"]["blocked_sources"])
        for name in ("folder-agent", "deepseek-web", "qwen-web", "phone-qwen3"):
            self.assertEqual(by_name[name]["capabilities"]["code"], "unknown")
        muse = by_name["muse"]
        self.assertEqual(muse["backup"], "chatgpt")
        self.assertFalse(muse["on"])
        self.assertTrue(muse["automatic"])
        self.assertEqual(muse["capabilities"]["report"], "ok")
        self.assertTrue(all(value == "unknown" for kind, value in muse["capabilities"].items()
                            if kind != "report"))
        qwen = by_name["qwen-paste"]
        self.assertFalse(qwen["automatic"])
        self.assertIn("paste only", qwen["limits"]["terms"])
        glm = by_name["glm-5.3"]
        self.assertEqual(glm["target"], "phone")
        self.assertFalse(glm["automatic"])
        self.assertTrue(all(value == "unknown" for value in glm["capabilities"].values()))

    def test_muse_backup_is_blocked_for_folder_agent_routes_only(self):
        lanes = fixture_register()
        by_name = {item["name"]: item for item in lanes}
        chatgpt, muse = by_name["chatgpt"], by_name["muse"]
        chatgpt["automatic"] = muse["automatic"] = True
        chatgpt["backup"] = "muse"
        muse["on"] = True
        for item in lanes:
            if item["name"] not in {"chatgpt", "muse"}:
                item["on"] = False
        router = Router(lanes, self.ledger)

        def execute(lane, _job):
            return {"status": "failed"} if lane["name"] == "chatgpt" else {"status": "done"}

        task = job(kind="report", deadline="2030-01-01T00:00:00Z")
        self.assertEqual(router.route(task, execute=execute, allowance=available)["lane"], "muse")
        self.assertEqual(
            router.route(
                task, execute=execute, allowance=available, source_lane="folder-agent",
            ),
            {"status": "stalled", "reason": "no_capable_lane"},
        )

    def test_codex_exhaustion_hands_off_to_chatgpt(self):
        router = Router(fixture_register(), self.ledger)
        allowance_calls = []
        executions = []

        def allowance(item):
            allowance_calls.append(item["name"])
            budget = available(item)
            if item["name"] == "codex":
                budget["used_requests"] = budget["daily_request_budget"]
            return budget

        result = router.route(job(), allowance=allowance,
                              execute=lambda item, _: executions.append(item["name"]) or {"status": "queued"})
        self.assertEqual(result["status"], "queued")
        self.assertEqual(result["lane"], "chatgpt")
        self.assertEqual(allowance_calls, ["codex", "chatgpt"])
        self.assertEqual(executions, ["chatgpt"])
        self.assertEqual(self.records()[0]["error"], "allowance_exhausted")
        self.assertEqual(self.records()[0]["next"], "chatgpt")

    def test_qwen_paste_privacy_and_manual_only(self):
        qwen = next(item for item in fixture_register() if item["name"] == "qwen-paste")
        router = Router([qwen], self.ledger)
        self.assertEqual(router.route(job(), execute=lambda *_: self.fail("automated"),
                                      legal=False)["status"], "manual")
        self.assertEqual(router.route(job())["status"], "stalled")
        self.assertEqual(router.route(job(privacy="micah"), legal=False)["status"], "stalled")

    def test_off_unknown_and_weak_are_skipped(self):
        router = Router([lane("off", on=False), lane("unknown", capability="unknown"),
                         lane("weak", capability="weak"), lane("ok")], self.ledger)
        self.assertEqual(router.route(job())["lane"], "ok")
        self.assertEqual(self.records()[-1]["next"], "selected")

    def test_stalled_without_capable_lane(self):
        router = Router([lane("unknown", capability="unknown")], self.ledger)
        self.assertEqual(router.route(job())["status"], "stalled")
        self.assertEqual(self.records()[-1]["error"], "no_capable_lane")

    def test_failure_uses_backup_then_other_candidates_without_leaking_error(self):
        router = Router([lane("first", backup="third"), lane("second"), lane("third")], self.ledger)
        calls = []

        def execute(item, _):
            calls.append(item["name"])
            if item["name"] != "second":
                raise RuntimeError("private content")
            return "ok"

        result = router.route(job(), execute=execute, allowance=available)
        self.assertEqual(result["lane"], "second")
        self.assertEqual(calls, ["first", "third", "second"])
        self.assertEqual([r["next"] for r in self.records() if r["event"] == "failed_run"],
                         ["third", "second"])
        self.assertNotIn("private content", self.path.read_text())

    def test_allowance_and_reserve_use_backup(self):
        router = Router([lane("first", backup="second"), lane("second")], self.ledger)

        def allowance(item):
            return {"daily_token_budget": 10, "daily_request_budget": 2,
                    "used_tokens": 8 if item["name"] == "first" else 0,
                    "used_requests": 0, "projected_tokens": 2, "reserve_tokens": 1}

        self.assertEqual(router.route(job(), allowance=allowance)["lane"], "second")
        self.assertEqual(self.records()[0]["error"], "allowance_exhausted")

    def test_invalid_budget_fails_closed(self):
        router = Router([lane("first"), lane("second")], self.ledger)
        def allowance(item):
            return {"daily_token_budget": float("nan"), "daily_request_budget": 2,
                    "used_tokens": 0, "used_requests": 0} if item["name"] == "first" else available(item)
        self.assertEqual(router.route(job(), allowance=allowance)["lane"], "second")
        self.assertEqual(self.records()[0]["error"], "allowance_invalid")

    def test_measured_cost_order_and_failed_quality_check(self):
        router = Router([lane("expensive"), lane("cheap")], self.ledger)
        measurements = {
            "expensive": {"cost": 10, "quality": 0.9, "pass_probability": 0.9},
            "cheap": {"cost": 1, "quality": 0.6, "pass_probability": 0.6},
        }
        estimate = cascade_estimate([measurements["cheap"], measurements["expensive"]])
        self.assertAlmostEqual(estimate["expected_cost"], 5)
        calls = []
        def execute(item, _):
            calls.append(item["name"])
            return {"passed": item["name"] == "expensive"}
        self.assertEqual(router.route(job(), execute=execute, allowance=available,
                                      measurements=measurements)["lane"],
                         "expensive")
        self.assertEqual(calls, ["cheap", "expensive"])
        self.assertEqual(
            [record["error"] for record in self.records() if record["event"] == "failed_run"],
            ["quality_check_failed"],
        )

    def test_unknown_allowance_and_owner_only_fail_closed(self):
        owner = lane("owner")
        owner["owner_only"] = True
        router = Router([owner, lane("first"), lane("second")], self.ledger)
        self.assertEqual(router.route(job(), execute=lambda *_: "ok")["status"], "stalled")
        result = router.route(job(), execute=lambda *_: "ok",
                              allowance=lambda item: None if item["name"] == "first" else available(item))
        self.assertEqual(result["lane"], "second")
        self.assertTrue(any(r["error"] == "allowance_unknown" for r in self.records()))

    def test_profile_limits_escalation_and_top_tier(self):
        cheap, top = lane("cheap"), lane("top")
        cheap["tier"], top["tier"] = "cheap", "top"
        router = Router([cheap, top], self.ledger)
        policy = {"allowed_tiers": ["cheap", "top"], "top_tier": "top",
                  "human_ok": False, "escalate_kinds": ["code"]}
        self.assertEqual(router.route(job(), execute=lambda *_: {"status": "failed"},
                                      allowance=available, policy=policy)["status"], "stalled")
        policy["human_ok"] = True
        self.assertEqual(router.route(job(), execute=lambda item, _: {
            "status": "failed" if item["name"] == "cheap" else "done"
        }, allowance=available, policy=policy)["lane"], "top")
        policy["escalate_kinds"] = []
        self.assertEqual(router.route(job(), execute=lambda *_: {"status": "failed"},
                                      allowance=available, policy=policy)["status"], "stalled")

    def test_same_tier_backup_runs_when_escalation_disallowed(self):
        first = lane("first", backup="second")
        second = lane("second")
        first["tier"] = second["tier"] = "cheap"
        router = Router([first, second], self.ledger)
        policy = {"allowed_tiers": ["cheap", "top"], "top_tier": "top",
                  "human_ok": True, "escalate_kinds": []}
        calls = []

        def allowance(item):
            budget = available(item)
            if item["name"] == "first":
                budget["used_requests"] = budget["daily_request_budget"]
            return budget

        result = router.route(job(), policy=policy, allowance=allowance,
                              execute=lambda item, _: calls.append(item["name"]))
        self.assertEqual(result["lane"], "second")
        self.assertEqual(calls, ["second"])
        self.assertEqual(self.records()[0]["error"], "allowance_exhausted")
        self.assertEqual(self.records()[0]["next"], "second")

    def test_blocked_higher_backup_skips_to_available_lower_tier(self):
        middle = lane("middle", backup="high")
        high, low = lane("high"), lane("low")
        middle["tier"], high["tier"], low["tier"] = "middle", "high", "low"
        router = Router([middle, high, low], self.ledger)
        policy = {"allowed_tiers": ["low", "middle", "high"], "top_tier": "high",
                  "human_ok": True, "escalate_kinds": []}
        calls = []

        def execute(item, _):
            calls.append(item["name"])
            return {"status": "failed" if item["name"] == "middle" else "done"}

        result = router.route(job(), policy=policy, allowance=available, execute=execute)
        self.assertEqual(result["lane"], "low")
        self.assertEqual(calls, ["middle", "low"])
        self.assertEqual(self.records()[1]["next"], "low")

    def test_disallowed_escalation_logs_stalled(self):
        first, high = lane("first", backup="high"), lane("high")
        first["tier"], high["tier"] = "low", "high"
        router = Router([first, high], self.ledger)
        policy = {"allowed_tiers": ["low", "high"], "top_tier": "high",
                  "human_ok": True, "escalate_kinds": []}
        result = router.route(job(), policy=policy, allowance=available,
                              execute=lambda *_: {"status": "failed"})
        self.assertEqual(result["status"], "stalled")
        self.assertEqual(self.records()[1]["next"], "stalled")

    def test_tier_order_must_be_explicit(self):
        first = lane("first")
        first["tier"] = "low"
        router = Router([first], self.ledger)
        policy = {"allowed_tiers": {"low", "high"}, "top_tier": "high",
                  "human_ok": True, "escalate_kinds": []}
        with self.assertRaises(ValueError):
            router.route(job(), policy=policy)

    def test_kid_requires_laptop_and_kid_safe(self):
        router = Router([lane("unsafe", target="laptop"), lane("safe", target="laptop", kid_safe=True)],
                        self.ledger)
        self.assertEqual(router.route(job(privacy="kid", target="laptop"))["lane"], "safe")
        with self.assertRaises(ValueError):
            router.route(job(privacy="kid", target="any"))
        self.assertEqual(Router([lane("unsafe", target="laptop")], self.ledger).route(
            job(privacy="kid", target="laptop"))["status"], "stalled")

    def test_manual_lane_is_never_executed(self):
        router = Router([lane("manual", automatic=False)], self.ledger)
        self.assertEqual(router.route(job(), execute=lambda *_: self.fail("sent"))["status"], "manual")

    def test_queued_execution_remains_queued(self):
        router = Router([lane("async")], self.ledger)
        result = router.route(job(), execute=lambda *_: {"status": "queued"}, allowance=available)
        self.assertEqual(result["status"], "queued")
        self.assertEqual(result["lane"], "async")

    def test_deepseek_and_gemini_privacy_gates(self):
        router = Router([lane("deep", provider="deepseek"), lane("gem", provider="google")], self.ledger)
        self.assertEqual(router.route(job())["lane"], "gem")
        self.assertEqual(router.route(job(privacy="micah"))["status"], "stalled")
        self.assertEqual(router.route(job(), legal=False)["lane"], "deep")

    def test_envelope_validation(self):
        for changes in ({"version": "adapter/2"}, {"kind": "other"}, {"privacy": "other"},
                        {"id": "not-a-uuid"}, {"created": "bad"},
                        {"payload": {"text": "x" * 65536}}, {"extra": 1}):
            with self.subTest(changes=list(changes)), self.assertRaises(ValueError):
                validate(job(**changes))
        self.assertEqual(validate(job(payload_ref="reference"))["payload_ref"], "reference")

    def test_approval_and_control_signature(self):
        router = Router([lane("first")], self.ledger)
        self.assertEqual(router.route(job(approval="micah"))["status"], "needs_approval")
        with self.assertRaises(ValueError):
            router.route(job(kind="control"))
        self.assertEqual(router.route(job(kind="control", sig="example"))["reason"], "signature_unverified")


if __name__ == "__main__":
    unittest.main()
