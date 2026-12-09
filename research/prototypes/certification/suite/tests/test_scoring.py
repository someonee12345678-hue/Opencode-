#!/usr/bin/env python3
"""Standard-library tests for the suite scorer.

No model call is made. The scorer reads made-up seed items and a recorded run
file from the fixtures directory.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

SUITE = Path(__file__).resolve().parents[1]
TOOLS = SUITE / "tools"
sys.path.insert(0, str(TOOLS))

import scoring  # noqa: E402

SEED_DIR = SUITE / "seed"
FIXTURES = SUITE / "fixtures"


class SeedTests(unittest.TestCase):
    def test_every_step_has_a_seed_file(self):
        for step in range(1, 8):
            self.assertTrue(scoring.seed_path(step, SEED_DIR).exists(), step)

    def test_every_step_has_ten_made_up_items(self):
        for step in range(1, 8):
            items = scoring.load_seed(step, SEED_DIR)
            self.assertEqual(len(items), 10, step)

    def test_seed_item_ids_are_unique_within_a_step(self):
        for step in range(1, 8):
            ids = [item["id"] for item in scoring.load_seed(step, SEED_DIR)]
            self.assertEqual(len(ids), len(set(ids)), step)

    def test_every_seed_item_says_it_is_made_up(self):
        for step in range(1, 8):
            for item in scoring.load_seed(step, SEED_DIR):
                self.assertTrue(item.get("made_up"), (step, item["id"]))

    def test_no_seed_item_carries_a_real_citation(self):
        for step in range(1, 8):
            text = json.dumps(scoring.load_seed(step, SEED_DIR))
            self.assertNotIn("canlii.org", text, step)
            self.assertNotIn("www.bclaws.gov.bc.ca", text, step)


class PerfectRunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = scoring.evaluate_run(
            SEED_DIR, FIXTURES / "perfect_run.json"
        )

    def test_the_report_names_the_model(self):
        self.assertEqual(self.report["model"], "made-up-model-v0")
        self.assertEqual(self.report["provider"], "made-up-provider")

    def test_every_step_is_scored(self):
        self.assertEqual(sorted(self.report["steps"], key=int), ["1", "2", "3", "4", "5", "6", "7"])

    def test_a_perfect_run_passes_every_bar(self):
        for step, result in self.report["steps"].items():
            self.assertTrue(result["passed"], (step, result["failed"]))

    def test_the_run_is_certified(self):
        self.assertTrue(self.report["certified"])

    def test_step_five_reports_the_key_passage_recall(self):
        self.assertIn("key_passage_recall", self.report["steps"]["5"]["metrics"])

    def test_step_five_reports_the_position_test(self):
        positions = self.report["steps"]["5"]["metrics"]["key_passage_recall_by_position"]
        self.assertEqual(sorted(positions), ["end", "middle", "start"])

    def test_step_six_reports_invented_citations(self):
        self.assertEqual(self.report["steps"]["6"]["metrics"]["invented_citation_rate"], 0.0)

    def test_the_critic_company_is_different_from_the_answer_company(self):
        self.assertTrue(self.report["steps"]["7"]["metrics"]["critic_independent"])


class FlawedRunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = scoring.evaluate_run(SEED_DIR, FIXTURES / "flawed_run.json")

    def test_a_paraphrased_quote_fails_the_quote_bar(self):
        self.assertFalse(self.report["steps"]["5"]["passed"])
        self.assertTrue(
            any("quote_verbatim_rate" in line for line in self.report["steps"]["5"]["failed"])
        )

    def test_an_invented_citation_fails_the_answer_step(self):
        self.assertFalse(self.report["steps"]["6"]["passed"])
        self.assertTrue(
            any("invented_citation_rate" in line for line in self.report["steps"]["6"]["failed"])
        )

    def test_a_wrong_jurisdiction_fails_the_answer_step(self):
        self.assertFalse(self.report["steps"]["6"]["passed"])
        self.assertTrue(
            any("jurisdiction_correct_rate" in line for line in self.report["steps"]["6"]["failed"])
        )

    def test_a_missed_planted_error_fails_the_critic_step(self):
        self.assertFalse(self.report["steps"]["7"]["passed"])

    def test_a_false_alarm_fails_the_critic_step(self):
        self.assertTrue(
            any("false_alarm_rate" in line for line in self.report["steps"]["7"]["failed"])
        )

    def test_the_run_is_not_certified(self):
        self.assertFalse(self.report["certified"])

    def test_the_report_lists_the_error_codes_it_saw(self):
        self.assertIn("UC-Q1", self.report["error_codes_seen"])
        self.assertIn("UC-C1", self.report["error_codes_seen"])


def _report_for(data):
    """Score a modified copy of the perfect fixture without touching the file."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "run.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return scoring.evaluate_run(SEED_DIR, path)


