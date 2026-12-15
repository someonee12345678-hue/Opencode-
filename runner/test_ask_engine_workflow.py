#!/usr/bin/env python3
"""Tests for the ask-engine workflow's safety rules.

The workflow is mostly YAML, so these tests read it as text and pin the
promises the issue makes: the owner is the only one who can start it, the
scenario arrives through an environment variable, the job has only the two
permissions it needs, and it cannot run forever.
"""

import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
WORKFLOW = os.path.join(HERE, "ask-engine.yml")
OWNER = "someonee12345678-hue"


def read_workflow():
    with open(WORKFLOW, encoding="utf-8") as handle:
        return handle.read()


class AskEngineWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.text = read_workflow()

    def test_it_starts_on_an_owner_added_ask_engine_label(self):
        self.assertIn("issues:", self.text)
        self.assertIn("types: [labeled]", self.text)
        self.assertIn("github.event.label.name == 'ask-engine'", self.text)
        self.assertIn(f"github.event.sender.login == '{OWNER}'", self.text)

    def test_it_also_takes_a_manual_scenario_input(self):
        self.assertIn("workflow_dispatch:", self.text)
        self.assertIn("scenario:", self.text)

    def test_the_job_allows_time_to_post_the_report_after_the_engine_stops(self):
        self.assertRegex(self.text, r"(?m)^    timeout-minutes: 50$")
        self.assertRegex(self.text, r'(?m)^          CASELAW_TIME_BUDGET_SECONDS: "2400"$')

    def test_permissions_are_only_contents_read_and_issues_write(self):
        match = re.search(r"(?m)^permissions:\n((?:  [^\n]*\n)+)", self.text)
        self.assertIsNotNone(match)
        entries = [line.strip() for line in match.group(1).splitlines()
                   if line.strip()]
        self.assertEqual(entries, ["contents: read", "issues: write"])

    def test_the_scenario_arrives_through_one_environment_variable(self):
        self.assertIn(
            "SCENARIO: ${{ github.event.issue.body || "
            "github.event.inputs.scenario }}",
            self.text)
        # The issue body must never be pasted into the script itself.
        self.assertEqual(self.text.count("github.event.issue.body"), 1)
        self.assertIn(
            'python3 research/prototypes/caselaw_v0/cli.py "$SCENARIO"',
            self.text)

    def test_both_free_lanes_come_from_secrets(self):
        self.assertIn("secrets.NVIDIA_API_KEY", self.text)
        self.assertIn("secrets.GROQ_API_KEY", self.text)
        self.assertNotRegex(self.text, r"(?i)echo\s+.*secrets\.")

    def test_the_report_is_posted_as_a_comment_or_in_the_summary(self):
        self.assertIn("gh issue comment", self.text)
        self.assertIn("--body-file", self.text)
        self.assertIn("GITHUB_STEP_SUMMARY", self.text)


if __name__ == "__main__":
    unittest.main()
