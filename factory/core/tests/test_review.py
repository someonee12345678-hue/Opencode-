from datetime import datetime, timedelta, timezone
import json

import pytest

from factory.review import ReviewChain, _phone_runner


PHONE = _phone_runner()
PhoneRunner = PHONE.PhoneRunner


OWNER = "someonee12345678-hue"
HEAD = "a" * 40
START = datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc)


class FakeGitHub:
    def __init__(self, pr, now, confirm_comments=True):
        self.pr = pr
        self.now = now
        self.confirm_comments = confirm_comments
        self.comments_created = 0
        self.added_labels = []
        self.removed_labels = []

    def get_pull_request(self, repo, number):
        return self.pr

    def create_comment(self, repo, number, body):
        self.comments_created += 1
        comment = {
            "id": str(100 + self.comments_created),
            "author": {"login": OWNER},
            "createdAt": self.now().isoformat(),
            "body": body,
        }
        if not self.confirm_comments:
            return None
        self.pr.setdefault("comments", []).append(comment)
        return comment

    def add_label(self, repo, number, label):
        self.added_labels.append(label)
        self.pr.setdefault("labels", []).append({"name": label})

    def remove_label(self, repo, number, label):
        self.removed_labels.append(label)
        self.pr["labels"] = [
            item for item in self.pr.get("labels", [])
            if item.get("name", "").lower() != label.lower()
        ]


def make_pr():
    return {
        "state": "OPEN",
        "isDraft": False,
        "body": "",
        "headRefOid": HEAD,
        "commits": [{"committedDate": (START - timedelta(hours=1)).isoformat()}],
        "labels": [],
        "comments": [{
            "id": "1",
            "author": {"login": OWNER},
            "createdAt": (START - timedelta(minutes=30)).isoformat(),
            "body": f"{PHONE.AUTO_MERGE_LANE_MARKER}\nAuthor lane: nvidia",
        }],
        "reviews": [],
    }


def make_chain(github, now):
    return ReviewChain(github, clock=lambda: now[0])


def requests(pr):
    return [
        comment for comment in pr["comments"]
        if comment.get("body", "").startswith(PHONE.AUTO_MERGE_REVIEW_MARKER)
    ]


def test_starts_codex_once_and_waits_safely_across_restart():
    now = [START]
    github = FakeGitHub(make_pr(), lambda: now[0])

    first = make_chain(github, now).advance("Opencode-", 500)
    assert first == {"status": "requested", "lane": "codex", "head": HEAD}
    assert requests(github.pr)[0]["body"] == PhoneRunner._review_prompt("nvidia", "codex", HEAD)
    assert github.added_labels == ["review-requested"]

    now[0] += timedelta(hours=2, minutes=59)
    second = make_chain(github, now).advance("Opencode-", 500)
    assert second["status"] == "waiting"
    assert len(requests(github.pr)) == 1
    assert github.added_labels == ["review-requested"]


def test_three_hour_escalations_and_owner_notice_are_idempotent():
    now = [START]
    github = FakeGitHub(make_pr(), lambda: now[0])
    chain = make_chain(github, now)
    chain.advance("Opencode-", 500)

    now[0] = START + timedelta(hours=3)
    assert chain.advance("Opencode-", 500)["lane"] == "chatgpt"
    assert github.added_labels == ["review-requested", PHONE.FOR_CHATGPT]

    now[0] = START + timedelta(hours=6)
    assert chain.advance("Opencode-", 500)["lane"] == "muse"
    assert github.removed_labels == [PHONE.FOR_CHATGPT]
    assert github.added_labels == ["review-requested", PHONE.FOR_CHATGPT, PHONE.LEGACY_MUSE_LABEL]

    now[0] = START + timedelta(hours=9)
    assert chain.advance("Opencode-", 500)["status"] == "owner_notified"
    notice_count = sum(
        comment["body"].startswith(PHONE.AUTO_MERGE_HANDOFF_MARKER)
        for comment in github.pr["comments"]
    )
    assert notice_count == 1
    assert make_chain(github, now).advance("Opencode-", 500)["status"] == "owner_notified"
    assert notice_count == 1