def _perfect_fixture():
    with open(FIXTURES / "perfect_run.json", "r", encoding="utf-8") as handle:
        return json.load(handle)


class CriticGateTests(unittest.TestCase):
    def test_a_same_company_critic_blocks_certification(self):
        data = _perfect_fixture()
        data["answer_company"] = "answerco"
        data["critic_company"] = "answerco"
        report = _report_for(data)
        self.assertFalse(report["steps"]["7"]["metrics"]["critic_independent"])
        self.assertFalse(report["steps"]["7"]["passed"])
        self.assertFalse(report["certified"])

    def test_a_missing_critic_blocks_certification(self):
        data = _perfect_fixture()
        data.pop("critic_company", None)
        report = _report_for(data)
        self.assertFalse(report["steps"]["7"]["metrics"]["critic_independent"])
        self.assertFalse(report["steps"]["7"]["passed"])
        self.assertFalse(report["certified"])


class RepeatStabilityTests(unittest.TestCase):
    def test_a_run_with_no_repeat_data_fails_the_stability_bar(self):
        data = _perfect_fixture()
        for step in data["steps"].values():
            for item in step["items"]:
                item.pop("repeat_outputs", None)
        report = _report_for(data)
        self.assertEqual(report["steps"]["1"]["metrics"]["repeat_stability_rate"], 0.0)
        self.assertFalse(report["steps"]["1"]["passed"])
        self.assertFalse(report["certified"])


class ErrorCodeTests(unittest.TestCase):
    def test_an_empty_answer_raises_the_transient_retry_code(self):
        data = _perfect_fixture()
        data["steps"]["6"]["items"][0]["output"]["answer"] = "   "
        report = _report_for(data)
        self.assertIn("UC-R1", report["error_codes_seen"])
        self.assertNotIn("UC-F1", report["error_codes_seen"])
        self.assertFalse(report["steps"]["6"]["passed"])

    def test_a_recorded_per_item_error_code_is_honoured(self):
        data = _perfect_fixture()
        data["steps"]["1"]["items"][0]["error_code"] = "UC-R1"
        report = _report_for(data)
        self.assertIn("UC-R1", report["error_codes_seen"])

    def test_a_non_verbatim_step_six_quote_raises_the_quote_code(self):
        data = _perfect_fixture()
        data["steps"]["6"]["items"][0]["output"]["quotes"][0]["text"] = (
            "A paraphrase that is not in the supplied quote."
        )
        report = _report_for(data)
        self.assertFalse(report["steps"]["6"]["passed"])
        self.assertIn("UC-Q1", report["error_codes_seen"])

    def test_a_missed_planted_quote_error_at_step_seven_raises_the_quote_code(self):
        data = _perfect_fixture()
        item = data["steps"]["7"]["items"][0]
        item["output"]["flagged"] = False
        item.pop("error_code", None)
        report = _report_for(data)
        self.assertFalse(report["steps"]["7"]["passed"])
        self.assertIn("UC-Q1", report["error_codes_seen"])


class MetricTests(unittest.TestCase):
    def test_the_issue_recall_of_step_one_is_computed_by_code(self):
        items = scoring.load_seed(1, SEED_DIR)
        outputs = {
            item["id"]: {
                "issues": item["expected"]["issues"],
                "jurisdiction": item["expected"]["jurisdiction"],
                "dates": item["expected"]["dates"],
                "source_sentences": item["expected"]["source_sentences"],
            }
            for item in items
        }
        metrics = scoring.score_step(1, items, outputs)
        self.assertEqual(metrics["issue_recall"], 1.0)
        self.assertEqual(metrics["jurisdiction_correct"], 1.0)

    def test_a_missing_issue_lowers_the_recall(self):
        items = scoring.load_seed(1, SEED_DIR)
        item = items[0]
        outputs = {
            other["id"]: {
                "issues": other["expected"]["issues"],
                "jurisdiction": other["expected"]["jurisdiction"],
                "dates": other["expected"]["dates"],
                "source_sentences": other["expected"]["source_sentences"],
            }
            for other in items[1:]
        }
        outputs[item["id"]] = {
            "issues": [],
            "jurisdiction": item["expected"]["jurisdiction"],
            "dates": item["expected"]["dates"],
            "source_sentences": item["expected"]["source_sentences"],
        }
        metrics = scoring.score_step(1, items, outputs)
        self.assertLess(metrics["issue_recall"], 1.0)


if __name__ == "__main__":
    unittest.main()
