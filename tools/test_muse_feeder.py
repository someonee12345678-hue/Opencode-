"""Offline tests for tools/muse_feeder.py (apccs #430). No network: a fake GitHub."""
import os
import sys
import json
import unittest
from unittest.mock import patch
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import muse_feeder as mf  # noqa: E402

VAN = ZoneInfo("America/Vancouver")
MAP = """# Research map (live)

## A. System requirements

| ID | Requirement | Research question | Covered by | Batch |
|---|---|---|---|---|
| S1 | Fully automatic | Which patterns? | R1 | ✅ |

## B. Current problems

| ID | Problem (evidence) | Research question | Covered by | Batch |
|---|---|---|---|---|
| N30 | Old problem (apccs #421) | q | none | 🔄 R22 #419 |

## C. New requirements

| ID | Requirement | Research question | Covered by | Batch |
|---|---|---|---|---|
| N33 | Tool permissions (apccs #422) | q | none | ✅ |
"""


def t(hour, minute=0, day=12):
    return datetime(2026, 12, day, hour, minute, tzinfo=VAN).astimezone(timezone.utc)


def iso(dt):
    return mf.iso(dt)


class FakeGitHub:
    def __init__(self, name="bot"):
        self.name = name
        self.repos = {mf.REPO: {}, mf.APCCS: {}}
        self.counter = [900]
        self.clock = [None]
        self.calls = []
        self.dispatched = []
        self.unreadable = set()

    def add(self, repo, number, title, labels=(), body="", created=None, state="open", comments=(),
            events=None, branch=None, pr=False, updated=None, closed=None, assigned=False):
        self.repos[repo][number] = {
            "number": number, "title": title, "body": body, "labels": [l.lower() for l in labels],
            "created_at": iso(created or t(8, day=10)), "updated_at": iso(updated or created or t(8, day=10)),
            "closed_at": iso(closed) if closed else None, "state": state,
            "comments": list(comments), "events": dict(events or {}), "branch": branch, "pr": pr,
            "assigned": assigned}
        return self.repos[repo][number]

    # the GitHub interface
    def issues(self, repo, labels=None, state="open", since=None):
        if repo in self.unreadable:
            raise RuntimeError("404")
        out = []
        for i in self.repos[repo].values():
            if state != "all" and i["state"] != state:
                continue
            if labels and labels not in i["labels"]:
                continue
            if since and i["updated_at"] < since:
                continue
            out.append({k: v for k, v in i.items() if k in ("number", "title", "body", "labels", "created_at",
                                                              "closed_at", "updated_at", "state", "assigned")})
            out[-1]["labels"] = list(i["labels"])
        return out

    def issue(self, repo, number):
        return self.issues(repo, state="all") and next(i for i in self.issues(repo, state="all") if i["number"] == number)

    def comments(self, repo, number):
        return list(self.repos[repo][number]["comments"])

    def label_added_at(self, repo, number, label):
        when = self.repos[repo][number]["events"].get(label)
        return iso(when) if when else None

    def branch_date(self, repo, branch):
        n = int(branch.split("/")[1])
        i = self.repos[repo].get(n)
        return iso(i["branch"]) if i and i["branch"] else None

    def has_pr(self, repo, branch):
        kind, n = branch.split("/")
        i = self.repos[repo].get(int(n))
        return bool(i and i["pr"] in (True, kind))

    def open_pr_issues(self, repo):
        return {n for n, i in self.repos[repo].items() if i["pr"]}

    def add_labels(self, repo, number, labels):
        self.calls.append((self.name, "add", repo, number, tuple(labels)))
        self.repos[repo][number]["events"].update({l: self.clock[0] for l in labels})
        for l in labels:
            if l not in self.repos[repo][number]["labels"]:
                self.repos[repo][number]["labels"].append(l)

    def remove_label(self, repo, number, label):
        self.calls.append((self.name, "remove", repo, number, label))
        if label in self.repos[repo][number]["labels"]:
            self.repos[repo][number]["labels"].remove(label)

    def comment(self, repo, number, body):
        self.calls.append((self.name, "comment", repo, number, body))
        self.repos[repo][number]["comments"].append({"user": self.name, "body": body, "created_at": "2026-12-12T00:00:00Z"})

    def create_issue(self, repo, title, body, labels):
        self.counter[0] += 1
        number = self.counter[0]
        self.calls.append((self.name, "create", repo, number, title))
        self.add(repo, number, title, labels, body, created=self.clock[0])
        return number

    def edit_body(self, repo, number, body):
        self.calls.append((self.name, "edit", repo, number, len(body)))
        self.repos[repo][number]["body"] = body

    def ensure_label(self, repo, name):
        pass

    def dispatch(self, repo, workflow, inputs):
        self.dispatched.append((workflow, inputs["issue"]))


