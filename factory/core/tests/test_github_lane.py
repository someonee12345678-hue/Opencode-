"""Network-free contract tests for the GitHub lane."""

import json

import pytest

from factory.github_lane import GitHubLane
from panel.register import LaneScoreStore


class Result:
    def __init__(self, payload=None, returncode=0):
        self.returncode = returncode
        self.stdout = (
            payload if isinstance(payload, str) else json.dumps(payload)
        )
        self.stderr = ""


class MemoryLedger:
    def __init__(self):
        self.events = []

    def record(self, job, state, detail=""):
        self.events.append({"job": job, "state": state, "detail": detail})

    def entries(self, job):
        return [item for item in self.events if item["job"] == str(job)]


class ScriptedGH:
    def __init__(self, issue, pr, status, checks):
        self.issue = issue
        self.pr = pr
        self.status = status
        self.checks = checks
        self.files = [{"filename": "src/fix.py", "status": "modified"}]
        self.calls = []

    def __call__(self, args, **kwargs):
        self.calls.append((args, kwargs))
        if args[1:3] == ["issue", "view"]:
            return Result(self.issue)
        if args[1:3] == ["pr", "view"]:
            return Result(self.pr)
        if args[1] == "api" and "/pulls/31/files?" in args[2]:
            return Result(self.files)
        if args[1] == "api" and args[2].endswith("/status"):
            return Result(self.status)
        if args[1] == "api" and "/check-runs?" in args[2]:
            return Result(self.checks)
        if args[1:3] == ["pr", "edit"]:
            label = args[-1]
            labels = self.pr.setdefault("labels", [])
            if "--add-label" in args:
                if not any(item.get("name") == label for item in labels):
                    labels.append({"name": label})
            else:
                self.pr["labels"] = [
                    item for item in labels if item.get("name") != label
                ]
            return Result("")
        raise AssertionError("unexpected command: %r" % (args,))


class ScreenshotGH(ScriptedGH):
    def __init__(self, *args):
        super().__init__(*args)
        self.files = [{"filename": "panel/ui/index.html", "status": "modified"}]
        self.comments = []

    def __call__(self, args, **kwargs):
        if args[1:3] == ["api", "repos/o/r/issues/31/comments?per_page=100&page=1"]:
            self.calls.append((args, kwargs))
            return Result(self.comments)
        if args[1:5] == ["api", "--method", "POST", "repos/o/r/issues/31/comments"]:
            self.calls.append((args, kwargs))
            comment = {
                "id": len(self.comments) + 1,
                "body": json.loads(kwargs["input"])["body"],
                "user": {"login": "factory-bot"},
                "html_url": "https://github.example/comment",
            }
            self.comments.append(comment)
            return Result(comment)
        if args[1:3] == ["api", "repos/o/r/issues/comments/1"]:
            self.calls.append((args, kwargs))
            return Result(self.comments[0])
        return super().__call__(args, **kwargs)


def _objects(head="abc123", proof_label=False):
    labels = [{"name": "proof-green"}] if proof_label else []
    issue = {
        "number": 7,
        "state": "OPEN",
        "assignees": [{"login": "copilot-swe-agent"}],
        "labels": labels,
        "closedByPullRequestsReferences": [{"number": 31}],
    }
    pr = {
        "number": 31,
        "url": "https://github.example/o/r/pull/31",
        "isDraft": True,
        "state": "OPEN",
        "headRefName": "copilot/fix",
        "headRefOid": head,
        "author": {"login": "copilot-swe-agent[bot]"},
        "headRepository": {"nameWithOwner": "o/r"},
        "headRepositoryOwner": {"login": "o"},
        "closingIssuesReferences": [{"number": 7}],
        "labels": labels,
    }
    status = {
        "sha": head,
        "statuses": [{
            "context": "Factory",
            "state": "success",
            "sha": head,
            "creator": {"login": "github-actions[bot]"},
        }],
    }
    checks = {
        "total_count": 1,
        "check_runs": [
            {
                "name": "Tests",
                "head_sha": head,
                "status": "completed",
                "conclusion": "success",
                "app": {"slug": "github-actions"},
            }
        ]
    }
    return issue, pr, status, checks


