"""Tests for software_factory.intake — chat + folder intake, restate-and-confirm.

Zero credentials, zero network, stdlib only.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from software_factory.core import JobQueue  # noqa: E402
from software_factory.intake import Intake  # noqa: E402


class TestChatIntake(unittest.TestCase):
    def test_chat_text_becomes_a_queued_job(self):
        q = JobQueue()
        intake = Intake(q)
        job = intake.submit_chat("Build a made-up widget")
        self.assertEqual(job.goal, "Build a made-up widget")
        self.assertEqual(job.state, "queued")
        self.assertEqual(job.source, "chat")
        self.assertEqual(len(q), 1)

    def test_empty_chat_text_refused(self):
        intake = Intake(JobQueue())
        with self.assertRaises(ValueError):
            intake.submit_chat("   ")

    def test_restate_asks_is_this_what_you_mean(self):
        intake = Intake(JobQueue())
        job = intake.submit_chat("Build a made-up widget")
        text = intake.restate(job)
        self.assertIn("Build a made-up widget", text)
        self.assertIn("Is this what you mean?", text)
        self.assertIn("Is that everything?", text)

    def test_one_approval_covers_the_whole_job(self):
        intake = Intake(JobQueue())
        job = intake.submit_chat("Build a made-up widget")
        intake.confirm(job.id, approved_by="Micah")
        self.assertEqual(job.approved_by, "Micah")
        self.assertEqual(job.state, "confirmed")
        # A second, different approver cannot overwrite the one approval.
        with self.assertRaises(ValueError):
            intake.confirm(job.id, approved_by="Someone Else")


class TestFolderIntake(unittest.TestCase):
    def test_folder_files_become_jobs_once(self):
        q = JobQueue()
        intake = Intake(q)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "job_a.txt").write_text("Sort the made-up list\n",
                                              encoding="utf-8")
            (folder / "job_b.json").write_text(
                json.dumps({"goal": "Count made-up rows", "lane": "codex"}),
                encoding="utf-8")
            jobs = intake.submit_folder(folder)
            self.assertEqual(len(jobs), 2)
            self.assertEqual(len(q), 2)
            # Re-scanning the same folder never double-queues.
            again = intake.submit_folder(folder)
            self.assertEqual(again, [])
            self.assertEqual(len(q), 2)

    def test_folder_ignores_non_job_files_and_bad_json(self):
        q = JobQueue()
        intake = Intake(q)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "notes.bin").write_bytes(b"\x00\x01")
            (folder / "broken.json").write_text("{not json", encoding="utf-8")
            jobs = intake.submit_folder(folder)
            self.assertEqual(jobs, [])
            self.assertEqual(len(q), 0)


if __name__ == "__main__":
    unittest.main()
