from datetime import datetime, timedelta, timezone

import pytest

from factory.chatgpt_wake import result_comment_id, select_issue, within_wake_limits


def issue(number, author, *, labelled=True, created=None):
    return {
        "number": number,
        "state": "open",
        "user": {"login": author},
        "labels": [{"name": "chatgpt-job"}] if labelled else [],
        "created_at": created or f"2026-01-{number:02}T00:00:00Z",
    }


def label_event(actor, event="labeled", event_id=1):
    return {
        "id": event_id,
        "event": event,
        "actor": {"login": actor},
        "label": {"name": "chatgpt-job"},
        "created_at": f"2026-01-01T00:00:{event_id:02}Z",
    }


def test_pick_oldest_owner_approved_labelled_issue():
    issues = [issue(3, "owner"), issue(2, "other"), issue(1, "other")]
    history = {1: [label_event("owner")], 2: [label_event("other")],
               3: [label_event("owner")]}
    assert select_issue(issues, "Owner", label_events=history)["number"] == 1
    assert select_issue(issues, "owner", label_events={}) is None


def test_explicit_owner_issue_also_requires_owner_applied_label():
    item = issue(1, "owner", labelled=False)
    assert select_issue([item], "owner") is None
    assert select_issue([item], "owner", number=1) is None
    item = issue(1, "owner")
    assert select_issue([item], "owner", number=1) is None
    assert select_issue([item], "owner", number=1,
                        label_events={1: [label_event("owner")]}) == item
    assert select_issue([item], "owner", number=1,
                        label_events={1: [label_event("other")]}) is None


def test_label_approval_does_not_survive_another_actors_relabel():
    history = {1: [label_event("owner"), label_event("owner", "unlabeled", 2),
                   label_event("other", event_id=3)]}
    assert select_issue([issue(1, "other")], "owner", label_events=history) is None
    assert select_issue([issue(1, "other")], "owner", number=1) is None


def test_no_open_issue_and_pull_requests_are_never_selected():
    closed = dict(issue(1, "owner"), state="closed")
    pull = dict(issue(2, "owner"), pull_request={})
    assert select_issue([closed, pull], "owner") is None
    assert select_issue([], "owner") is None


def test_rolling_pacing_and_boundaries():
    now = datetime(2026, 1, 2, tzinfo=timezone.utc)
    stamp = lambda value: value.isoformat()
    recent = [stamp(now - timedelta(minutes=1))] * 24
    assert within_wake_limits(recent, now)
    assert not within_wake_limits(recent + [stamp(now)], now)
    older = [stamp(now - timedelta(hours=2))] * 599
    assert within_wake_limits(older, now)
    assert not within_wake_limits(older + [stamp(now)], now)
    assert within_wake_limits([stamp(now - timedelta(days=1))] * 600, now)
    with pytest.raises(ValueError):
        within_wake_limits([stamp(now + timedelta(seconds=1))], now)
    with pytest.raises(ValueError):
        within_wake_limits(["not a timestamp"], now)


def test_result_requires_one_owner_comment_with_exact_issue_marker():
    valid = {"id": 5, "user": {"login": "OWNER"},
             "body": "result\n<!-- chatgpt-result:2:0123456789abcdef -->"}
    assert result_comment_id([valid], 2, "owner") == 5
    assert result_comment_id([valid], 1, "owner") is None
    assert result_comment_id([valid], 2, "other") is None
    assert result_comment_id([valid, dict(valid, id=6)], 2, "owner") is None
    assert result_comment_id([dict(valid, body=valid["body"] + " extra")], 2, "owner") is None
