"""Head-bound review requests for open pull requests, including drafts.

This is a scheduler, not an auto-merge eligibility gate or merge
implementation. The phone runner currently excludes drafts from auto-merge;
reviewing a draft here does not make it eligible or authorize a merge. GitHub
access is injected so scheduling stays offline in tests and does not acquire
credentials of its own.

The scheduler also accepts the ``copilot`` author lane for review requests.
The phone runner does not recognize that author lane for auto-merge.
"""

from datetime import datetime, timedelta, timezone
import json
import re
import sys
from pathlib import Path


_REVIEW_ORDER = ("codex", "chatgpt", "muse")
_REVIEW_TIMEOUT = timedelta(hours=3)
_CODEX_LOGINS = {"chatgpt-codex-connector", "chatgpt-codex-connector[bot]"}
_REQUESTED_LABEL = "review-requested"


def _phone_runner():
    """Load the phone runner from this checkout without copying its prompts."""
    repo_root = str(Path(__file__).resolve().parents[3])
    added_path = repo_root not in sys.path
    if added_path:
        sys.path.insert(0, repo_root)
    try:
        from phone import phone_runner
    finally:
        if added_path:
            sys.path.remove(repo_root)
    return phone_runner


def _time(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _author(comment):
    return str(((comment or {}).get("author") or {}).get("login") or "").strip()


def _created(comment):
    return _time(
        (comment or {}).get("submittedAt")
        or (comment or {}).get("createdAt")
        or (comment or {}).get("created_at")
    )


def _line_value(body, label):
    prefix = label.rstrip(":") + ":"
    values = [
        line.strip()[len(prefix):].strip()
        for line in str(body or "").splitlines()
        if line.strip().startswith(prefix)
    ]
    return values[0] if len(values) == 1 else ""


def _comment_id(comment):
    comment = comment or {}
    text = " ".join(
        str(comment.get(key) or "") for key in ("url", "html_url", "id")
    )
    match = re.search(r"issuecomment-(\d+)", text)
    if match:
        return match.group(1)
    value = str(comment.get("id") or "").strip()
    return value if value.isdigit() else ""


class ReviewChain:
    """Advance Codex -> ChatGPT -> Muse, then leave one owner notice.

    ``github`` must provide ``get_pull_request(repo, number)``,
    ``create_comment(repo, number, body)``, ``add_label(repo, number, label)``
    and ``remove_label(repo, number, label)``. The pull request data uses the
    GitHub CLI/GraphQL field names consumed by ``PhoneRunner``. ``create_comment``
    must return the posted comment with its numeric ID, author, and body. Writes
    must be visible to subsequent reads, and callers must serialize advances for
    each PR, including with the phone runner.

    The caller supplies the already-pinned author lane, or the PR must contain
    the phone runner's owner-authored lane-record comment. Existing review
    verdicts are recognized only under the phone runner's author, request,
    head, lane, and deadline rules. This class never merges a PR.
    """

    def __init__(self, github, clock=None):
        self.github = github
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def advance(self, repo, number, author_lane=None):
        """Advance a single PR once; repeated calls are safe after a restart."""
        runner = _phone_runner()
        pr = self.github.get_pull_request(repo, number)
        if not isinstance(pr, dict) or not pr:
            return {"status": "unavailable"}
        if pr.get("state") != "OPEN":
            return {"status": "not_open"}

        labels = {
            str((label or {}).get("name") or "").strip().lower()
            for label in pr.get("labels") or []
        }
        if labels & runner.STOP_LABELS:
            return {"status": "stopped"}
        if runner.CLAUDE_MARKER in str(pr.get("body") or ""):
            return {"status": "stopped"}

        head = str(pr.get("headRefOid") or "")
        newest = self._newest_commit_time(pr)
        if not head or newest is None:
            return {"status": "missing_head_or_commit"}

        handoffs = [
            comment for comment in pr.get("comments") or []
            if _author(comment).lower() == runner.OWNER.lower()
            and str(comment.get("body") or "").splitlines()[:1]
            == [runner.AUTO_MERGE_HANDOFF_MARKER]
        ]
        if handoffs:
            return {"status": "owner_notified"}

        lane_record = self._author_lane(pr)
        author = str(author_lane or lane_record).strip().lower()
        if (
            not author
            or author not in runner.AUTHOR_LANES | {"copilot", "qwen4"}
            or (lane_record and author != lane_record)
        ):
            return {"status": "missing_or_conflicting_author_lane"}

        requests = self._requests(pr, newest, runner, head, author)
        if requests and requests[-1][1] == "invalid":
            return {"status": "invalid_request"}

        if not requests:
            lane = self._first_available(_REVIEW_ORDER, author, labels)
            if lane is None:
                return self._notify_owner(repo, number, pr, "no independent reviewer available", runner)
            return self._request(repo, number, pr, lane, author, labels, runner)

        requested, lane, comment = requests[-1]
        if (
            lane == author
            or not _comment_id(comment)
            or comment.get("body")
            != runner.PhoneRunner._review_prompt(author, lane, head)
        ):
            return {"status": "invalid_request"}
        self._ensure_requested_label(repo, number, lane, labels, runner)
        verdict = self._valid_verdict(pr, comment, lane, runner)
        if verdict:
            return {"status": "reviewed_" + verdict.lower(), "lane": lane, "head": head}

        failure = (
            "unavailable"
            if self._lane_unavailable(labels, lane)
            else "timeout"
            if self._now() >= requested + _REVIEW_TIMEOUT
            else None
        )
        if failure is None:
            return {"status": "waiting", "lane": lane, "head": head}

        start = _REVIEW_ORDER.index(lane) + 1
        backup = self._first_available(_REVIEW_ORDER[start:], author, labels)
        if backup is None:
            reason = (
                f"{runner.LANE_NAMES[lane]} returned no valid verdict within 3 hours"
                if failure == "timeout"
                else f"{runner.LANE_NAMES[lane]} is unavailable"
            )
            return self._notify_owner(repo, number, pr, reason, runner)
        return self._request(repo, number, pr, backup, author, labels, runner)

    def _now(self):
        value = self.clock()
        return _time(value) or datetime.now(timezone.utc)

    @staticmethod
    def _newest_commit_time(pr):
        times = [
            _time(commit.get("committedDate") or commit.get("authoredDate"))
            for commit in pr.get("commits") or []
            if isinstance(commit, dict)
        ]
        times = [stamp for stamp in times if stamp is not None]
        return max(times) if times else None

    @staticmethod
    def _author_lane(pr):
        runner = _phone_runner()
        for comment in pr.get("comments") or []:
            if (
                _author(comment).lower() == runner.OWNER.lower()
                and str(comment.get("body") or "").splitlines()[:1]
                == [runner.AUTO_MERGE_LANE_MARKER]
            ):
                lane = _line_value(comment.get("body"), runner.AUTHOR_LANE_LABEL).lower()
                if lane:
                    return lane
        return ""

    @staticmethod
    def _requests(pr, newest, runner, head, author):
        requests = []
        for comment in pr.get("comments") or []:
            if (
                _author(comment).lower() != runner.OWNER.lower()
                or str(comment.get("body") or "").splitlines()[:1]
                != [runner.AUTO_MERGE_REVIEW_MARKER]
            ):
                continue
            created = _created(comment)
            if created is None or created <= newest:
                continue
            body = str(comment.get("body") or "")
            lane = _line_value(body, runner.REVIEW_LANE_LABEL).lower()
            requested_head = _line_value(body, "Review head:")
            if requested_head and requested_head != head:
                continue
            if (
                not requested_head
                or lane not in _REVIEW_ORDER
                or _line_value(body, runner.AUTHOR_LANE_LABEL).lower() != author
            ):
                requests.append((created, "invalid", comment))
            else:
                requests.append((created, lane, comment))
        requests.sort(key=lambda item: item[0])
        return requests

    @staticmethod
    def _first_available(lanes, author, labels):
        for lane in lanes:
            if lane != author and not ReviewChain._lane_unavailable(labels, lane):
                return lane
        return None

    @staticmethod
    def _lane_unavailable(labels, lane):
        return any(f"{lane}-{state}" in labels for state in ("refused", "stalled", "failed"))

    def _valid_verdict(self, pr, request, lane, runner):
        request_id = _comment_id(request)
        requested = _created(request)
        if not request_id or requested is None:
            return None
        replies = (pr.get("comments") or []) + (pr.get("reviews") or [])
        if lane == "codex":
            return self._codex_verdict(
                pr, pr.get("comments") or [], requested, runner
            )
        latest = None
        for reply in replies:
            created = _created(reply)
            if (
                not created
                or not requested < created <= requested + _REVIEW_TIMEOUT
                or str(reply.get("state") or "").upper() == "DISMISSED"
                or _author(reply).lower() != runner.OWNER.lower()
            ):
                continue
            lines = [line.strip() for line in str(reply.get("body") or "").splitlines()]
            verdicts = [line for line in lines if line.startswith("REVIEW VERDICT:")]
            if verdicts not in ([runner.REVIEW_PASS], [runner.REVIEW_FAIL]):
                continue
            expected = {
                "Review request:": request_id,
                "Review head:": str(pr.get("headRefOid") or ""),
                runner.REVIEW_LANE_LABEL: lane,
            }
            if any(
                [line for line in lines if line.startswith(key)] != [f"{key} {value}"]
                for key, value in expected.items()
            ):
                continue
            if (
                str(reply.get("state") or "").upper() == "CHANGES_REQUESTED"
                and verdicts == [runner.REVIEW_PASS]
            ):
                continue
            if latest is None or created > latest[0]:
                latest = (created, verdicts[0])
        if latest:
            return "pass" if latest[1] == runner.REVIEW_PASS else "fail"
        return None

    @staticmethod
    def _codex_verdict(pr, replies, requested, runner):
        latest = None
        for reply in replies:
            if _author(reply).lower() not in _CODEX_LOGINS:
                continue
            body = str(reply.get("body") or "")
            marker = re.match(
                r"\s*(?:<!-- codex-pull-request-review-summary -->\s*)?"
                r"<!-- codex-review-state:v1 (.+?) -->",
                body,
            )
            if not marker or body.count("<!-- codex-review-state:") != 1:
                continue
            try:
                review = json.loads(marker.group(1))["code_review"]
            except (ValueError, KeyError, TypeError):
                continue
            if (
                not isinstance(review, dict)
                or review.get("status") != "completed"
                or review.get("commit_sha") != pr.get("headRefOid")
                or not isinstance(review.get("has_unresolved_findings"), bool)
            ):
                continue
            updated = reply.get("updatedAt") or reply.get("lastEditedAt")
            if not updated:
                # The phone runner verifies an omitted edit time through GitHub's API.
                # Without that authenticated timestamp, a reused summary is not trusted.
                continue
            created = _time(updated)
            if not created or not requested < created <= requested + _REVIEW_TIMEOUT:
                continue
            verdict = (
                runner.REVIEW_FAIL
                if review["has_unresolved_findings"]
                else runner.REVIEW_PASS
            )
            if latest is None or created > latest[0]:
                latest = (created, verdict)
        if latest:
            return "pass" if latest[1] == runner.REVIEW_PASS else "fail"
        return None

    def _request(self, repo, number, pr, lane, author, labels, runner):
        prompt = runner.PhoneRunner._review_prompt(author, lane, pr["headRefOid"])
        comment = self.github.create_comment(repo, number, prompt)
        if (
            not isinstance(comment, dict)
            or not _comment_id(comment)
            or _author(comment).lower() != runner.OWNER.lower()
            or comment.get("body") != prompt
        ):
            return {"status": "request_unconfirmed", "lane": lane, "head": pr["headRefOid"]}
        self._ensure_requested_label(repo, number, lane, labels, runner)
        return {"status": "requested", "lane": lane, "head": pr["headRefOid"]}

    def _ensure_requested_label(self, repo, number, lane, labels, runner):
        if _REQUESTED_LABEL not in labels:
            self.github.add_label(repo, number, _REQUESTED_LABEL)
        if lane == "chatgpt" and runner.FOR_CHATGPT.lower() not in labels:
            self.github.add_label(repo, number, runner.FOR_CHATGPT)
        elif lane == "muse":
            if runner.FOR_CHATGPT.lower() in labels:
                self.github.remove_label(repo, number, runner.FOR_CHATGPT)
            if runner.LEGACY_MUSE_LABEL.lower() not in labels:
                self.github.add_label(repo, number, runner.LEGACY_MUSE_LABEL)

    def _notify_owner(self, repo, number, pr, reason, runner):
        comment = self.github.create_comment(
            repo,
            number,
            runner.PhoneRunner._handoff_comment(reason),
        )
        if not _comment_id(comment):
            return {"status": "notice_unconfirmed", "head": pr.get("headRefOid")}
        return {"status": "owner_notified", "head": pr.get("headRefOid")}
