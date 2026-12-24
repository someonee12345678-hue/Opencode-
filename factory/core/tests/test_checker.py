"""Bundle B15 part `checker`: one checker on every job.

Covers the check-and-retry loop with lane fallback, blind independent
reviewers, the confidence score and its gate threshold, the stronger-lane
escalation, and the skipped-work report gate — plus the pipeline wiring.
"""

import pytest

from factory.adapters.chatbot import MockChatbot
from factory.checker import (
    Checker,
    check_skipped_work,
    collect_reviews,
    confidence,
    run_check_loop,
    stronger_lane,
)
from factory.pipeline import Pipeline


def _flaky(failures):
    state = {"calls": 0}

    def generate():
        state["calls"] += 1
        return state["calls"]

    def verify(candidate):
        return candidate > failures

    return generate, verify


def test_check_loop_passes_after_retries():
    generate, verify = _flaky(2)
    result = run_check_loop([("lane-a", generate, verify)], round_limit=3)
    assert result["status"] == "passed"
    assert result["lane"] == "lane-a"
    assert result["candidate"] == 3
    assert result["rounds"] == 3


def test_check_loop_falls_back_to_next_lane_at_limit():
    generate_a, verify_a = _flaky(99)
    generate_b, verify_b = _flaky(0)
    result = run_check_loop(
        [("lane-a", generate_a, verify_a), ("lane-b", generate_b, verify_b)],
        round_limit=3,
    )
    assert result["status"] == "passed"
    assert result["lane"] == "lane-b"
    assert [entry["lane"] for entry in result["history"]] == (
        ["lane-a"] * 3 + ["lane-b"]
    )


def test_check_loop_hands_on_when_all_lanes_exhausted():
    generate, verify = _flaky(99)
    result = run_check_loop(
        [("lane-a", generate, verify), ("lane-b", generate, verify)],
        round_limit=2,
    )
    assert result["status"] == "handed_on"
    assert result["next"] == "fallback"
    assert result["rounds"] == 4


def test_reviews_are_blind_and_need_two_independent_reviewers():
    seen = []

    def reviewer(verdict):
        def review(subject):
            seen.append(dict(subject))
            return {"verdict": verdict}
        return review

    reviewers = [
        {"lane": "codex", "model": "m1", "review": reviewer("pass")},
        {"lane": "chatgpt", "model": "m2", "review": reviewer("fail")},
    ]
    verdicts = collect_reviews(reviewers, {"diff": "x", "checks": {"ok": True}})
    assert [item["verdict"] for item in verdicts] == ["pass", "fail"]
    # Blind: neither reviewer received anything but the subject itself.
    assert all(set(subject) == {"diff", "checks"} for subject in seen)
    with pytest.raises(ValueError):
        collect_reviews(reviewers[:1], {"diff": "x"})
    twins = [
        {"lane": "codex", "model": "m1", "review": reviewer("pass")},
        {"lane": "codex", "model": "m1", "review": reviewer("pass")},
    ]
    with pytest.raises(ValueError):
        collect_reviews(twins, {"diff": "x"})


def test_confidence_rewards_agreement_and_punishes_disagreement():
    both_pass = [{"verdict": "pass"}, {"verdict": "pass"}]
    split = [{"verdict": "pass"}, {"verdict": "fail"}]
    both_fail = [{"verdict": "fail"}, {"verdict": "fail"}]
    assert confidence(True) == 1.0
    assert confidence(False) == 0.0
    assert confidence(True, both_pass) == 1.0
    assert confidence(True, split) == 0.75
    assert confidence(True, both_fail) == 0.5
    checker = Checker({"checker": {"pass_confidence": 0.8}})
    assert confidence(True, split) < checker.pass_confidence


def test_stronger_lane_picks_strong_on_lane():
    register = [
        {"name": "weak", "on": True, "score": 9.0,
         "capabilities": {"code": "ok"}},
        {"name": "strong", "on": True, "score": 1.0,
         "capabilities": {"code": "strong"}},
        {"name": "off-strong", "on": False, "score": 99.0,
         "capabilities": {"code": "strong"}},
        {"name": "current", "on": True, "score": 99.0,
         "capabilities": {"code": "strong"}},
    ]
    assert stronger_lane(register, "code", current="current") == "strong"
    assert stronger_lane([], "code") is None


