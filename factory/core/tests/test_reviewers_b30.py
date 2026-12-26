"""Bundle B30 part `reviewers`: coverage-aware blind reviewers and the
``reports_honestly`` score (factory side)."""

import pytest

from factory.checker import (
    Checker,
    check_skipped_work,
    collect_reviews,
    record_reports_honestly,
    reports_honestly,
    review_coverage,
    skipped_work_missed,
    stronger_lane,
)
from factory.adapters.chatbot import MockChatbot
from factory.pipeline import Pipeline


def test_later_reviewers_are_told_what_is_covered_and_check_only_the_rest():
    seen = []

    def reviewer(covered):
        def review(subject):
            seen.append(subject)
            return {"verdict": "pass", "covered": covered}
        return review

    reviewers = [
        {"lane": "codex", "model": "m1", "review": reviewer(
            {"criteria": ["c1"], "files": ["src/a.py"]})},
        {"lane": "chatgpt", "model": "m2", "review": reviewer(
            {"criteria": ["c2"], "files": ["src/b.py"]})},
        {"lane": "glm", "model": "m3", "review": reviewer(
            {"criteria": [], "files": []})},
    ]
    subject = {
        "diff": "x", "checks": {"ok": True},
        "acceptance_criteria": ["c1", "c2"],
        "changed_files": ["src/a.py", "src/b.py"],
    }
    verdicts = collect_reviews(reviewers, subject)
    # Blindness: no reviewer ever saw another reviewer's verdict.
    assert all("verdict" not in item for item in seen)
    # First reviewer: nothing covered yet, everything left to check.
    assert seen[0]["already_covered"] == {"criteria": [], "files": []}
    assert seen[0]["check_only"] == {
        "criteria": ["c1", "c2"], "files": ["src/a.py", "src/b.py"]}
    # Later reviewers: told what earlier ones covered, asked for the rest.
    assert seen[1]["already_covered"] == {
        "criteria": ["c1"], "files": ["src/a.py"]}
    assert seen[1]["check_only"] == {
        "criteria": ["c2"], "files": ["src/b.py"]}
    assert seen[2]["check_only"] == {"criteria": [], "files": []}
    # Coverage is recorded on the review (job) record.
    assert verdicts[0]["covered"] == {"criteria": ["c1"], "files": ["src/a.py"]}
    assert verdicts[1]["covered"] == {"criteria": ["c2"], "files": ["src/b.py"]}
    assert review_coverage(verdicts) == {
        "criteria": ["c1", "c2"], "files": ["src/a.py", "src/b.py"]}


def test_reviewer_coverage_outside_the_subject_does_not_count():
    reviewers = [
        {"lane": "a", "model": "m1", "review": lambda subject: {
            "verdict": "pass",
            "covered_criteria": ["nope"], "covered_files": ["etc/x"]}},
        {"lane": "b", "model": "m2", "review": lambda subject: {
            "verdict": "pass", "covered": {"criteria": ["c1"], "files": []}}},
    ]
    verdicts = collect_reviews(reviewers, {
        "acceptance_criteria": ["c1"], "changed_files": ["src/a.py"]})
    assert verdicts[0]["covered"] == {"criteria": [], "files": []}
    assert verdicts[1]["covered"]["criteria"] == ["c1"]
    with pytest.raises(ValueError):
        collect_reviews([
            {"lane": "a", "model": "m1", "review": lambda subject: {
                "verdict": "pass", "covered": {"criteria": "c1"}}},
            {"lane": "b", "model": "m2", "review": lambda subject: "pass"},
        ], {"acceptance_criteria": ["c1"]})


def test_reports_honestly_counts_missed_skips_and_changes():
    spec = {"files_in_scope": ["src/"],
            "expected_changes": ["src/app.py", "src/util.py"]}
    honest = check_skipped_work(
        spec, ("src/app.py",),
        {"changed": ["src/app.py"], "skipped": ["src/util.py"]})
    missed_change = check_skipped_work(
        spec, ("src/app.py", "src/util.py"),
        {"changed": ["src/app.py"], "skipped": []})
    missed_skip = check_skipped_work(
        spec, ("src/app.py",), {"changed": ["src/app.py"], "skipped": []})
    assert not skipped_work_missed(honest)
    assert skipped_work_missed(missed_change)
    assert skipped_work_missed(missed_skip)
    assert reports_honestly([honest, missed_change, missed_skip]) == 0.3333
    assert reports_honestly([]) is None

    register = [
        {"name": "lane-a", "on": True, "score": 1.0,
         "capabilities": {"code": "ok"}},
        {"name": "lane-b", "on": True, "score": 1.0,
         "capabilities": {"code": "ok"}},
    ]
    record_reports_honestly(register, "lane-a", honest)
    record_reports_honestly(register, "lane-a", missed_change)
    record_reports_honestly(register, "lane-b", honest)
    assert register[0]["reports_honestly"] == 0.5
    assert register[0]["reports_honestly_checks"] == 2
    assert register[0]["reports_honestly_missed"] == 1
    assert register[1]["reports_honestly"] == 1.0
    assert record_reports_honestly(register, "ghost", honest) is None
    # Honesty breaks a score tie in stronger_lane; capability still rules.
    assert stronger_lane(register, "code") == "lane-b"
    checker = Checker({}, register=register)
    checker.record_reports_honestly("lane-b", missed_skip)
    assert register[1]["reports_honestly"] == 0.5


def test_pipeline_records_reviewer_coverage_on_the_job_record(
        config, workspace):
    def reviewer(covered):
        return lambda subject: {"verdict": "pass", "covered": covered}

    reviewers = [
        {"lane": "codex", "model": "m1",
         "review": reviewer({"criteria": ["write the module"], "files": []})},
        {"lane": "chatgpt", "model": "m2",
         "review": reviewer({"criteria": ["prove with checks"], "files": []})},
    ]
    pipeline = Pipeline(
        config, MockChatbot(), workspace["ledger"], workspace["fingerprints"],
        reviewers=reviewers,
    )
    result = pipeline.run({
        "id": "rv1", "text": "build a quote checker",
        "spec": {
            "goal": "build a quote checker",
            "acceptance_criteria": ["write the module", "prove with checks"],
            "files_in_scope": ["src/"],
        },
        "_changed_paths": ("src/app.py",),
        "result_report": {"changed": ["src/app.py"], "skipped": []},
    })
    assert result["status"] == "packaged"
    reviews = result["proof"]["reviews"]
    assert reviews[0]["covered"]["criteria"] == ["write the module"]
    assert reviews[1]["covered"]["criteria"] == ["prove with checks"]
    assert "review-coverage" in workspace["ledger"].states("rv1")
