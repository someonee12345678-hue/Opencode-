import json
import tempfile
import unittest
from pathlib import Path

import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[3]))
from factory.v2.core import FactoryError, Job, Queue
from factory.v2.intake import Intake


class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.queue = Queue(Path(tempfile.mkdtemp()))
        self.intake = Intake(self.queue)

    def test_chat_job_is_restated_then_approved(self):
        self.intake.from_text("Add a greeting", "chat")
        job = Job("x")
        job_id = self.queue.waiting()[0]
        text = self.intake.restate(job_id)
        self.assertIn("Add a greeting", text)
        self.intake.answer(job_id, "Micah", "no, the other file")
        with self.assertRaises(FactoryError):
            self.intake.answer(job_id, "Micah", "no, something else")

    def test_correction_and_yes(self):
        self.intake.from_text("Add a greeting", "chat")
        job_id = self.queue.waiting()[0]
        self.intake.answer(job_id, "Micah", "no, the other file")
        done = self.intake.answer(job_id, "Micah", "yes")
        self.assertEqual(done.state, "confirmed")

    def test_folder_bad_files_are_reported_not_guessed(self):
        inbox = Path(tempfile.mkdtemp())
        (inbox / "a.json").write_text(json.dumps({"id": "f-1", "text": "Fix it"}))
        (inbox / "b.json").write_text("{not json")
        (inbox / "c.json").write_text(json.dumps({"id": "f-2"}))
        result = self.intake.from_folder(inbox)
        self.assertEqual(result[0], "f-1")
        self.assertTrue(result[1].startswith("b.json:"))
        self.assertTrue(result[2].startswith("c.json:"))
        self.assertFalse((inbox / "a.json").exists())
        self.assertTrue((inbox / "b.json").exists())

    def test_unknown_or_duplicate_job_is_refused(self):
        inbox = Path(tempfile.mkdtemp())
        (inbox / "a.json").write_text(json.dumps({"id": "f-1", "text": "Fix it"}))
        self.intake.from_folder(inbox)
        (inbox / "a.json").write_text(json.dumps({"id": "f-1", "text": "Fix it"}))
        result = self.intake.from_folder(inbox)
        self.assertTrue(result[0].startswith("a.json:"))


if __name__ == "__main__":
    unittest.main()