def test_skipped_work_report_must_match_diff_and_spec():
    spec = {
        "files_in_scope": ["src/"],
        "expected_changes": ["src/app.py", "src/util.py"],
    }
    changed = ("src/app.py", "src/util.py")
    report = {"changed": list(changed), "skipped": []}
    assert check_skipped_work(spec, changed, report)["ok"]

    unreported = check_skipped_work(spec, changed, {"changed": ["src/app.py"]})
    assert not unreported["ok"]
    assert unreported["unreported_changes"] == ["src/util.py"]

    skipped_ok = check_skipped_work(
        spec, ("src/app.py",),
        {"changed": ["src/app.py"], "skipped": ["src/util.py"]},
    )
    assert skipped_ok["ok"]
    unreported_skip = check_skipped_work(
        spec, ("src/app.py",), {"changed": ["src/app.py"], "skipped": []},
    )
    assert not unreported_skip["ok"]
    assert unreported_skip["unreported_skips"] == ["src/util.py"]

    out_of_scope = check_skipped_work(
        spec, ("etc/passwd.py",),
        {"changed": ["etc/passwd.py"], "skipped": ["src/app.py", "src/util.py"]},
    )
    assert not out_of_scope["ok"]
    assert out_of_scope["out_of_scope"] == ["etc/passwd.py"]

    missing = check_skipped_work(spec, changed, None)
    assert not missing["ok"]
    assert missing["reason"] == "missing skipped-work report"


def test_gate_escalates_low_confidence_and_unreported_skips(gate):
    review = {"reviewer": "a", "verdict": "pass", "kept": True}
    job = {"_changed_paths": ("src/app.py",)}
    low = {"ok": True, "review": review, "confidence": 0.75}
    decision = gate.decide(job, low, "small", review)
    assert decision["action"] == "escalate"
    assert decision["reason"].startswith("low confidence")

    skipped = {
        "ok": True, "review": review, "confidence": 1.0,
        "skipped_work": {"ok": False, "unreported_changes": ["src/app.py"]},
    }
    decision = gate.decide(job, skipped, "small", review)
    assert decision["action"] == "escalate"
    assert decision["reason"] == "unreported skip or change"

    high = {"ok": True, "review": review, "confidence": 1.0}
    assert gate.decide(job, high, "small", review)["action"] == "auto_approve"


class AlwaysFails:
    def complete(self, prompt):
        return (
            "```python\n"
            "def solved():\n"
            "    raise RuntimeError('boom')\n"
            "```\n"
        )


def test_pipeline_fallback_lane_rescues_job(config, workspace):
    pipeline = Pipeline(
        config, AlwaysFails(), workspace["ledger"], workspace["fingerprints"],
        fallback_chatbots=[("backup", MockChatbot())],
    )
    result = pipeline.run({"id": "fb1", "text": "build a quote checker"})
    assert result["status"] == "packaged"
    assert "lane-fallback" in workspace["ledger"].states("fb1")


def test_pipeline_all_lanes_exhausted_still_fails_cleanly(config, workspace):
    pipeline = Pipeline(
        config, AlwaysFails(), workspace["ledger"], workspace["fingerprints"],
        fallback_chatbots=[("backup", AlwaysFails())],
    )
    result = pipeline.run({"id": "fb2", "text": "impossible job"})
    assert result["status"] == "failed"
    assert result["reason"] == "retry cap"
    assert result["clean"] is True


def test_pipeline_reviewer_disagreement_escalates_to_stronger_lane(
        config, workspace):
    reviewers = [
        {"lane": "codex", "model": "m1",
         "review": lambda subject: {"verdict": "pass"}},
        {"lane": "chatgpt", "model": "m2",
         "review": lambda subject: {"verdict": "fail"}},
    ]
    register = [
        {"name": "strong-lane", "on": True, "score": 1.0,
         "capabilities": {"code": "strong"}},
    ]
    pipeline = Pipeline(
        config, MockChatbot(), workspace["ledger"], workspace["fingerprints"],
        reviewers=reviewers, lane_register=register,
    )
    result = pipeline.run({"id": "cf1", "text": "build a quote checker"})
    assert result["status"] == "escalated"
    assert result["reason"].startswith("low confidence")
    assert result["next_lane"] == "strong-lane"


def test_pipeline_unreported_change_escalates(config, workspace):
    pipeline = Pipeline(
        config, MockChatbot(), workspace["ledger"], workspace["fingerprints"],
    )
    result = pipeline.run({
        "id": "sw1", "text": "build a quote checker",
        "spec": {
            "goal": "build a quote checker",
            "acceptance_criteria": ["write the module", "prove with checks"],
            "files_in_scope": ["src/"],
        },
        "_changed_paths": ("src/app.py", "src/extra.py"),
        "result_report": {"changed": ["src/app.py"], "skipped": []},
    })
    assert result["status"] == "escalated"
    assert result["reason"] == "unreported skip or change"
    assert result["review"]["kept"] is True