def _screenshot_proof():
    return {
        "status": "captured",
        "head": "abc1234",
        "files": ["ui-before.png", "ui-after.png"],
        "links": [
            "https://github.com/user-attachments/assets/00000000-0000-0000-0000-000000000001",
            "https://github.com/user-attachments/assets/00000000-0000-0000-0000-000000000002",
        ],
    }


def test_screenshot_attachment_rechecks_draft_and_posts_confirmed_comment():
    issue, pr, status, checks = _objects(head="abc1234")
    runner = ScriptedGH(issue, pr, status, checks)
    lane = GitHubLane("o/r", MemoryLedger(), runner=runner)
    comments = []
    lane.create_comment = lambda repo, number, body: (
        comments.append((repo, number, body)) or {"url": "https://github.example/comment"}
    )
    outcome = lane.attach_screenshot_proof({"number": 7}, _screenshot_proof())
    assert outcome["status"] == "attached"
    assert comments[0][:2] == ("o/r", 31)
    assert "`abc1234`" in comments[0][2]
    assert _screenshot_proof()["links"][0] in comments[0][2]
    assert sum(args[1:3] == ["pr", "view"] for args, _ in runner.calls) == 3


def test_screenshot_attachment_rejects_stale_untrusted_and_unsafe_links():
    issue, pr, status, checks = _objects(head="abc1234")
    runner = ScriptedGH(issue, pr, status, checks)
    lane = GitHubLane("o/r", MemoryLedger(), runner=runner)
    comments = []
    lane.create_comment = lambda *args: comments.append(args)
    proof = _screenshot_proof()
    proof["links"][0] += "?credential=bad"
    assert lane.attach_screenshot_proof({"number": 7}, proof)["reason"] == "invalid-proof"
    assert not runner.calls
    pr["headRefOid"] = "def456"
    assert lane.attach_screenshot_proof({"number": 7}, _screenshot_proof())["reason"] == "stale-or-unassociated"
    pr["headRefOid"] = "abc1234"
    pr["isDraft"] = False
    assert lane.attach_screenshot_proof({"number": 7}, _screenshot_proof())["reason"] == "stale-or-unassociated"
    assert not comments


def test_screenshot_attachment_reports_head_change_after_post():
    issue, pr, status, checks = _objects(head="abc1234")
    runner = ScriptedGH(issue, pr, status, checks)
    lane = GitHubLane("o/r", MemoryLedger(), runner=runner)

    def post(*args):
        pr["headRefOid"] = "def456"
        return {"url": "https://github.example/comment"}

    lane.create_comment = post
    assert lane.attach_screenshot_proof({"number": 7}, _screenshot_proof()) == {
        "status": "blocked", "reason": "stale-after-comment",
    }


def test_observed_draft_shim_attempts_screenshot_attachment():
    issue, pr, status, checks = _objects(head="abc1234")
    lane = GitHubLane("o/r", MemoryLedger(), runner=ScriptedGH(issue, pr, status, checks))
    lane.create_comment = lambda *args: {"url": "https://github.example/comment"}
    result = {"proof": {"ok": True}, "screenshot_proof": _screenshot_proof()}

    assert lane.open_draft_pr({"number": 7}, result, "copilot/fix") == pr["url"]
    assert result["screenshot_proof"]["linked_to_pull_request"] is True


def test_github_reconciliation_posts_skip_once_for_exact_ui_head():
    issue, pr, status, checks = _objects(head="abc1234")
    runner = ScreenshotGH(issue, pr, status, checks)
    lane = GitHubLane("o/r", MemoryLedger(), runner=runner)

    first = lane.reconcile_job({"number": 7})
    second = lane.reconcile_job({"number": 7})

    assert first["screenshot_proof"]["linked_to_pull_request"] is True
    assert second["screenshot_proof"]["linked_to_pull_request"] is True
    assert len(runner.comments) == 1
    assert runner.comments[0]["body"] == (
        "Screenshot proof skipped for head `abc1234`: "
        "sandbox-snapshots-unavailable."
    )


