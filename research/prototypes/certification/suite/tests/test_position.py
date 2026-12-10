import subprocess
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import position

SUITE = Path(__file__).resolve().parents[1]


def _rows_for(accuracies, n=10):
    positions = {
        "0-20": 0.1,
        "20-40": 0.3,
        "40-60": 0.5,
        "60-80": 0.7,
        "80-100": 0.9,
    }
    rows = []
    for name, accuracy in zip(position.BUCKETS, accuracies):
        correct_count = round(accuracy * n)
        for index in range(n):
            rows.append(
                {
                    "model": "m",
                    "length_tokens": 8000,
                    "position": positions[name],
                    "correct": index < correct_count,
                }
            )
    return rows


class TestPositionCurve(unittest.TestCase):
    def test_flat_curve(self):
        curve = position.position_curve(_rows_for([0.9] * 5), 10)
        self.assertTrue(curve["complete"])
        self.assertFalse(curve["u_shape"])
        self.assertEqual(position.certifiable_accuracy(curve), 0.9)

    def test_u_shape(self):
        curve = position.position_curve(
            _rows_for([0.9, 0.9, 0.6, 0.9, 0.9]), 10
        )
        self.assertTrue(curve["u_shape"])
        self.assertEqual(curve["middle_gap"], 0.3)
        self.assertEqual(position.certifiable_accuracy(curve), 0.6)

    def test_empty_bucket_not_complete(self):
        rows = [
            row
            for row in _rows_for([0.9] * 5, 10)
            if row["position"] == 0.1
        ]
        curve = position.position_curve(rows, 10)
        self.assertFalse(curve["complete"])
        self.assertIsNone(position.certifiable_accuracy(curve))

    def test_positive_pull(self):
        curve = position.position_curve(
            _rows_for([0.5, 0.7, 0.7, 0.7, 0.9]), 10
        )
        self.assertGreater(curve["pull"], 0)

    def test_swap_agreement(self):
        judgements = [
            {"pair_id": "1", "order": "AB", "winner": "A"},
            {"pair_id": "1", "order": "BA", "winner": "A"},
            {"pair_id": "2", "order": "AB", "winner": "B"},
            {"pair_id": "2", "order": "BA", "winner": "B"},
            {"pair_id": "3", "order": "AB", "winner": "A"},
        ]
        result = position.swap_agreement(judgements)
        self.assertEqual(result["pairs"], 2)
        self.assertEqual(result["incomplete"], 1)
        self.assertEqual(result["agreement"], 1.0)
        self.assertEqual(result["first_slot_rate"], 0.5)

    def test_make_probe_items(self):
        fact = "FACT."
        fillers = ["a.", "b.", "c."]
        items = position.make_probe_items(
            fact,
            fillers,
            positions=(0.0, 0.5, 1.0),
            length_sentences=10,
            seed=0,
        )
        self.assertEqual([item["index"] for item in items], [0, 5, 10])
        self.assertEqual(items[0]["text"].split()[0], fact)
        self.assertEqual(items[1]["text"].split()[5], fact)
        self.assertEqual(items[2]["text"].split()[-1], fact)

        again = position.make_probe_items(
            fact,
            fillers,
            positions=(0.0, 0.5, 1.0),
            length_sentences=10,
            seed=0,
        )
        self.assertEqual(
            [item["text"] for item in items],
            [item["text"] for item in again],
        )


class TestCanaryReport(unittest.TestCase):
    def test_fixtures(self):
        script = SUITE / "tools" / "canary_report.py"
        results = SUITE / "fixtures" / "canary_results_sample.jsonl"
        positions = SUITE / "fixtures" / "position_sample.jsonl"
        process = subprocess.run(
            [
                sys.executable,
                str(script),
                str(results),
                "--position",
                str(positions),
                "--min-per-bucket",
                "10",
            ],
            cwd=str(SUITE),
            capture_output=True,
            text=True,
        )
        self.assertEqual(process.returncode, 2, process.stderr)
        lines = process.stdout.splitlines()
        model_a = [line for line in lines if line.startswith("model-a ")]
        model_b = [line for line in lines if line.startswith("model-b ")]
        self.assertTrue(model_a)
        self.assertTrue(model_b)
        self.assertNotIn("UC-D1", model_a[0])
        self.assertIn("UC-D1", model_b[0])
        self.assertTrue(any("40-60=0.6" in line for line in lines))


if __name__ == "__main__":
    unittest.main()
