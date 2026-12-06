#!/usr/bin/env python3
"""End-to-end offline test for the command line entry point."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

QB_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QB_DIR))

from main import main  # noqa: E402


class MainTests(unittest.TestCase):
    def test_offline_run_writes_markdown_and_json(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch("runner.time.sleep", lambda _seconds: None):
            code = main([
                "--docs", str(QB_DIR / "documents"),
                "--out", tmp,
                "--fixtures", str(QB_DIR / "fixtures" / "offline_results.json"),
                "--generated-at", "2026-12-06",
            ])
            self.assertEqual(code, 0)
            md_path = Path(tmp) / "report.md"
            json_path = Path(tmp) / "report.json"
            self.assertTrue(md_path.exists())
            self.assertTrue(json_path.exists())
            self.assertIn("UCLRCDE", md_path.read_text(encoding="utf-8"))

            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertGreaterEqual(len(payload["queries"]), 20)
            self.assertLessEqual(len(payload["queries"]), 40)
            self.assertTrue(payload["kept"])
            self.assertTrue(payload["dropped"])
            modes = {run["mode"] for run in payload["runs"]}
            self.assertEqual(modes, {"auto", "tap"})
            texts = " ".join(q["text"] for q in payload["queries"])
            self.assertIn("spousal support", texts)
            self.assertIn("relocation", texts)


if __name__ == "__main__":
    unittest.main()
