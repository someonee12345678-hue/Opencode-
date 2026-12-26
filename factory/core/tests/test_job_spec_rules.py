"""Bundle B28 part `spec`: hand-off cap, tie-break order, baseline.

Rule 2 lives in the job spec's lane limits (``max_handoffs``, default 3);
rule 3 is the fixed tie-break order in ``factory.checker``; rule 4 is
the single-lane baseline comparison in ``factory.baseline``.
"""

import pytest

from factory.baseline import record_comparison, run_baseline_comparison
from factory.checker import TIE_BREAK_ORDER, Checker, resolve_tie
from factory.calibration import OutcomeLog
from factory.job_spec import DEFAULT_HANDOFF_CAP, JobSpec


def test_handoff_cap_defaults_to_three_and_reads_lane_limits():
    assert DEFAULT_HANDOFF_CAP == 3
    plain = JobSpec.from_dict({"goal": "g"})
    assert plain.handoff_cap() == 3
    assert plain.handoff_cap("codex") == 3

    per_lane = JobSpec.from_dict({
        "goal": "g", "lane_limits": {"codex": {"max_handoffs": 1}},
    })
    assert per_lane.handoff_cap("codex") == 1
    assert per_lane.handoff_cap("factory") == 3

    wildcard = JobSpec.from_dict({
        "goal": "g",
        "lane_limits": {"*": {"max_handoffs": 2}, "codex": {"max_handoffs": 5}},
    })
    assert wildcard.handoff_cap("codex") == 5
    assert wildcard.handoff_cap("factory") == 2
    # The cap round-trips through the spec dict.
    assert JobSpec.from_dict(wildcard.to_dict()).handoff_cap("factory") == 2


REGISTER = [
    {"name": "alpha", "on": True, "capabilities": {"code": "strong"}, "score": 0.9},
    {"name": "beta", "on": True, "capabilities": {"code": "ok"}, "score": 0.7},
    {"name": "gamma", "on": True, "capabilities": {"code": "strong"}, "score": 0.8},
]


def candidate(lane, answer, *, checks=True, locked=True, calibrated=None):
    return {"lane": lane, "answer": answer, "checks_ok": checks,
            "locked_tests_ok": locked, "calibrated_confidence": calibrated}


def test_tie_break_order_is_the_fixed_order():
    assert TIE_BREAK_ORDER == (
        "deterministic_checks", "locked_tests",
        "calibrated_confidence", "lane_rank",
    )


def test_tie_break_deterministic_checks_win_first():
    result = resolve_tie([
        candidate("alpha", "A", checks=False, calibrated=0.99),
        candidate("beta", "B", checks=True, calibrated=0.1),
    ], REGISTER)
    assert result["status"] == "settled"
    assert result["answer"] == "B"


def test_tie_break_locked_tests_beat_calibrated_confidence():
    result = resolve_tie([
        candidate("alpha", "A", locked=False, calibrated=0.99),
        candidate("beta", "B", locked=True, calibrated=0.1),
    ], REGISTER)
    assert result["status"] == "settled"
    assert result["answer"] == "B"


def test_tie_break_calibrated_confidence_beats_lane_rank():
    result = resolve_tie([
        candidate("alpha", "A", calibrated=0.4),
        candidate("beta", "B", calibrated=0.9),
    ], REGISTER)
    assert result["status"] == "settled"
    assert result["answer"] == "B"
    # An UNDECIDED lane (no calibrated rate) ranks below a calibrated one.
    result = resolve_tie([
        candidate("alpha", "A", calibrated=None),
        candidate("beta", "B", calibrated=0.5),
    ], REGISTER)
    assert result["answer"] == "B"


def test_tie_break_lane_rank_is_last_and_same_answer_agrees():
    result = resolve_tie([
        candidate("beta", "same"),
        candidate("alpha", "same"),
    ], REGISTER)
    assert result["status"] == "settled"
    assert result["winner"]["lane"] == "alpha"