class SharedFake(FakeGitHub):
    """A second token on the same repos (QUEUE_TOKEN)."""

    def __init__(self, base, name="owner"):
        self.__dict__.update({k: v for k, v in base.__dict__.items()})
        self.name = name


def world():
    gh = FakeGitHub()
    gh.add(mf.REPO, mf.MAP_ISSUE, "Research map (live)", body=MAP)
    return gh


def run(gh, now, queue=None):
    gh.clock[0] = now
    feeder = mf.Feeder(gh, queue, now=now, log=lambda *_: None)
    status = feeder.run()
    return feeder, status


def notices(gh):
    return [c for c in gh.calls if c[1] == "comment" and c[3] != mf.MAP_ISSUE and str(c[4]).startswith("@")]


class Helpers(unittest.TestCase):
    def test_working_minutes_pause_outside_hours(self):
        self.assertEqual(mf.working_minutes(t(10), t(12)), 120)
        self.assertEqual(mf.working_minutes(t(21, 30), t(8, 59, day=13)), 30)
        self.assertEqual(mf.working_minutes(t(21, 30), t(10, day=13)), 90)

    def test_parse_tokens(self):
        self.assertEqual(mf.parse_tokens("Tokens used: 412,000. Running total: 9.6M"), (412000, 9600000))
        self.assertEqual(mf.parse_tokens("This bundle used about 0.4M tokens."), (400000, None))
        self.assertEqual(mf.parse_tokens("running total 31 million tokens"), (None, 31000000))
        self.assertEqual(mf.parse_tokens("no numbers"), (None, None))

    def test_budget(self):
        self.assertEqual(mf.parse_budget("About **5 million tokens**. Run"), 5000000)

    def test_no_opencode_paths(self):
        src = Path(mf.__file__).read_text()
        self.assertNotIn('"/oc', src)
        self.assertNotIn("oc-queue", src)

    def test_deepseek_ok(self):
        ok = {"title": "x", "body": "read https://example.org/a", "labels": []}
        self.assertTrue(mf.deepseek_ok(ok)[0])
        self.assertFalse(mf.deepseek_ok({**ok, "body": "no links"})[0])
        self.assertFalse(mf.deepseek_ok({**ok, "labels": ["child-data"]})[0])
        self.assertFalse(mf.deepseek_ok({**ok, "body": ok["body"] + " uses the kid's profile data"})[0])
        self.assertFalse(mf.deepseek_ok({**ok, "body": ok["body"] + " about court cases"})[0])
        self.assertFalse(mf.deepseek_ok({**ok, "title": "Muse build: x"})[0])
        self.assertFalse(mf.deepseek_ok({**ok, "title": "ChatGPT/Codex job 1 (code): x"})[0])