def test_head_change_starts_a_fresh_codex_request():
    now = [START]
    github = FakeGitHub(make_pr(), lambda: now[0])
    chain = make_chain(github, now)
    chain.advance("Opencode-", 500)

    new_head = "b" * 40
    github.pr["headRefOid"] = new_head
    github.pr["commits"].append({
        "committedDate": (START + timedelta(minutes=1)).isoformat(),
    })
    now[0] = START + timedelta(minutes=2)
    result = make_chain(github, now).advance("Opencode-", 500)
    assert result == {"status": "requested", "lane": "codex", "head": new_head}
    assert [comment["body"].splitlines()[-2] for comment in requests(github.pr)] == [
        "Review head: " + HEAD,
        "Review head: " + new_head,
    ]


def test_only_a_timely_head_and_request_bound_chatgpt_verdict_stops_escalation():
    now = [START]
    github = FakeGitHub(make_pr(), lambda: now[0])
    chain = make_chain(github, now)
    chain.advance("Opencode-", 500)
    now[0] = START + timedelta(hours=3)
    chain.advance("Opencode-", 500)
    request = requests(github.pr)[-1]
    request_id = request["id"]

    github.pr["comments"].append({
        "id": "999",
        "author": {"login": "someone-else"},
        "createdAt": (now[0] + timedelta(minutes=1)).isoformat(),
        "body": (
            f"Review request: {request_id}\nReview head: {HEAD}\n"
            "Review lane: chatgpt\nREVIEW VERDICT: PASS"
        ),
    })
    github.pr["reviews"].append({
        "id": "1000",
        "author": {"login": OWNER},
        "submittedAt": (now[0] + timedelta(minutes=2)).isoformat(),
        "body": (
            "Review request: 1\nReview head: " + HEAD
            + "\nReview lane: chatgpt\nREVIEW VERDICT: PASS"
        ),
    })
    assert make_chain(github, now).advance("Opencode-", 500)["status"] == "waiting"

    github.pr["reviews"].append({
        "id": "1001",
        "author": {"login": OWNER},
        "submittedAt": (now[0] + timedelta(minutes=3)).isoformat(),
        "body": (
            f"Review request: {request_id}\nReview head: {HEAD}\n"
            "Review lane: chatgpt\nREVIEW VERDICT: PASS"
        ),
    })
    result = make_chain(github, now).advance("Opencode-", 500)
    assert result["status"] == "reviewed_pass"
    assert len(requests(github.pr)) == 2
    assert github.added_labels == ["review-requested", PHONE.FOR_CHATGPT]


def test_codex_summary_uses_the_runner_trust_format():
    now = [START]
    github = FakeGitHub(make_pr(), lambda: now[0])
    chain = make_chain(github, now)
    chain.advance("Opencode-", 500)
    github.pr["comments"].append({
        "id": "codex-summary",
        "author": {"login": "chatgpt-codex-connector[bot]"},
        "createdAt": START.isoformat(),
        "updatedAt": (START + timedelta(minutes=30)).isoformat(),
        "body": "<!-- codex-review-state:v1 " + json.dumps({
            "code_review": {
                "status": "completed",
                "commit_sha": HEAD,
                "has_unresolved_findings": False,
            },
        }) + " -->",
    })
    result = make_chain(github, now).advance("Opencode-", 500)
    assert result["status"] == "reviewed_pass"
    assert len(requests(github.pr)) == 1
    assert github.added_labels == ["review-requested"]


def test_not_open_or_stopped_pr_is_not_labeled_or_commented():
    for overrides, expected in [
        ({"state": "CLOSED"}, "not_open"),
        ({"labels": [{"name": "hold"}]}, "stopped"),
    ]:
        now = [START]
        pr = {**make_pr(), **overrides}
        github = FakeGitHub(pr, lambda: now[0])
        assert make_chain(github, now).advance("Opencode-", 500)["status"] == expected
        assert github.comments_created == 0
        assert github.added_labels == []


def test_draft_pr_can_be_reviewed_without_becoming_mergeable():
    now = [START]
    pr = make_pr()
    pr["isDraft"] = True
    github = FakeGitHub(pr, lambda: now[0])

    assert make_chain(github, now).advance("Opencode-", 500)["lane"] == "codex"
    now[0] += timedelta(hours=3)
    result = make_chain(github, now).advance("Opencode-", 500)

    assert result["lane"] == "chatgpt"
    assert github.pr["isDraft"] is True
    assert github.added_labels == ["review-requested", PHONE.FOR_CHATGPT]