def test_github_reconciliation_does_not_post_skip_after_head_changes():
    issue, pr, status, checks = _objects(head="abc1234")

    class HeadChanges(ScreenshotGH):
        def __init__(self, *args):
            super().__init__(*args)
            self.issue_reads = 0

        def __call__(self, args, **kwargs):
            if args[1:3] == ["issue", "view"]:
                self.issue_reads += 1
                if self.issue_reads == 3:
                    self.pr["headRefOid"] = "def5678"
            return super().__call__(args, **kwargs)

    runner = HeadChanges(issue, pr, status, checks)
    outcome = GitHubLane("o/r", MemoryLedger(), runner=runner).reconcile_job({"number": 7})
    assert outcome["screenshot_proof"]["attachment_status"]["reason"] == "stale-or-unassociated"
    assert runner.comments == []


def test_github_reconciliation_does_not_post_skip_without_green_allowed_proof():
    for case in ("red", "stale-check", "protected"):
        issue, pr, status, checks = _objects(head="abc1234")
        runner = ScreenshotGH(issue, pr, status, checks)
        if case == "red":
            checks["check_runs"][0]["conclusion"] = "failure"
        elif case == "stale-check":
            checks["check_runs"][0]["head_sha"] = "def5678"
        else:
            runner.files.append({"filename": "infra/config", "status": "modified"})
        lane = GitHubLane("o/r", MemoryLedger(), runner=runner, protected_paths=["infra/"])
        outcome = lane.reconcile_job({"number": 7})
        assert outcome["status"] == "blocked"
        assert "screenshot_proof" not in outcome
        assert runner.comments == []


def test_github_rechecks_proof_before_posting_skip():
    issue, pr, status, checks = _objects(head="abc1234")

    class ProofRevoked(ScreenshotGH):
        def __init__(self, *args):
            super().__init__(*args)
            self.status_reads = 0

        def __call__(self, args, **kwargs):
            if args[1] == "api" and args[2].endswith("/status"):
                self.status_reads += 1
                if self.status_reads == 2:
                    self.status["statuses"][0]["state"] = "failure"
            return super().__call__(args, **kwargs)

    runner = ProofRevoked(issue, pr, status, checks)
    outcome = GitHubLane("o/r", MemoryLedger(), runner=runner).reconcile_job({"number": 7})
    assert outcome["screenshot_proof"]["attachment_status"]["reason"] == "proof-not-green"
    assert runner.comments == []


def test_screenshot_links_do_not_also_post_skip():
    issue, pr, status, checks = _objects(head="abc1234")
    runner = ScreenshotGH(issue, pr, status, checks)
    lane = GitHubLane("o/r", MemoryLedger(), runner=runner)
    result = {"proof": {"ok": True}, "screenshot_proof": _screenshot_proof()}

    assert lane.open_draft_pr({"number": 7}, result, "copilot/fix") == pr["url"]
    assert result["screenshot_proof"]["linked_to_pull_request"] is True
    assert len(runner.comments) == 1
    assert "Screenshot proof supplied" in runner.comments[0]["body"]


def test_phone_pr_proof_requires_expected_branch_and_green_checks():
    issue, pr, status, checks = _objects()
    pr["headRefName"] = "deepseek/7"
    runner = ScriptedGH(issue, pr, status, checks)
    lane = GitHubLane("o/r", MemoryLedger(), runner=runner, protected_paths=["infra/"])
    job = {"id": "phone-job"}
    reviews = []
    outcome = lane.reconcile_phone_pr(job, 31, 7, lambda data: (
        reviews.append(data) or {"status": "requested"}
    ))
    assert outcome["status"] == "proof-green"
    assert reviews[0]["head"] == "abc123"
    assert any(label["name"] == "proof-green" for label in pr["labels"])
    pr["headRefName"] = "deepseek/8"
    outcome = lane.reconcile_phone_pr(job, 31, 7)
    assert outcome["status"] == "blocked"
    assert not any(label["name"] == "proof-green" for label in pr["labels"])