class PrimaryLane(unittest.TestCase):
    def test_three_working_hours_from_label_then_one_immediate_notice_and_muse_backup(self):
        gh = world()
        job = gh.add(mf.REPO, 500, "Research", [mf.FOR_CHATGPT], created=t(9),
                     events={mf.FOR_CHATGPT: t(21)})
        run(gh, t(10, 59, day=13))
        self.assertEqual(job["labels"], [mf.FOR_CHATGPT])
        self.assertEqual(notices(gh), [])
        feeder, _ = run(gh, t(11, day=13), SharedFake(gh))
        self.assertEqual(job["labels"], [mf.FOR_MUSE])
        self.assertEqual(feeder.state["handoffs"]["500"]["lane"], "muse")
        self.assertEqual(len(notices(gh)), 1)
        notice = notices(gh)[0]
        self.assertEqual(notice[0], "bot")
        self.assertIn(f"@{mf.OWNER}", notice[4])
        self.assertIn("#500", notice[4])
        self.assertIn("stalled", notice[4])
        self.assertIn("for-muse", notice[4])
        run(gh, t(11, 30, day=13))
        self.assertEqual(job["labels"], [mf.FOR_MUSE])
        self.assertEqual(len(notices(gh)), 1)

    def test_explicit_failure_and_then_muse_stall_never_loop(self):
        gh = world()
        job = gh.add(mf.REPO, 501, "Code", [mf.FOR_CHATGPT, "codex-failed", mf.BUILD], created=t(10))
        run(gh, t(10, 1))
        self.assertIn(mf.FOR_MUSE, job["labels"])
        self.assertIn("failed", notices(gh)[0][4])
        gh.add_labels(mf.REPO, 501, [mf.TAKEN])
        run(gh, t(12, 1))
        self.assertIn(mf.STALLED, job["labels"])
        self.assertIn(mf.FOR_CHATGPT, job["labels"])
        run(gh, t(19))
        self.assertEqual(len(notices(gh)), 2)
        self.assertNotIn(mf.FOR_MUSE, job["labels"])
        self.assertFalse(gh.dispatched)

    def test_result_pr_assignment_and_hold_block_fallback(self):
        gh = world()
        gh.add(mf.REPO, 500, "Result", [mf.FOR_CHATGPT], created=t(9),
               comments=[{"user": mf.OWNER, "body": "Done.", "created_at": iso(t(10))}])
        gh.add(mf.REPO, 501, "Draft", [mf.FOR_CHATGPT], created=t(9), pr="codex")
        gh.add(mf.REPO, 502, "Claimed", [mf.FOR_CHATGPT], created=t(9), assigned=True)
        gh.add(mf.REPO, 503, "Paused", [mf.FOR_CHATGPT, "hold"], created=t(9))
        gh.add(mf.REPO, 504, "Taken", [mf.FOR_CHATGPT, "chatgpt-taken"], created=t(9))
        run(gh, t(15))
        for n in range(500, 505):
            self.assertIn(mf.FOR_CHATGPT, gh.repos[mf.REPO][n]["labels"])
        self.assertFalse(notices(gh))

    def test_pr_reference_does_not_require_a_particular_branch_name(self):
        github = mf.GitHub("")
        github._pages = lambda _: [{"body": "Fixes #540", "draft": True}, {"body": "Refs #541"}]
        self.assertEqual(github.open_pr_issues(mf.REPO), {540})

    def test_connector_result_counts_but_setup_reply_does_not(self):
        gh = world()
        login = "chatgpt-codex-connector[bot]"
        done = gh.add(mf.REPO, 500, "Result", [mf.FOR_CHATGPT], created=t(9), comments=[
            {"user": login, "body": "Done.", "created_at": iso(t(10))}])
        stalled = gh.add(mf.REPO, 501, "Setup failed", [mf.FOR_CHATGPT], created=t(9), comments=[
            {"user": mf.OWNER, "body": "@codex please start", "created_at": iso(t(10))},
            {"user": login, "body": "To use Codex here, create an environment.", "created_at": iso(t(10, 1))}])
        run(gh, t(12))
        self.assertEqual(done["labels"], [mf.FOR_CHATGPT])
        self.assertEqual(stalled["labels"], [mf.FOR_MUSE])
        self.assertEqual(len(notices(gh)), 1)

    def test_phone_owns_card_handoffs_at_all_ages(self):
        gh = world()
        gh.add(mf.REPO, 541, "ChatGPT/Codex job 2: paper cards for all waiting papers", [mf.FOR_CHATGPT])
        gh.add(mf.REPO, 542, "Library: paper cards for all unread papers", [mf.FOR_CHATGPT])
        gh.add(mf.REPO, 536, "Muse bundle B11: paper cards for all waiting papers", [mf.FOR_MUSE, mf.TAKEN])
        run(gh, t(16))
        self.assertEqual(gh.repos[mf.REPO][541]["labels"], [mf.FOR_CHATGPT])
        self.assertEqual(gh.repos[mf.REPO][542]["labels"], [mf.FOR_CHATGPT])
        self.assertNotIn(mf.STALLED, gh.repos[mf.REPO][536]["labels"])
        self.assertFalse(notices(gh))

    def test_capped_muse_does_not_hide_a_primary_stall(self):
        gh = world()
        gh.add(mf.REPO, 482, mf.LEDGER_TITLE, [mf.LEDGER], comments=[
            {"user": mf.OWNER, "body": "Muse meter 50% used", "created_at": iso(t(9, day=13))}])
        job = gh.add(mf.REPO, 500, "Research", [mf.FOR_CHATGPT], created=t(9, day=13))
        run(gh, t(12, day=13))
        run(gh, t(13, day=13))
        self.assertEqual(job["labels"], [mf.FOR_CHATGPT])
        self.assertEqual(len([n for n in notices(gh) if "#500" in n[4] and "cap" in n[4]]), 1)

    def test_failed_label_write_still_notifies_and_retries(self):
        gh = world()
        queue = SharedFake(gh)
        job = gh.add(mf.REPO, 503, "Research", [mf.FOR_CHATGPT], created=t(9))
        with patch.object(queue, "add_labels", side_effect=RuntimeError("label unavailable")):
            run(gh, t(12), queue)
        self.assertEqual(job["labels"], [mf.FOR_CHATGPT])
        self.assertIn("switch to Muse failed", notices(gh)[0][4])
        run(gh, t(12, 30), queue)
        self.assertEqual(job["labels"], [mf.FOR_MUSE])
        self.assertEqual(len(notices(gh)), 1)


