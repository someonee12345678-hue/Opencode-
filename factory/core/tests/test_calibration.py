"""Bundle B28 part `calibrate`: outcome log, calibration, cutoffs, gate."""

import pytest

from factory.calibration import (
    OutcomeLog,
    calibration_for,
    calibration_report,
    expected_calibration_error,
    fit_calibrator,
    gate_decision,
    preferred_lane,
    reliability_table,
)
from factory.checker import Checker
from factory.gates import PolicyGate


def _log(entries):
    log = OutcomeLog()
    for entry in entries:
        log.record(**entry)
    return log


def _overconfident(lane="lane-a", job_type="code", count=60, logit=False):
    """Made-up records: score 0.95 but only ~half succeed."""
    entries = []
    for i in range(count):
        entry = {"score": 0.95, "lane": lane, "job_type": job_type,
                 "outcome": "merged_clean" if i % 2 == 0 else "needed_fixes"}
        if logit:
            entry["logit"] = 3.0
        entries.append(entry)
    return entries


def _good(lane="lane-b", job_type="code", count=60):
    """Made-up records: high scores at high scores, low at low."""
    entries = []
    for i in range(count):
        high = i % 5 != 0
        entries.append({
            "score": 0.95 if high else 0.2, "lane": lane,
            "job_type": job_type,
            "outcome": "merged_clean" if high else "needed_fixes",
        })
    return entries


def test_outcome_log_records_score_lane_type_and_outcome():
    log = _log([{"score": 0.9, "lane": "lane-a", "job_type": "code",
                 "outcome": "passed_review"}])
    (record,) = log.records()
    assert record["score"] == 0.9 and record["lane"] == "lane-a"
    assert record["job_type"] == "code" and record["success"] is True
    merged = log.record_merge_outcome(
        score=0.7, lane="lane-a", job_type="code",
        marked_ready=True, merged=True, fix_rounds=0)
    assert merged["outcome"] == "merged_clean" and merged["success"]
    fixed = log.record_merge_outcome(
        score=0.7, lane="lane-a", job_type="code",
        marked_ready=True, merged=True, fix_rounds=2)
    assert fixed["outcome"] == "needed_fixes" and not fixed["success"]
    with pytest.raises(ValueError):
        log.record(score=1.5, lane="x", job_type="code", outcome="merged_clean")
    with pytest.raises(ValueError):
        log.record(score=0.5, lane="x", job_type="code", outcome="shrug")


def test_reliability_table_and_ece_punish_overconfidence():
    records = _log(_overconfident()).records()
    table = reliability_table(records)
    top = [row for row in table if row["count"]][-1]
    assert top["mean_score"] == 0.95 and top["success_rate"] == 0.5
    assert expected_calibration_error(records) == pytest.approx(0.45, abs=0.01)
    good = _log(_good()).records()
    assert expected_calibration_error(good) < 0.1


def test_isotonic_calibration_lowers_overconfident_scores():
    log = _log(_overconfident() + _good())
    summary = calibration_for(log.records(), "lane-a", "code", min_samples=50)
    assert summary["status"] == "CALIBRATED"
    assert summary["method"] == "isotonic"
    assert summary["ece_after"] < summary["ece_before"]
    assert summary["sample_count"] == 60


def test_temperature_scaling_used_when_logits_present():
    entries = _overconfident(logit=True)
    calibrator = fit_calibrator(_log(entries).records())
    assert calibrator.method == "temperature"
    assert calibrator.temperature > 1.0  # overconfident logits are softened
    assert calibrator.calibrate(0.95, logit=3.0) < 0.95
    summary = calibration_for(_log(entries).records(), "lane-a", "code",
                              min_samples=50)
    assert summary["method"] == "temperature"
    assert summary["ece_after"] <= summary["ece_before"]


def test_undecided_below_min_samples_keeps_default_and_never_passes_alone():
    log = _log(_good(count=10))
    summary = calibration_for(log.records(), "lane-b", "code", min_samples=50)
    assert summary["status"] == "UNDECIDED"
    assert summary["pass_cutoff"] == 0.8
    assert summary["passes_alone"] is False
    decision = gate_decision(
        score=0.99, lane="lane-b", job_type="code", records=log.records(),
        gate_checks_green=True, register=[], min_samples=50)
    assert decision["action"] == "escalate"
    assert decision["next"] == "micah"


def test_gate_passes_only_above_calibrated_cutoff_with_green_checks():
    log = _log(_good())
    register = [{"name": "stronger", "on": True, "score": 1.0,
                 "capabilities": {"code": "strong"}}]
    passed = gate_decision(
        score=0.95, lane="lane-b", job_type="code", records=log.records(),
        gate_checks_green=True, register=register, min_samples=50)
    assert passed["action"] == "pass"
    red = gate_decision(
        score=0.95, lane="lane-b", job_type="code", records=log.records(),
        gate_checks_green=False, register=register, min_samples=50)
    assert red["action"] == "escalate" and red["next"] == "micah"
    low = gate_decision(
        score=0.2, lane="lane-b", job_type="code", records=log.records(),
        gate_checks_green=True, register=register, min_samples=50)
    assert low["action"] == "escalate" and low["next"] == "stronger"


def test_cutoffs_come_from_data_not_fixed_default():
    log = _log(_good())
    summary = calibration_for(log.records(), "lane-b", "code", min_samples=50)
    assert summary["status"] == "CALIBRATED"
    # The good lane's calibrated pass cutoff is a data-derived score, and
    # its escalate cutoff sits at or below it.
    assert 0.0 < summary["pass_cutoff"] <= 1.0
    assert summary["escalate_cutoff"] <= summary["pass_cutoff"]


def test_preferred_lane_picks_higher_calibrated_success_rate():
    log = _log(_overconfident() + _good())
    register = [{"name": "lane-a", "on": True}, {"name": "lane-b", "on": True}]
    assert preferred_lane(log.records(), register, "code",
                          ["lane-a", "lane-b"], min_samples=50) == "lane-b"
    few = _log(_good(count=5))
    assert preferred_lane(few.records(), register, "code",
                          ["lane-b"], min_samples=50) is None


def test_calibration_report_covers_each_lane_and_type():
    log = _log(_overconfident() + _good(job_type="report"))
    report = calibration_report(log.records(), min_samples=50)
    assert {(r["lane"], r["job_type"]) for r in report} == {
        ("lane-a", "code"), ("lane-b", "report")}


def test_checker_and_policy_gate_use_calibration():
    log = _log(_good())
    checker = Checker({"checker": {"pass_confidence": 0.8}},
                      outcome_log=log, min_samples=50)
    checker.record_outcome(score=0.9, lane="lane-b", job_type="code",
                           outcome="merged_clean")
    summary = checker.calibration("lane-b", "code")
    assert summary["status"] == "CALIBRATED"
    decision = checker.calibrated_gate_decision(
        score=0.95, lane="lane-b", job_type="code", gate_checks_green=True)
    assert decision["action"] == "pass"

    gate = PolicyGate({"gates": {"auto_approve": True}, "checker": {}})
    job, review = {"_changed_paths": ()}, {"kept": True}
    undecided = {"ok": True, "confidence": 0.99,
                 "calibration": {"status": "UNDECIDED", "passes_alone": False}}
    result = gate.decide(job, undecided, "small", review)
    assert result["action"] == "escalate" and result["next"] == "stronger_lane"
    calibrated = {"ok": True, "confidence": 0.99,
                  "calibration": {"status": "CALIBRATED", "passes_alone": True,
                                  "pass_cutoff": 0.9}}
    assert gate.decide(job, calibrated, "small", review)["action"] == "auto_approve"