def test_copilot_draft_requests_codex_with_the_pinned_author():
    now = [START]
    pr = make_pr()
    pr["isDraft"] = True
    pr["comments"] = []
    github = FakeGitHub(pr, lambda: now[0])

    result = make_chain(github, now).advance("Opencode-", 500, author_lane="copilot")
    assert result == {"status": "requested", "lane": "codex", "head": HEAD}
    assert requests(pr)[0]["body"] == PhoneRunner._review_prompt("copilot", "codex", HEAD)
    assert github.added_labels == ["review-requested"]
    assert make_chain(github, now).advance(
        "Opencode-", 500, author_lane="copilot"
    )["status"] == "waiting"
    assert len(requests(pr)) == 1


def test_copilot_argument_cannot_override_owner_pinned_author():
    now = [START]
    github = FakeGitHub(make_pr(), lambda: now[0])
    assert make_chain(github, now).advance(
        "Opencode-", 500, author_lane="copilot"
    )["status"] == "missing_or_conflicting_author_lane"
    assert github.comments_created == 0
    assert github.added_labels == []


def test_unconfirmed_request_does_not_add_a_reviewer_label():
    now = [START]
    github = FakeGitHub(make_pr(), lambda: now[0], confirm_comments=False)

    result = make_chain(github, now).advance("Opencode-", 500)

    assert result["status"] == "request_unconfirmed"
    assert github.added_labels == []


@pytest.mark.parametrize("override", [
    {"author": {"login": "some-bot[bot]"}},
    {"body": "different comment"},
    {"id": None},
])
def test_untrusted_post_response_never_adds_label(override):
    now = [START]
    github = FakeGitHub(make_pr(), lambda: now[0])
    create = github.create_comment

    def untrusted(repo, number, body):
        comment = create(repo, number, body)
        comment.update(override)
        return comment

    github.create_comment = untrusted
    result = make_chain(github, now).advance("Opencode-", 500)
    assert result["status"] == "request_unconfirmed"
    assert github.added_labels == []


def test_label_failure_retries_without_reposting_after_restart():
    now = [START]
    github = FakeGitHub(make_pr(), lambda: now[0])
    add_label = github.add_label
    failures = [True]

    def flaky_label(repo, number, label):
        if failures[0] and label == "review-requested":
            failures[0] = False
            raise RuntimeError("label request failed")
        add_label(repo, number, label)

    github.add_label = flaky_label
    with pytest.raises(RuntimeError, match="label request failed"):
        make_chain(github, now).advance("Opencode-", 500)
    assert len(requests(github.pr)) == 1
    assert github.added_labels == []

    assert make_chain(github, now).advance("Opencode-", 500)["status"] == "waiting"
    assert len(requests(github.pr)) == 1
    assert github.added_labels == ["review-requested"]


def test_reviewer_label_failure_retries_existing_chatgpt_request():
    now = [START]
    github = FakeGitHub(make_pr(), lambda: now[0])
    chain = make_chain(github, now)
    chain.advance("Opencode-", 500)
    now[0] += timedelta(hours=3)
    add_label = github.add_label
    failures = [True]

    def flaky_label(repo, number, label):
        if failures[0] and label == PHONE.FOR_CHATGPT:
            failures[0] = False
            raise RuntimeError("label request failed")
        add_label(repo, number, label)

    github.add_label = flaky_label
    with pytest.raises(RuntimeError, match="label request failed"):
        chain.advance("Opencode-", 500)
    assert len(requests(github.pr)) == 2
    assert make_chain(github, now).advance("Opencode-", 500)["status"] == "waiting"
    assert len(requests(github.pr)) == 2
    assert github.added_labels == ["review-requested", PHONE.FOR_CHATGPT]


def test_existing_mismatched_owner_request_does_not_get_label():
    now = [START]
    github = FakeGitHub(make_pr(), lambda: now[0])
    github.create_comment(
        "Opencode-", 500,
        f"{PHONE.AUTO_MERGE_REVIEW_MARKER}\nAuthor lane: nvidia\n"
        f"Review head: {HEAD}\nReview lane: codex",
    )
    result = make_chain(github, now).advance("Opencode-", 500)
    assert result["status"] == "invalid_request"
    assert github.added_labels == []
