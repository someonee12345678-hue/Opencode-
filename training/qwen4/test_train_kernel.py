import json
from pathlib import Path
import tempfile
import unittest

import train_kernel as tk


class BudgetTest(unittest.TestCase):
    def test_week_budget_is_half_the_quota(self):
        self.assertEqual(tk.week_budget_seconds(30), 15 * 3600)
        self.assertEqual(tk.week_budget_seconds(10), 5 * 3600)

    def test_allowed_seconds_takes_the_smallest_cap(self):
        key = tk.week_key()
        self.assertEqual(tk.allowed_seconds({}, quota_hours=30), tk.DEFAULT_NIGHT_CAP_SECONDS)
        used = {key: 14 * 3600}
        self.assertEqual(tk.allowed_seconds(used, quota_hours=30), 3600)
        spent = {key: 15 * 3600}
        self.assertEqual(tk.allowed_seconds(spent, quota_hours=30), 0)

    def test_record_use_accumulates(self):
        key = tk.week_key()
        state = tk.record_use({}, 600)
        state = tk.record_use(state, 300)
        self.assertEqual(state[key], 900)


class CheckpointTest(unittest.TestCase):
    def test_newest_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertIsNone(tk.newest_checkpoint(root))
            older = root / "trainer" / "checkpoint-200"
            newer = root / "trainer" / "checkpoint-400"
            older.mkdir(parents=True)
            newer.mkdir(parents=True)
            import os
            os.utime(older, (1000, 1000))
            os.utime(newer, (2000, 2000))
            self.assertEqual(tk.newest_checkpoint(root), newer)

    def test_quant_from_probe_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "memory.json").write_text(json.dumps(dict(
                status="ok", stage="complete",
                gguf="UD-IQ1_S/Qwen4-35B-A3B-UD-IQ1_S-00001-of-00002.gguf")))
            self.assertEqual(tk.quant_from_probe(root), "UD-IQ1_S")
            self.assertEqual(tk.quant_from_probe(root / "missing"), "UD-IQ2_XXS")


if __name__ == "__main__":
    unittest.main()