class Chain(unittest.TestCase):
    """Legacy Muse work and subsequent backup failures.

    Gemini is out of every lane. A stall moves the job to ChatGPT; DeepSeek only
    takes it after 3 working hours there, and only while its live test has passed.
    """

    def test_stall_moves_to_chatgpt_once(self):
        gh = world()
        gh.add(mf.REPO, 470, "Muse bundle B470", [mf.FOR_MUSE, mf.TAKEN], "see https://example.org/page",
               events={mf.FOR_MUSE: t(10), mf.TAKEN: t(10)}, created=t(10))
        run(gh, t(13, 5))
        labels = gh.repos[mf.REPO][470]["labels"]
        self.assertIn(mf.STALLED, labels)
        self.assertIn(mf.FOR_CHATGPT, labels)
        self.assertNotIn(mf.FOR_MUSE, labels)
        self.assertEqual(gh.dispatched, [])
        self.assertEqual(len(notices(gh)), 1)
        self.assertIn("ChatGPT", notices(gh)[0][4])
        run(gh, t(14))
        self.assertEqual(len(notices(gh)), 1)

    def test_allowances_are_not_usage(self):
        self.assertEqual(mf.parse_tokens('Micah: "Muse has 94% left of 500 million tokens"'), (None, None))
        self.assertEqual(mf.parse_tokens("tokens used and your running total toward the 200 million cap"),
                         (None, None))
        self.assertEqual(mf.parse_tokens("Budget about 500 million tokens; this batch used 0.4M tokens"),
                         (400000, None))
        self.assertIsNone(mf.parse_budget("About **500 million tokens** left"))

    def test_old_ledger_counts_are_read_again(self):
        gh = world()
        state = {"tokens": {"413": {"batch": 500000000, "total": None, "date": "2026-12-12"}},
                 "stall_notices": {"cap": "x"}}
        gh.add(mf.REPO, 482, mf.LEDGER_TITLE, [mf.LEDGER], "<!-- feeder-state " + json.dumps(state) + " -->")
        feeder, _ = run(gh, t(10))
        self.assertNotIn("413", feeder.state["tokens"])
        self.assertLess(feeder.running_total(), mf.TOKEN_CAP)