def test_phone_pr_refuses_red_checks_and_protected_paths():
    issue, pr, status, checks = _objects()
    pr["headRefName"] = "codex/issue-7"
    runner = ScriptedGH(issue, pr, status, checks)
    lane = GitHubLane("o/r", MemoryLedger(), runner=runner, protected_paths=["infra/"])
    checks["check_runs"][0]["conclusion"] = "failure"
    assert lane.reconcile_phone_pr({"id": "p"}, 31, 7)["status"] == "blocked"
    checks["check_runs"][0]["conclusion"] = "success"
    runner.files = [{"filename": "infra/secret.cfg", "status": "modified"}]
    assert lane.reconcile_phone_pr({"id": "p"}, 31, 7)["reason"] == "protected-path"


def test_fetch_includes_unassigned_labeled_issues_for_later_assignment():
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        return Result(
            [
                {
                    "number": 1,
                    "title": "take",
                    "body": "body",
                    "assignees": [{"login": "copilot-swe-agent"}],
                },
                {
                    "number": 2,
                    "title": "leave",
                    "body": "other",
                    "assignees": [{"login": "human"}],
                },
            ]
        )

    lane = GitHubLane("o/r", None, runner=run)
    jobs = lane.fetch_jobs()

    assert [job["number"] for job in jobs] == [1, 2]
    assert jobs[1]["assigned_to_copilot"] is False
    assert lane.fetch_jobs() == []
    assert calls[0][-2:] == ["--json", "number,title,body,url,assignees"]


def test_create_job_issue_reconciles_marker_without_duplicate_issue():
    runner_calls = []

    def run(args, **kwargs):
        runner_calls.append(args)
        if args[1:3] == ["issue", "list"]:
            marker_job = GitHubLane("o/r", None)._job_marker({"id": "job-9"})
            return Result(
                [
                    {
                        "number": 12,
                        "title": "Factory: job-9",
                        "body": marker_job + "\n\ndo it",
                        "url": "https://github.example/o/r/issues/12",
                        "state": "OPEN",
                        "assignees": [{"login": "copilot-swe-agent"}],
                    }
                ]
            )
        raise AssertionError("duplicate create attempted")

    lane = GitHubLane("o/r", MemoryLedger(), runner=run)

    result = lane.create_job_issue({"id": "job-9", "text": "do it"})

    assert result["number"] == 12
    assert result["duplicate"] is True
    assert all(args[1:3] != ["issue", "create"] for args in runner_calls)


def test_create_job_issue_uses_rest_agent_assignment_via_stdin(monkeypatch):
    commands = []
    monkeypatch.setenv("FACTORY_GITHUB_TOKEN", "value-not-logged")

    def run(args, **kwargs):
        commands.append((args, kwargs))
        if args[1:3] == ["issue", "list"]:
            return Result([])
        if args[1:3] == ["api", "--method"]:
            assert "value-not-logged" not in repr(args)
            payload = json.loads(kwargs["input"])
            assert payload["assignees"] == ["copilot-swe-agent[bot]"]
            assert payload["agent_assignment"] == {
                "target_repo": "o/r",
                "base_branch": "main",
            }
            return Result({"number": 20, "html_url": "https://github.example/o/r/issues/20"})
        raise AssertionError("unexpected command")

    lane = GitHubLane(
        "o/r",
        MemoryLedger(),
        token_env="FACTORY_GITHUB_TOKEN",
        runner=run,
    )

    result = lane.create_job_issue({"id": "new-job", "text": "implement"})

    assert result["number"] == 20
    assert commands[1][1]["env"]["GH_TOKEN"] == "value-not-logged"
    assert "value-not-logged" not in repr(commands[1][0])