def test_tie_break_unsettled_split_escalates_to_stronger_lane():
    # Two attempts from the same lane tie on every key — checks, locked
    # tests, calibrated confidence and lane rank — but give different
    # answers; the split goes to the next stronger lane.
    result = resolve_tie([
        candidate("beta", "A", calibrated=0.9),
        candidate("beta", "G", calibrated=0.9),
    ], REGISTER)
    assert result["status"] == "escalate"
    assert result["next"] == "alpha"
    assert {item["answer"] for item in result["tied"]} == {"A", "G"}
    # Different lanes never reach escalation on rank alone: rank settles.
    result = resolve_tie([
        candidate("gamma", "G", calibrated=0.9),
        candidate("alpha", "A", calibrated=0.9),
    ], REGISTER)
    assert result["status"] == "settled"
    assert result["answer"] == "A"


def test_tie_break_never_averages_and_caps_parallel_attempts():
    with pytest.raises(ValueError):
        resolve_tie([candidate("alpha", i) for i in range(5)], REGISTER)
    result = resolve_tie([
        candidate("alpha", 10, calibrated=0.9),
        candidate("beta", 20, calibrated=0.9),
    ], REGISTER)
    # beta outranks nothing here: alpha wins on lane rank, answer kept whole.
    assert result["status"] == "settled"
    assert result["answer"] == 10


def test_checker_resolve_tie_uses_calibrated_confidence():
    log = OutcomeLog()
    for _ in range(60):
        log.record(score=0.95, lane="beta", job_type="code",
                   outcome="passed_review")
    checker = Checker({}, register=REGISTER, outcome_log=log)
    result = checker.resolve_tie([
        candidate("alpha", "A"),   # no records: UNDECIDED
        candidate("beta", "B"),    # calibrated from the outcome log
    ])
    assert result["status"] == "settled"
    assert result["answer"] == "B"


def test_job_spec_resolve_disagreement_delegates():
    result = JobSpec.resolve_disagreement([
        candidate("beta", "B", checks=False),
        candidate("alpha", "A", checks=True),
    ], REGISTER)
    assert result["answer"] == "A"


def _runner(scores):
    def run(job):
        return {"score": scores[job], "tokens": 100, "seconds": 2.0}
    return run


def test_baseline_keep_drop_and_undecided():
    jobs = ["j1", "j2", "j3", "j4", "j5"]
    single = _runner({job: 0.6 for job in jobs})
    better = _runner({job: 0.8 for job in jobs})
    comparison = run_baseline_comparison(jobs, single, better)
    assert comparison["verdict"] == "KEEP"
    assert comparison["single"]["score"] == 0.6
    assert comparison["multi"]["score"] == 0.8
    assert comparison["single"]["tokens"] == 500
    assert comparison["multi"]["seconds"] == 10.0

    # Equal is not beating the baseline: DROP.
    assert run_baseline_comparison(jobs, single, single)["verdict"] == "DROP"
    worse = _runner({job: 0.5 for job in jobs})
    assert run_baseline_comparison(jobs, single, worse)["verdict"] == "DROP"

    # Too few sample jobs to tell: UNDECIDED, even when multi looks better.
    few = run_baseline_comparison(jobs[:2], single, better)
    assert few["verdict"] == "UNDECIDED"
    assert few["single"]["jobs"] == 2


def test_baseline_comparison_records_in_capability_register(tmp_path):
    from panel.register import LaneScoreStore

    store = LaneScoreStore(tmp_path / "scores.sqlite3")
    jobs = ["j1", "j2", "j3", "j4", "j5"]
    comparison = run_baseline_comparison(
        jobs, _runner({job: 0.6 for job in jobs}),
        _runner({job: 0.8 for job in jobs}),
    )
    record = record_comparison(store, "best-of-3", "code", comparison)
    assert record["verdict"] == "KEEP"
    assert store.setup_comparisons() == [{
        "setup": "best-of-3", "kind": "code", "verdict": "KEEP",
        "sample_count": 5,
        "single": {"score": 0.6, "tokens": 500, "seconds": 10.0},
        "multi": {"score": 0.8, "tokens": 500, "seconds": 10.0},
    }]
    with pytest.raises(ValueError):
        record_comparison(store, "best-of-3", "code",
                          {"verdict": "MAYBE", "single": {}, "multi": {}})
