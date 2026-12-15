#!/usr/bin/env python3
"""Tests for the instant research queue (apccs #418), with fakes.

Selection order itself is PhoneRunner.list_queued_jobs, imported by
opencode_queue.py and not copied, so these tests feed dispatch() the
runner's output shape (already in dispatch order) and pin the new
behaviour: fill free slots up to MAX_QUEUE_IN_FLIGHT, priority first,
the oc-started lock, and the missing-token message.
"""

import os
import unittest

import opencode_queue

HERE = os.path.dirname(os.path.abspath(__file__))
START_PROMPT = "/oc Do what this issue says, following AGENTS.md. One pull request."


class FakeClient:
    def __init__(self, labels, in_flight=0):
        self.labels = {number: set(names) for number, names in labels.items()}
        self.in_flight = in_flight
        self.calls = []

    def count_opencode_in_flight(self):
        self.calls.append(("count",))
        return self.in_flight

    def issue_labels(self, number):
        self.calls.append(("labels", number))
        return set(self.labels.get(number, set()))

    def claim(self, number, retry=False):
        self.calls.append(("claim", number, retry))
        self.labels[number].add("oc-started")
        if not retry:
            self.labels[number].discard("oc-queue")

    def comment(self, number, body):
        self.calls.append(("comment", number, body))


def queued(*items):
    return [
        {"number": number, "title": f"job {number}", "priority": priority,
         "position": number, **extra}
        for number, priority, extra in items
    ]


class DispatchTests(unittest.TestCase):
    def dispatch(self, client, items, in_flight, max_in_flight=2):
        return opencode_queue.dispatch(
            client, items, in_flight, max_in_flight, START_PROMPT,
            log=lambda message: None,
        )

    def test_run_completed_and_one_in_flight_starts_one(self):
        client = FakeClient({11: {"oc-queue"}, 12: {"oc-queue"}})
        started = self.dispatch(
            client, queued((11, False, {}), (12, False, {})), in_flight=1
        )
        self.assertEqual(started, [11])
        self.assertIn(("comment", 11, START_PROMPT), client.calls)
        self.assertNotIn("oc-queue", client.labels[11])
        self.assertIn("oc-started", client.labels[11])

    def test_two_in_flight_starts_none(self):
        client = FakeClient({11: {"oc-queue"}})
        started = self.dispatch(client, queued((11, False, {})), in_flight=2)
        self.assertEqual(started, [])
        self.assertEqual([call for call in client.calls if call[0] != "labels"], [])

    def test_priority_first(self):
        # list_queued_jobs returns oc-priority first; with one free slot the
        # priority item starts even though it is the newer issue.
        client = FakeClient({9: {"oc-queue", "oc-priority"}, 3: {"oc-queue"}})
        started = self.dispatch(
            client, queued((9, True, {}), (3, False, {})), in_flight=1
        )
        self.assertEqual(started, [9])

    def test_lock_prevents_a_double_start(self):
        # The phone runner got #11 first: oc-started is already there when
        # the labels are re-read, so #11 is skipped and #12 starts instead.
        client = FakeClient(
            {11: {"oc-queue", "oc-started"}, 12: {"oc-queue"}}
        )
        started = self.dispatch(
            client, queued((11, False, {}), (12, False, {})), in_flight=1
        )
        self.assertEqual(started, [12])
        self.assertFalse(
            any(call[0] == "comment" and call[1] == 11 for call in client.calls)
        )

    def test_claim_comes_before_the_comment(self):
        client = FakeClient({11: {"oc-queue"}})
        self.dispatch(client, queued((11, False, {})), in_flight=0)
        kinds = [call[0] for call in client.calls]
        self.assertLess(kinds.index("claim"), kinds.index("comment"))

    def test_hold_and_waiting_items_are_skipped(self):
        client = FakeClient(
            {
                11: {"oc-queue", "hold-legal"},
                12: {"oc-queue", "waiting-lane"},
                13: {"oc-queue"},
            }
        )
        started = self.dispatch(
            client,
            queued((11, False, {}), (12, False, {}), (13, False, {})),
            in_flight=1,
        )
        self.assertEqual(started, [13])

    def test_waiting_retry_reposts_its_original_prompt(self):
        client = FakeClient({11: {"waiting-lane"}})
        started = self.dispatch(
            client,
            queued((11, False, {"retry_prompt": "/oc retry this /nvidia"})),
            in_flight=0,
        )
        self.assertEqual(started, [11])
        self.assertIn(("comment", 11, "/oc retry this /nvidia"), client.calls)
        self.assertIn(("claim", 11, True), client.calls)


class MissingTokenTests(unittest.TestCase):
    def test_missing_token_message(self):
        lines = []

        def forbidden_selection():
            raise AssertionError("selection must not run without a token")

        code = opencode_queue.main(
            env={}, client=FakeClient({}), selection=forbidden_selection,
            log=lines.append,
        )
        self.assertEqual(code, 1)
        self.assertEqual(
            lines,
            [
                "Owner: add QUEUE_TOKEN at "
                "https://github.com/someonee12345678-hue/Opencode-"
                "/settings/secrets/actions/new (a fine-grained token with "
                "Issues: read and write on Opencode-)"
            ],
        )

    def test_token_present_dispatches(self):
        client = FakeClient({11: {"oc-queue"}}, in_flight=1)
        code = opencode_queue.main(
            env={"QUEUE_TOKEN": "made-up-token"},
            client=client,
            selection=lambda: (queued((11, False, {})), 2, START_PROMPT),
            log=lambda message: None,
        )
        self.assertEqual(code, 0)
        self.assertIn(("comment", 11, START_PROMPT), client.calls)


class WorkflowTextTests(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(HERE, "opencode-queue.yml"), encoding="utf-8") as handle:
            self.text = handle.read()

    def test_triggers(self):
        self.assertIn('workflows: ["opencode"]', self.text)
        self.assertIn("types: [completed]", self.text)
        self.assertIn("github.event.label.name == 'oc-queue'", self.text)
        self.assertIn("github.event.label.name == 'oc-priority'", self.text)
        self.assertIn("workflow_dispatch:", self.text)
        self.assertIn('cron: "*/30 * * * *"', self.text)

    def test_personal_token_not_github_token_or_opencode_key(self):
        self.assertIn("${{ secrets.QUEUE_TOKEN }}", self.text)
        # Mentioned in a comment as the OpenCode API key, never used as one.
        self.assertNotIn("${{ secrets.OPENCODE }}", self.text)
        self.assertNotIn("${{ secrets.GITHUB_TOKEN }}", self.text)

    def test_one_queue_run_at_a_time(self):
        self.assertIn("group: opencode-queue", self.text)
        self.assertIn("cancel-in-progress: false", self.text)


if __name__ == "__main__":
    unittest.main()