def test_reconcile_requires_explicit_association_and_exact_head_checks():
    issue, pr, status, checks = _objects()
    runner = ScriptedGH(issue, pr, status, checks)
    reviews = []
    lane = GitHubLane("o/r", None, runner=runner)

    def request_review(summary):
        reviews.append(summary)
        return {"status": "requested"}

    result = lane.reconcile_job(
        {"id": "issue-7", "number": 7},
        request_review,
    )

    assert result["status"] == "proof-green"
    assert result["url"] == pr["url"]
    assert result["head"] == "abc123"
    assert reviews == [
        {
            "number": 31,
            "url": pr["url"],
            "head": "abc123",
            "head_ref": "copilot/fix",
            "issue": 7,
            "draft": True,
        }
    ]
    edit = next(call for call in runner.calls if call[0][1:3] == ["pr", "edit"])
    assert "--add-label" in edit[0]
    assert "proof-green" in edit[0]
    lane.reconcile_job({"id": "issue-7", "number": 7}, request_review)
    assert len(reviews) == 2


def test_reconcile_revokes_proof_for_red_current_head():
    issue, pr, status, checks = _objects(head="new-head", proof_label=True)
    status["statuses"][0]["state"] = "failure"
    runner = ScriptedGH(issue, pr, status, checks)
    lane = GitHubLane("o/r", None, runner=runner)

    result = lane.reconcile_job(
        7,
        review_helper=lambda _pr: {"status": "requested"},
    )

    assert result["status"] == "blocked"
    assert result["reason"] == "red"
    edit = next(call for call in runner.calls if call[0][1:3] == ["pr", "edit"])
    assert "--remove-label" in edit[0]


def test_reconcile_blocks_when_test_manifest_reports_regression():
    issue, pr, status, checks = _objects()
    runner = ScriptedGH(issue, pr, status, checks)
    observed = []

    def manifest_check(job, pull):
        observed.append((job["id"], pull["number"]))
        return {"ok": False, "reason": "test removed"}

    lane = GitHubLane(
        "o/r", None, runner=runner, test_manifest_check=manifest_check,
    )
    result = lane.reconcile_job({"id": "job-7", "number": 7})

    assert result["status"] == "blocked"
    assert result["reason"] == "test-manifest: test removed"
    assert observed == [("job-7", 31)]
    assert not any(
        item.get("name") == "proof-green" for item in pr["labels"]
    )


@pytest.mark.parametrize(
    ("state", "baseline", "expected", "score"),
    [
        ("MERGED", "abc123", "merged_as_is", 1.0),
        ("MERGED", "old-head", "merged_after_changes", 0.5),
        ("CLOSED", "abc123", "closed", 0.0),
    ],
)
def test_closed_pull_request_outcome_updates_per_lane_kind_score(
    tmp_path, state, baseline, expected, score,
):
    issue, pr, status, checks = _objects()
    score_store = LaneScoreStore(tmp_path / "scores.sqlite")
    score_store.set_baseline("copilot-agent", "code", "o/r#pr-31", baseline)
    pr["state"] = state
    runner = ScriptedGH(issue, pr, status, checks)
    lane = GitHubLane(
        "o/r", MemoryLedger(), runner=runner, score_store=score_store,
    )

    outcome = lane.reconcile_job({"id": "job-7", "number": 7, "kind": "code"})

    assert outcome["status"] == "terminal"
    assert outcome["outcome"] == expected
    assert outcome["score"] == score
    assert score_store.score("copilot-agent", "code") == score
    assert score_store.score("copilot-agent", "chat") == 0.5


def test_reconcile_rejects_stale_tests_and_ambiguous_factory_status():
    issue, pr, status, checks = _objects(head="right")
    checks["check_runs"][0]["head_sha"] = "old"
    runner = ScriptedGH(issue, pr, status, checks)
    lane = GitHubLane("o/r", None, runner=runner)
    assert lane.reconcile_job(7)["reason"] == "red"

    issue, pr, status, checks = _objects(head="right")
    status["statuses"].append(
        {"context": "Factory", "state": "success", "sha": "right"}
    )
    runner = ScriptedGH(issue, pr, status, checks)
    lane = GitHubLane("o/r", None, runner=runner)
    assert lane.reconcile_job(7)["reason"] == "ambiguous"


