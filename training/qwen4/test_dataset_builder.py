import json
from pathlib import Path
import tempfile
import unittest

import dataset_builder as db


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


class BuilderTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_receipts_kept_only_when_ok(self):
        folder = self.root / "receipts"
        write_jsonl(folder / "2026-12.jsonl", [
            {"task_text": "Write a Python sort helper", "stack": "python", "tier": "a",
             "final_patch": "def s(x):\n    return sorted(x)", "test_results": "3 passed",
             "outcome": "OK", "tokens": 10},
            {"task_text": "Write a failing helper", "stack": "python", "tier": "a",
             "final_patch": "pass", "test_results": "1 failed", "outcome": "FAILED", "tokens": 5},
        ])
        rows = db.load_receipts(folder)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source"], "receipts")

    def test_filters_drop_legal_kid_secret_address(self):
        self.assertTrue(db.is_legal("Draft a court filing for the custody hearing"))
        self.assertTrue(db.has_secret("use token ghp_1234567890abcdef here"))
        self.assertTrue(db.ADDRESS.search("Meet at 123 Main Street today"))
        self.assertTrue(db.is_kid("rows for the kid profile", "tasks"))
        kept_train, holdout, counts = db.build(tasks_dir=self._tasks([
            {"name": "ok", "prompt": "Write add(a, b) in Python.",
             "code": "def add(a, b):\n    return a + b\n",
             "tests": [[[1, 2], 3]], "date": "2026-12-01"},
            {"name": "bad", "prompt": "Write mul(a, b) in Python.",
             "code": "def mul(a, b):\n    return a + b\n",
             "tests": [[[2, 3], 6]], "date": "2026-12-01"},
            {"name": "legal", "prompt": "Write a letter to the court about a defendant.",
             "code": "def add(a, b):\n    return a + b\n",
             "tests": [[[1, 2], 3]], "date": "2026-12-01"},
        ]))
        self.assertEqual(counts["dropped"]["unverified_task"], 1)
        self.assertEqual(counts["dropped"]["legal"], 1)
        self.assertGreaterEqual(counts["real_rows"], 1)
        # Fewer than 300 real rows: generated tasks top the set up to 300.
        self.assertEqual(counts["kept"], 300)
        self.assertGreater(counts["generated_rows"], 0)
        self.assertEqual(counts["holdout"], 45)
        self.assertEqual(counts["train"], 255)
        for row in kept_train[:5]:
            self.assertIn("<|im_start|>user", row["text"])
            self.assertLessEqual(db.estimate_tokens(row["text"]), db.MAX_TOKENS)

    def _tasks(self, rows):
        folder = self.root / "tasks"
        write_jsonl(folder / "tasks.jsonl", rows)
        return folder

    def test_redaction_and_cleaning(self):
        text = db.redact("mail me at a@example.com or 604-555-1234, password = hunter2")
        self.assertNotIn("a@example.com", text)
        self.assertNotIn("hunter2", text)
        cleaned = db.clean("RESULT: PASS\nChatGPT said the helper works")
        self.assertNotIn("RESULT:", cleaned)
        self.assertNotIn("ChatGPT", cleaned)

    def test_job_records_need_checks_that_ran(self):
        folder = self.root / "jobs"
        write_jsonl(folder / "jobs.jsonl", [
            {"goal": "Fix the parser", "result": "Parser fixed", "checks_passed": True,
             "date": "2026-12-02"},
            {"goal": "Claim only", "result": "Done, trust me", "date": "2026-12-02"},
            {"goal": "Evidence run", "result": "Tests in CI run 12", "test_result": True,
             "evidence": "CI run 12", "date": "2026-12-03"},
        ])
        rows = db.load_job_records(folder)
        self.assertEqual(len(rows), 2)


if __name__ == "__main__":
    unittest.main()