class DeepSeekMove(unittest.TestCase):
    """ChatGPT -> DeepSeek after 3 working hours, lane ready, research only."""

    def world_ready(self, ready=True):
        gh = world()
        labels = [mf.LEDGER] + ([mf.DEEPSEEK_READY] if ready else [])
        gh.add(mf.REPO, 482, mf.LEDGER_TITLE, labels, "ledger")
        return gh

    def chatgpt_job(self, gh, number, body="see https://example.org/page", labels=(), at=None):
        at = at or t(9)
        return gh.add(mf.REPO, number, f"Muse research R{number}",
                      [mf.FOR_CHATGPT, mf.STALLED, *labels], body,
                      events={mf.FOR_CHATGPT: at}, created=at)

    def test_stalled_job_moves_to_deepseek_after_three_working_hours(self):
        gh = self.world_ready()
        self.chatgpt_job(gh, 470)
        run(gh, t(11, 30))  # 2.5 working hours: too soon
        self.assertIn(mf.FOR_CHATGPT, gh.repos[mf.REPO][470]["labels"])
        self.assertEqual(gh.dispatched, [])
        run(gh, t(12, 5))
        labels = gh.repos[mf.REPO][470]["labels"]
        self.assertIn(mf.FOR_DEEPSEEK, labels)
        self.assertNotIn(mf.FOR_CHATGPT, labels)
        self.assertEqual(gh.dispatched, [("deepseek-research.yml", "470")])
        self.assertTrue(any("DeepSeek" in n[4] for n in notices(gh)))

    def test_lane_off_until_live_test_passes(self):
        gh = self.world_ready(ready=False)
        self.chatgpt_job(gh, 470)
        run(gh, t(15))
        self.assertIn(mf.FOR_CHATGPT, gh.repos[mf.REPO][470]["labels"])
        self.assertEqual(gh.dispatched, [])

    def test_legal_job_stays_with_chatgpt_and_notice_says_why(self):
        gh = self.world_ready()
        self.chatgpt_job(gh, 471, body="research court decisions https://example.org/page")
        run(gh, t(13))
        self.assertIn(mf.FOR_CHATGPT, gh.repos[mf.REPO][471]["labels"])
        self.assertNotIn(mf.FOR_DEEPSEEK, gh.repos[mf.REPO][471]["labels"])
        self.assertEqual(gh.dispatched, [])
        self.assertTrue(any("legal" in n[4] for n in notices(gh)))
        run(gh, t(14))
        self.assertEqual(len([n for n in notices(gh) if "legal" in n[4]]), 1)

    def test_result_posted_in_chatgpt_stops_the_move(self):
        gh = self.world_ready()
        self.chatgpt_job(gh, 472)
        gh.repos[mf.REPO][472]["comments"].append(
            {"user": mf.OWNER, "body": "ChatGPT result: done", "created_at": iso(t(10))})
        run(gh, t(13))
        self.assertIn(mf.FOR_CHATGPT, gh.repos[mf.REPO][472]["labels"])
        self.assertEqual(gh.dispatched, [])

    def taken(self, gh, number, body="see https://example.org/page"):
        return gh.add(mf.REPO, number, f"Muse research R{number}", [mf.FOR_MUSE, mf.TAKEN], body,
                      events={mf.FOR_MUSE: t(10), mf.TAKEN: t(10)}, created=t(10))

    def test_muse_stall_goes_straight_to_deepseek_when_ready(self):
        gh = self.world_ready()
        self.taken(gh, 473)
        run(gh, t(12, 5))
        labels = gh.repos[mf.REPO][473]["labels"]
        self.assertIn(mf.FOR_DEEPSEEK, labels)
        self.assertNotIn(mf.FOR_CHATGPT, labels)
        self.assertNotIn(mf.FOR_MUSE, labels)
        self.assertEqual(gh.dispatched, [("deepseek-research.yml", "473")])
        self.assertTrue(any("DeepSeek" in n[4] for n in notices(gh)))

    def test_muse_stall_goes_to_chatgpt_when_too_many_sources_or_legal(self):
        gh = self.world_ready()
        many = " ".join(f"https://example.org/p{i}" for i in range(mf.DEEPSEEK_SOURCES + 1))
        self.taken(gh, 474, body=many)
        self.taken(gh, 475, body="court decisions https://example.org/page")
        run(gh, t(12, 5))
        for n in (474, 475):
            self.assertIn(mf.FOR_CHATGPT, gh.repos[mf.REPO][n]["labels"])
            self.assertNotIn(mf.FOR_DEEPSEEK, gh.repos[mf.REPO][n]["labels"])
        self.assertEqual(gh.dispatched, [])

    def test_queued_checker_jobs_start_two_at_a_time(self):
        gh = self.world_ready()
        for n in (476, 477, 478):
            gh.add(mf.REPO, n, f"DeepSeek check D{n}", [mf.DEEPSEEK_QUEUED],
                   "1. Is each tool still maintained? https://example.org/page", created=t(9))
        run(gh, t(9, 30))
        self.assertEqual(gh.dispatched, [("deepseek-research.yml", "476"), ("deepseek-research.yml", "477")])
        self.assertIn(mf.DEEPSEEK_QUEUED, gh.repos[mf.REPO][478]["labels"])
        self.assertIn(mf.FOR_DEEPSEEK, gh.repos[mf.REPO][476]["labels"])

    def test_stuck_deepseek_job_frees_its_slot_and_starts_again(self):
        gh = self.world_ready()
        for n in (476, 477):
            gh.add(mf.REPO, n, f"DeepSeek check D{n}", [mf.FOR_DEEPSEEK],
                   "1. Is each tool still maintained? https://example.org/page",
                   events={mf.FOR_DEEPSEEK: t(9)}, created=t(9))
        gh.add(mf.REPO, 478, "DeepSeek check D478", [mf.DEEPSEEK_QUEUED],
               "1. Is each tool still maintained? https://example.org/page", created=t(9))
        run(gh, t(9, 30))  # both still running: nothing new starts
        self.assertEqual(gh.dispatched, [])
        run(gh, t(10))  # an hour with no report: both start again, the queue waits
        self.assertEqual(gh.dispatched, [("deepseek-research.yml", "476"), ("deepseek-research.yml", "477")])
        self.assertIn(mf.DEEPSEEK_QUEUED, gh.repos[mf.REPO][478]["labels"])

    def test_stuck_deepseek_job_goes_to_chatgpt_after_two_retries(self):
        gh = self.world_ready()
        gh.add(mf.REPO, 476, "DeepSeek check D476", [mf.FOR_DEEPSEEK],
               "1. Is each tool still maintained? https://example.org/page",
               events={mf.FOR_DEEPSEEK: t(9)}, created=t(9))
        run(gh, t(10))
        run(gh, t(11))
        self.assertEqual(len(gh.dispatched), 2)
        run(gh, t(12))
        labels = gh.repos[mf.REPO][476]["labels"]
        self.assertIn(mf.FOR_CHATGPT, labels)
        self.assertNotIn(mf.FOR_DEEPSEEK, labels)
        self.assertEqual(len(gh.dispatched), 2)
        self.assertEqual(len([n for n in notices(gh) if "#476" in n[4]]), 1)

    def test_footer_link_does_not_count_as_a_source(self):
        gh = self.world_ready()
        pages = "\n".join(f"https://example.org/p{i}" for i in range(mf.DEEPSEEK_SOURCES))
        gh.add(mf.REPO, 476, "DeepSeek check D1", [mf.DEEPSEEK_QUEUED],
               "1. Is each tool still maintained?\n" + pages
               + "\n_Generated by [Claude Code](https://claude.ai/code)_", created=t(9))
        run(gh, t(9, 30))
        self.assertEqual(gh.dispatched, [("deepseek-research.yml", "476")])

    def test_queue_waits_while_lane_is_off(self):
        gh = self.world_ready(ready=False)
        gh.add(mf.REPO, 476, "DeepSeek check D1", [mf.DEEPSEEK_QUEUED],
               "1. Is each tool still maintained? https://example.org/page", created=t(9))
        run(gh, t(9, 30))
        self.assertEqual(gh.dispatched, [])

    def test_at_most_two_deepseek_jobs_at_once(self):
        gh = self.world_ready()
        for n in (470, 471, 472):
            self.chatgpt_job(gh, n)
        run(gh, t(13))
        moved = [n for n in (470, 471, 472) if mf.FOR_DEEPSEEK in gh.repos[mf.REPO][n]["labels"]]
        self.assertEqual(moved, [470, 471])
        self.assertEqual(len(gh.dispatched), 2)


