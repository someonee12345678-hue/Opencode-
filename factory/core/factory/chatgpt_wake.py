"""Fail-closed policy helpers for a future ChatGPT wake integration.

These helpers do not dispatch workflows, publish payloads, or apply results.
"""

from datetime import datetime, timedelta, timezone
import re


_RESULT_MARKER = r"<!-- chatgpt-result:{}:[0-9a-fA-F]{{16}} -->\s*\Z"


def _instant(value):
    if not isinstance(value, str):
        raise ValueError("invalid timestamp")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("invalid timestamp") from None
    if result.tzinfo is None:
        raise ValueError("timestamp must include a timezone")
    return result.astimezone(timezone.utc)


def _login(value):
    return value.casefold() if isinstance(value, str) else ""


def _owner_labelled(issue, events, owner):
    """Require the current label's most recent application to be by the owner."""
    number = issue["number"]
    history = events.get(number)
    if not isinstance(history, list):
        return False
    relevant = [
        event for event in history
        if isinstance(event, dict)
        and event.get("event") in ("labeled", "unlabeled")
        and isinstance(event.get("label"), dict)
        and event["label"].get("name") == "chatgpt-job"
    ]
    try:
        relevant.sort(key=lambda event: (_instant(event.get("created_at")), event["id"]))
        last = relevant[-1]
        actor = last.get("actor")
        return (last["event"] == "labeled" and isinstance(actor, dict)
                and _login(actor.get("login")) == owner)
    except (KeyError, IndexError, TypeError, ValueError):
        return False


def select_issue(issues, owner, *, number=None, label_events=None):
    """Select an open owner-approved issue, or return None.

    The caller must provide complete label-event histories when approval
    depends on a label; incomplete histories must not be passed as complete.
    """
    owner = _login(owner)
    if not owner or not isinstance(issues, list):
        raise ValueError("invalid issue selection")
    if number is not None and (type(number) is not int or number < 1):
        raise ValueError("invalid issue number")
    events = label_events if isinstance(label_events, dict) else {}
    eligible = []
    for issue in issues:
        if (not isinstance(issue, dict) or type(issue.get("number")) is not int
                or issue["number"] < 1 or issue.get("state") != "open"
                or "pull_request" in issue
                or (number is not None and issue["number"] != number)):
            continue
        labels = issue.get("labels")
        if not isinstance(labels, list):
            continue
        labelled = any(isinstance(label, dict) and label.get("name") == "chatgpt-job"
                       for label in labels)
        if number is None and not labelled:
            continue
        author = issue.get("user")
        owner_opened = isinstance(author, dict) and _login(author.get("login")) == owner
        if not (owner_opened or (labelled and _owner_labelled(issue, events, owner))):
            continue
        try:
            created = _instant(issue.get("created_at"))
        except ValueError:
            continue
        eligible.append((created, issue["number"], issue))
    return min(eligible, key=lambda item: (item[0], item[1]))[2] if eligible else None


def within_wake_limits(commit_times, now):
    """Check rolling 25/hour and 600/day limits on a complete commit history.

    This is only a calculation, not a distributed lock or a reservation.
    """
    if not isinstance(now, datetime) or now.tzinfo is None:
        raise ValueError("now must include a timezone")
    now = now.astimezone(timezone.utc)
    if not isinstance(commit_times, list):
        raise ValueError("commit history must be complete")
    times = [_instant(value) for value in commit_times]
    if any(value > now for value in times):
        raise ValueError("future commit timestamp")
    hour = sum(value > now - timedelta(hours=1) for value in times)
    day = sum(value > now - timedelta(days=1) for value in times)
    return hour < 25 and day < 600


def result_comment_id(comments, issue_number, owner):
    """Identify one owner-authored result without returning its content.

    Result application is deliberately not implemented.
    """
    if (not isinstance(comments, list) or type(issue_number) is not int
            or issue_number < 1 or not _login(owner)):
        raise ValueError("invalid result lookup")
    marker = re.compile(_RESULT_MARKER.format(issue_number))
    matches = []
    for comment in comments:
        if not isinstance(comment, dict):
            continue
        author = comment.get("user")
        body = comment.get("body")
        comment_id = comment.get("id")
        if (isinstance(author, dict) and _login(author.get("login")) == _login(owner)
                and isinstance(body, str) and marker.search(body)
                and type(comment_id) is int and comment_id > 0):
            matches.append(comment_id)
    return matches[0] if len(matches) == 1 else None