def test_reconcile_does_not_guess_pr_from_similar_data():
    issue, pr, status, checks = _objects()
    pr["closingIssuesReferences"] = [{"number": 8}]
    runner = ScriptedGH(issue, pr, status, checks)

    result = GitHubLane("o/r", None, runner=runner).reconcile_job(7)

    assert result == {"status": "waiting", "reason": "ambiguous"}
    assert not any(call[0][1] == "api" for call in runner.calls)


def test_local_mock_proof_is_never_enough_to_open_a_pr():
    lane = GitHubLane(
        "o/r",
        None,
        runner=lambda args, **kwargs: (_ for _ in ()).throw(
            AssertionError("must not create a PR")
        ),
    )
    result = {
        "proof": {"ok": False},
        "rollback_plan": {"restore": "previous"},
    }

    assert lane.open_draft_pr({"id": "issue-1", "number": 1}, result, "branch") is None


def test_assign_existing_unassigned_issue_uses_explicit_agent_assignment():
    calls = []
    issue, _pr, _status, _checks = _objects()
    issue["assignees"] = []

    def run(args, **kwargs):
        calls.append((args, kwargs))
        if args[1:3] == ["issue", "view"]:
            return Result(issue)
        if args[1:3] == ["issue", "list"]:
            return Result([])
        payload = json.loads(kwargs["input"])
        assert payload["assignees"] == ["copilot-swe-agent[bot]"]
        assert payload["agent_assignment"]["target_repo"] == "o/r"
        return Result("")

    result = GitHubLane(
        "o/r", MemoryLedger(), runner=run
    ).assign_issue(7)

    assert result == {"status": "assigned", "number": 7, "duplicate": False}
    assert calls[-1][0][1:4] == ["api", "--method", "PATCH"]


def test_reconcile_blocks_protected_actual_pr_file_before_review():
    issue, pr, status, checks = _objects()
    runner = ScriptedGH(issue, pr, status, checks)
    calls = 0

    def review(_summary):
        nonlocal calls
        calls += 1

    result = GitHubLane(
        "o/r", None, protected_paths=["src"], runner=runner
    ).reconcile_job(7, review)

    assert result["reason"] == "protected-path"
    assert calls == 0


def test_reconcile_checks_previous_filename_of_rename():
    issue, pr, status, checks = _objects()
    runner = ScriptedGH(issue, pr, status, checks)
    runner.files = [{
        "filename": "src/safe.py",
        "previous_filename": "runner/protected.py",
        "status": "renamed",
    }]

    result = GitHubLane(
        "o/r", None, protected_paths=["runner"], runner=runner
    ).reconcile_job(7)

    assert result["reason"] == "protected-path"


def test_reconcile_requires_trusted_copilot_same_repo_head():
    for key, value, reason in (
        ("author", {"login": "human"}, "untrusted-author"),
        ("headRefName", "feature/fix", "untrusted-head-branch"),
        (
            "headRepository",
            {"nameWithOwner": "other/r"},
            "foreign-head-repository",
        ),
    ):
        issue, pr, status, checks = _objects()
        pr[key] = value
        result = GitHubLane(
            "o/r", None, runner=ScriptedGH(issue, pr, status, checks)
        ).reconcile_job(7)
        assert result["reason"] == reason


def test_review_helper_result_controls_review_requested_ledger():
    class Ledger:
        def __init__(self):
            self.events = []

        def record(self, job, state, detail):
            self.events.append((job, state, detail))

    issue, pr, status, checks = _objects()
    ledger = Ledger()
    lane = GitHubLane(
        "o/r",
        ledger,
        runner=ScriptedGH(issue, pr, status, checks),
    )

    result = lane.reconcile_job(
        7,
        review_helper=lambda _summary: {"status": "request_unconfirmed"},
    )

    assert result["reason"] == "review-unconfirmed"
    assert not any(state == "review-requested" for _, state, _ in ledger.events)


