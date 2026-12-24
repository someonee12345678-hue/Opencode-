"""Bundle B15 part `spec`: a job spec the factory checks.

Covers the spec shape, the plan check before code, locked-test hashing
and gate failure, and the pipeline wiring for both.
"""

import pytest

from factory.adapters.chatbot import MockChatbot
from factory.job_spec import JobSpec, record_merge_outcome
from factory.pipeline import Pipeline


SPEC = {
    "goal": "build a quote checker",
    "acceptance_criteria": ["write the module", "prove with checks"],
    "files_in_scope": ["src/"],
    "locked_tests": ["tests/test_quote.py"],
    "lane_limits": {"codex": {"max_rounds": 2}},
}


def test_spec_shape_round_trips():
    spec = JobSpec.from_dict(SPEC)
    assert spec.goal == "build a quote checker"
    assert spec.lane_limit("codex", "max_rounds") == 2
    assert spec.lane_limit("codex", "max_tokens") is None
    assert JobSpec.from_dict(spec.to_dict()).to_dict() == spec.to_dict()
    with pytest.raises(ValueError):
        JobSpec.from_dict({"acceptance_criteria": []})
    with pytest.raises(ValueError):
        JobSpec.from_dict({**SPEC, "surprise": True})
    with pytest.raises(ValueError):
        JobSpec.from_dict({**SPEC, "lane_limits": {"codex": {"max_rounds": -1}}})


def test_plan_check_requires_every_criterion_covered():
    spec = JobSpec.from_dict(SPEC)
    plan = "1) write the module 2) prove with checks 3) package"
    assert spec.check_plan(plan) == {"ok": True, "uncovered": []}
    partial = spec.check_plan("1) write the module only")
    assert not partial["ok"]
    assert partial["uncovered"] == ["prove with checks"]


def test_locked_tests_hashed_at_spec_time_and_verified():
    files = {"tests/test_quote.py": "def test_quote():\n    assert True\n"}
    spec = JobSpec.from_dict(SPEC)
    hashes = spec.capture_locked_hashes(files.get)
    assert hashes["tests/test_quote.py"]
    assert spec.verify_locked_tests(files.get)["ok"]

    changed = {"tests/test_quote.py": "def test_quote():\n    assert False\n"}
    verdict = spec.verify_locked_tests(changed.get)
    assert not verdict["ok"]
    assert verdict["changed"] == ["tests/test_quote.py"]

    verdict = spec.verify_locked_tests({}.get)
    assert not verdict["ok"]
    assert verdict["missing"] == ["tests/test_quote.py"]

    with pytest.raises(ValueError):
        JobSpec.from_dict(SPEC).capture_locked_hashes({}.get)
    assert spec.locked_tests_in_paths(("src/app.py", "tests/test_quote.py")) == [
        "tests/test_quote.py"
    ]


def test_pipeline_plan_check_runs_before_generate(config, workspace):
    pipeline = Pipeline(
        config, MockChatbot(), workspace["ledger"], workspace["fingerprints"],
    )
    failing = {
        "id": "spec1", "text": "build a quote checker",
        "spec": {**SPEC, "acceptance_criteria": ["deploy the rocket safely"]},
    }
    result = pipeline.run(failing)
    assert result["status"] == "failed"
    assert result["reason"] == "plan does not cover acceptance criteria"
    assert result["uncovered"] == ["deploy the rocket safely"]
    assert "artifact" not in result

    # Every result with a spec also reports what it skipped or changed (B15 checker).
    passing = {"id": "spec2", "text": "build a quote checker", "spec": SPEC,
               "result_report": {"changed": [], "skipped": []}}
    result = pipeline.run(passing)
    assert result["status"] == "packaged"


def test_pipeline_locked_test_change_escalates(config, workspace):
    pipeline = Pipeline(
        config, MockChatbot(), workspace["ledger"], workspace["fingerprints"],
    )
    result = pipeline.run({
        "id": "spec3", "text": "build a quote checker", "spec": SPEC,
        "_changed_paths": ("src/app.py", "tests/test_quote.py"),
    })
    assert result["status"] == "escalated"
    assert result["reason"] == "locked test changed"
    assert result["review"]["kept"] is True


def test_merge_outcome_counts_only_marked_ready(tmp_path):
    from panel.register import LaneScoreStore

    store = LaneScoreStore(tmp_path / "scores.sqlite3")
    assert not record_merge_outcome(
        store, "codex", marked_ready=False, merged=False, fix_rounds=0,
    )
    assert store.merge_readiness() == {"lanes": []}
    assert record_merge_outcome(
        store, "codex", marked_ready=True, merged=True, fix_rounds=0,
    )
    assert record_merge_outcome(
        store, "codex", marked_ready=True, merged=True, fix_rounds=2,
    )
    assert record_merge_outcome(
        store, "codex", marked_ready=True, merged=False, fix_rounds=0,
    )
    assert store.merge_readiness() == {"lanes": [{
        "lane": "codex", "marked_ready": 3,
        "merged_without_fix_rounds": 1, "rate": round(1 / 3, 4),
    }]}