class Meter(unittest.TestCase):
    """Micah, 12 Dec 2026: "It only used 7%". Only real readings count toward the cap."""
    def test_starts_from_micahs_reading(self):
        feeder, _ = run(world(), t(17))
        self.assertEqual(feeder.running_total(), 35_000_000)

    def test_planned_budgets_never_count(self):
        gh = world()
        for n in range(403, 420):
            gh.add(mf.REPO, n, f"Muse research {n}", [mf.TAKEN], "About **50 million tokens**.", state="closed",
                   updated=t(9, day=13), comments=[{"user": mf.OWNER, "body": "done", "created_at": iso(t(9, day=13))}])
        feeder, _ = run(gh, t(10, day=13))
        self.assertEqual(feeder.running_total(), 35_000_000)
        self.assertFalse([n for n in notices(gh) if "cap" in n[4]])

    def test_new_meter_comment_wins(self):
        gh = world()
        feeder, _ = run(gh, t(17))
        gh.repos[mf.REPO][feeder.ledger]["comments"].append(
            {"user": mf.OWNER, "body": "Muse meter 12% used", "created_at": iso(t(17, day=13))})
        feeder2, _ = run(gh, t(18, day=13))
        self.assertEqual(feeder2.running_total(), 60_000_000)


class Stalls(unittest.TestCase):
    def taken(self, gh, number, at, body="see https://example.org/page", **kw):
        return gh.add(mf.REPO, number, f"Muse bundle B{number}", [mf.FOR_MUSE, mf.TAKEN], body,
                      events={mf.FOR_MUSE: at, mf.TAKEN: at}, created=at, **kw)

    def test_stall_moves_to_chatgpt_once(self):
        gh = world()
        self.taken(gh, 470, t(10))
        run(gh, t(13, 5))
        labels = gh.repos[mf.REPO][470]["labels"]
        self.assertIn(mf.STALLED, labels)
        self.assertIn(mf.FOR_CHATGPT, labels)
        self.assertNotIn(mf.FOR_MUSE, labels)
        self.assertEqual(gh.dispatched, [])
        self.assertEqual(len(notices(gh)), 1)
        self.assertIn("since 10:00 AM", notices(gh)[0][4])
        run(gh, t(14))
        self.assertEqual(len(notices(gh)), 1)
        # ChatGPT is pasted by Micah and DeepSeek waits 3 working hours, so nothing starts yet.
        self.assertEqual(gh.dispatched, [])

    def test_clock_pauses_outside_hours(self):
        gh = world()
        self.taken(gh, 470, t(21, 30))
        run(gh, t(8, 59, day=13))
        self.assertIn(mf.FOR_MUSE, gh.repos[mf.REPO][470]["labels"])
        self.assertEqual(gh.dispatched, [])

    def test_push_or_reply_counts_as_progress(self):
        gh = world()
        self.taken(gh, 470, t(10), branch=t(12, 30))
        run(gh, t(13, 30))
        self.assertEqual(gh.dispatched, [])
        gh2 = world()
        self.taken(gh2, 470, t(10), comments=[{"user": mf.OWNER, "body": "working", "created_at": iso(t(12))}])
        run(gh2, t(13, 30))
        self.assertEqual(gh2.dispatched, [])

    def test_done_pr_is_not_a_stall(self):
        gh = world()
        self.taken(gh, 460, t(9), pr=True)
        _, status = run(gh, t(18))
        self.assertEqual(status[460][0], "done")
        self.assertEqual(gh.dispatched, [])

    def test_no_sources_still_goes_to_chatgpt(self):
        gh = world()
        self.taken(gh, 465, t(10), body="audits on github only")
        run(gh, t(13, 30))
        self.assertIn(mf.FOR_CHATGPT, gh.repos[mf.REPO][465]["labels"])
        self.assertEqual(gh.dispatched, [])

    def test_muse_idle_tells_owner_once_a_day(self):
        gh = world()
        state = {"handoffs": {str(n): {"lane": "muse"} for n in (480, 481)}}
        gh.add(mf.REPO, 482, mf.LEDGER_TITLE, [mf.LEDGER], "<!-- feeder-state " + json.dumps(state) + " -->")
        gh.add(mf.REPO, 480, "Muse bundle B9", [mf.FOR_MUSE], "https://example.org",
               events={mf.FOR_MUSE: t(9)}, created=t(9))
        gh.add(mf.REPO, 481, "Muse bundle B10", [mf.FOR_MUSE], "https://example.org",
               events={mf.FOR_MUSE: t(9)}, created=t(9))
        run(gh, t(11, 30))
        self.assertIn(mf.FOR_CHATGPT, gh.repos[mf.REPO][480]["labels"])
        self.assertEqual(gh.dispatched, [])
        self.assertEqual(len(notices(gh)), 1)
        run(gh, t(15))
        self.assertEqual(len(notices(gh)), 1)