def test_issue_create_failure_is_durable_and_never_blindly_retried():
    ledger = MemoryLedger()
    posts = 0

    def run(args, **kwargs):
        nonlocal posts
        if args[1:3] == ["issue", "list"]:
            return Result([])
        if args[1:3] == ["api", "--method"]:
            posts += 1
            return Result({}, returncode=1)
        raise AssertionError("unexpected command: %r" % (args,))

    job = {"id": "eventual-create", "text": "implement"}
    assert GitHubLane("o/r", ledger, runner=run).create_job_issue(job) is None
    assert GitHubLane("o/r", ledger, runner=run).create_job_issue(job) is None

    assert posts == 1
    assert ledger.events[-1]["state"] == "issue-blocked"


def test_assignment_failure_is_durable_and_not_retried_while_unassigned():
    ledger = MemoryLedger()
    issue, _pr, _status, _checks = _objects()
    issue["assignees"] = []
    patches = 0

    def run(args, **kwargs):
        nonlocal patches
        if args[1:3] == ["issue", "view"]:
            return Result(issue)
        if args[1:3] == ["issue", "list"]:
            return Result([])
        if args[1:3] == ["api", "--method"]:
            patches += 1
            return Result("", returncode=1)
        raise AssertionError("unexpected command: %r" % (args,))

    first = GitHubLane("o/r", ledger, runner=run).assign_issue(7)
    second = GitHubLane("o/r", ledger, runner=run).assign_issue(7)

    assert first["reason"] == "assign-failed"
    assert second["reason"] == "assignment-outcome-unknown"
    assert patches == 1


def test_existing_marker_with_conflicting_content_is_rejected():
    marker = GitHubLane("o/r", None)._job_marker({"id": "same-id"})

    def run(args, **kwargs):
        if args[1:3] == ["issue", "list"]:
            return Result([{
                "number": 44,
                "title": "Some other task",
                "body": marker + "\n\nother content",
                "state": "OPEN",
                "assignees": [{"login": "copilot-swe-agent[bot]"}],
            }])
        raise AssertionError("must not mutate conflicting issue")

    result = GitHubLane(
        "o/r",
        MemoryLedger(),
        runner=run,
    ).create_job_issue({"id": "same-id", "text": "intended content"})

    assert result is None


def test_reconcile_requires_label_to_survive_final_reread():
    issue, pr, status, checks = _objects()
    pr_reads = 0

    class MissingFinalLabel(ScriptedGH):
        def __call__(self, args, **kwargs):
            nonlocal pr_reads
            if args[1:3] == ["pr", "view"]:
                pr_reads += 1
                value = dict(pr)
                if pr_reads >= 3:
                    value["labels"] = []
                return Result(value)
            return super().__call__(args, **kwargs)

    result = GitHubLane(
        "o/r",
        None,
        runner=MissingFinalLabel(issue, pr, status, checks),
    ).reconcile_job(7)

    assert result["reason"] == "stale"


def test_fetch_jobs_saves_full_text_before_shortening():
    # H8: a long request keeps its ending — the full body is saved (and
    # journalled) before the 6000-char copy is made.
    body = "start-" + ("x" * 7000) + "-THE ENDING"

    def run(args, **kwargs):
        return Result(
            [
                {
                    "number": 5,
                    "title": "long",
                    "body": body,
                    "assignees": [{"login": "copilot-swe-agent"}],
                }
            ]
        )

    ledger = MemoryLedger()
    lane = GitHubLane("o/r", ledger, runner=run)
    jobs = lane.fetch_jobs()
    assert len(jobs[0]["text"]) == 6000
    assert lane.full_text("issue-5") == body
    assert any(
        event["state"] == "request-saved" for event in ledger.entries("issue-5")
    )