class Feeding(unittest.TestCase):
    def test_cap_stops_muse_and_notices_once(self):
        gh = world()
        gh.add(mf.REPO, 403, "Muse research M1", [mf.TAKEN], state="closed", updated=t(9, day=13),
               comments=[{"user": mf.OWNER, "body": "Tokens used: 1M. Running total: 191 million",
                          "created_at": iso(t(9, day=13))}])
        gh.add(mf.REPO, 450, "Muse build: apccs #421", [mf.QUEUE])
        run(gh, t(10, day=13))
        self.assertEqual(len([n for n in notices(gh) if "cap" in n[4]]), 1)
        self.assertNotIn(mf.FOR_MUSE, gh.repos[mf.REPO][450]["labels"])
        self.assertIn(mf.FOR_CHATGPT, gh.repos[mf.REPO][450]["labels"])
        run(gh, t(11, day=13))
        self.assertEqual(len([n for n in notices(gh) if "cap" in n[4]]), 1)

    def test_reply_without_count_uses_budget(self):
        gh = world()
        gh.add(mf.REPO, 404, "Muse research M2", [mf.TAKEN], "About **6 million tokens**.", state="closed",
               updated=t(9), comments=[{"user": mf.OWNER, "body": "done, PR open", "created_at": iso(t(9))}])
        feeder, _ = run(gh, t(10))
        self.assertIsNone(feeder.state["tokens"]["404"]["batch"])
        self.assertEqual(feeder.state["tokens"]["404"]["planned"], 6000000)
        self.assertEqual(feeder.running_total(), mf.FIRST_METER["tokens"])
        self.assertIn("TOKENS.csv", gh.repos[mf.REPO][feeder.ledger]["body"])

    def test_overflow_sends_newest_extras_to_chatgpt(self):
        gh = world()
        state = {"handoffs": {str(n): {"lane": "muse"} for n in range(500, 508)}}
        gh.add(mf.REPO, 482, mf.LEDGER_TITLE, [mf.LEDGER], "<!-- feeder-state " + json.dumps(state) + " -->")
        for n in range(500, 508):
            gh.add(mf.REPO, n, f"Muse bundle {n}", [mf.FOR_MUSE], "https://example.org",
                   events={mf.FOR_MUSE: t(10, 50)}, created=t(10, 50))
        gh.add(mf.REPO, 499, "Muse bundle busy", [mf.FOR_MUSE, mf.TAKEN], "x", events={mf.TAKEN: t(10, 55)})
        run(gh, t(11))
        moved = sorted(n for n in range(500, 508) if mf.FOR_CHATGPT in gh.repos[mf.REPO][n]["labels"])
        self.assertEqual(moved, [505, 506, 507])
        self.assertEqual(gh.dispatched, [])

    def test_new_direct_muse_job_and_queued_build_both_start_with_chatgpt(self):
        gh = world()
        gh.add(mf.REPO, 500, "Muse bundle B9", [mf.FOR_MUSE], "https://example.org", events={mf.FOR_MUSE: t(10, 55)})
        gh.add(mf.REPO, 442, "Muse build: apccs #430", [mf.QUEUE])
        run(gh, t(11))
        for n in (442, 500):
            self.assertEqual(gh.repos[mf.REPO][n]["labels"], [mf.FOR_CHATGPT])
        self.assertFalse(notices(gh))

    def test_queue_goes_to_chatgpt_and_muse_capacity_only_applies_after_failure(self):
        gh = world()
        for n in range(440, 447):
            gh.add(mf.REPO, n, f"Muse build: apccs #{n}", [mf.QUEUE])
        run(gh, t(11))
        for n in range(440, 447):
            self.assertEqual(gh.repos[mf.REPO][n]["labels"], [mf.FOR_CHATGPT])
        self.assertFalse(notices(gh))
        run(gh, t(14))
        promoted = [n for n in range(440, 447) if mf.FOR_MUSE in gh.repos[mf.REPO][n]["labels"]]
        self.assertEqual(promoted, [440, 441, 442, 443, 444])
        self.assertEqual(len(notices(gh)), 7)

    def test_waiting_lane_after_48_hours_goes_to_chatgpt_once(self):
        gh = world()
        gh.add(mf.REPO, 253, "Research on sources", [mf.WAITING], created=t(8, day=9), updated=t(8, day=9))
        gh.add(mf.REPO, 254, "Fresh one", [mf.WAITING], created=t(8, day=12), updated=t(8, day=12))
        run(gh, t(11))
        self.assertIn(mf.FOR_CHATGPT, gh.repos[mf.REPO][253]["labels"])
        self.assertNotIn(mf.FOR_CHATGPT, gh.repos[mf.REPO][254]["labels"])
        self.assertNotIn(mf.FOR_MUSE, gh.repos[mf.REPO][253]["labels"])
        run(gh, t(12))
        self.assertEqual(len([c for c in gh.calls if c[1] == "comment" and c[3] == 253]), 1)

    def test_apccs_handoff_gets_exactly_one_linked_issue(self):
        gh = world()
        gh.add(mf.APCCS, 428, "Fix: Codex CI errors", [mf.LANE], "Repository: x\n\nDo it.", created=t(8, day=1))
        queue = SharedFake(gh)
        run(gh, t(11), queue)
        run(gh, t(12), queue)
        created = [c for c in gh.calls if c[1] == "create" and c[2] == mf.REPO and "apccs #428" in c[4]]
        self.assertEqual(len(created), 1)
        self.assertIn("ChatGPT/Codex", created[0][4])
        job = gh.repos[mf.REPO][created[0][3]]
        self.assertIn(mf.FOR_CHATGPT, job["labels"])
        self.assertIn(mf.BUILD, job["labels"])
        self.assertNotIn(mf.FOR_MUSE, job["labels"])
        self.assertNotIn("Do it.", job["body"])
        self.assertNotIn("#902", gh.repos[mf.REPO][mf.MAP_ISSUE]["body"])
        self.assertNotIn(mf.NEEDS_CLAUDE, gh.repos[mf.REPO][created[0][3]]["labels"])

    def test_missing_queue_token_one_line_a_day(self):
        gh = world()
        gh.repos[mf.REPO][mf.MAP_ISSUE]["body"] = MAP.replace("| ✅ |\n\n## B", "| ❗ |\n\n## B", 1)
        run(gh, t(11))
        run(gh, t(12))
        lines = [n for n in notices(gh) if "QUEUE_TOKEN" in n[4]]
        self.assertEqual(len(lines), 1)
        self.assertIn("settings/secrets/actions/new", lines[0][4])

    def test_gaps_become_one_bundle_and_rows_are_marked(self):
        gh = world()
        gh.repos[mf.REPO][mf.MAP_ISSUE]["body"] = MAP.replace("| ✅ |\n\n## B", "| ❗ |\n\n## B", 1)
        queue = SharedFake(gh)
        run(gh, t(11), queue)
        bundles = [c for c in gh.calls if c[1] == "create" and "bundle" in c[4]]
        self.assertEqual(len(bundles), 1)
        body = gh.repos[mf.REPO][mf.MAP_ISSUE]["body"]
        self.assertNotIn("❗", body)
        self.assertIn(f"🔄 B1 #{bundles[0][3]}", body)
        job = gh.repos[mf.REPO][bundles[0][3]]
        self.assertEqual(job["labels"], [mf.FOR_CHATGPT])
        self.assertIn("ChatGPT/Codex", job["body"])
        self.assertIn("draft pull request", job["body"])
        self.assertNotIn("Muse", job["body"])

    def test_new_fix_issue_adds_one_map_row_and_never_shortens(self):
        gh = world()
        gh.add(mf.REPO, 490, "Fix: phone runner loses jobs", body="The runner drops a job when it restarts.",
               created=t(10), updated=t(10))
        before = len(MAP)
        run(gh, t(11))
        run(gh, t(12))
        body = gh.repos[mf.REPO][mf.MAP_ISSUE]["body"]
        self.assertEqual(body.count("(#490)"), 1)
        self.assertIn("| N34 | phone runner loses jobs (#490)", body)
        self.assertGreaterEqual(len(body), before)
        self.assertTrue(body.index("N34") > body.index("## B.") and body.index("N34") < body.index("## C."))


if __name__ == "__main__":
    unittest.main()
