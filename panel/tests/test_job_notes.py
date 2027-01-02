"""Bundle B30 part `notes`: keep the shared job record clean.

1. A lane can mark an earlier note superseded or wrong, with a one-line
   reason. The note stays in the record's history but is left out of the
   context the next lane gets (claim response and public context).
2. A helper that finished its part is released from the job: answering
   releases it automatically, and it can also release itself; after
   release it is no longer an active helper on the job.
"""

import tempfile
import unittest
from pathlib import Path

from panel.jobs import JobStore
from panel.tests.test_panel import fixture_register
from unittest.mock import patch


def make_job(job_id, lane="codex"):
    return {
        "id": job_id, "text": "public example", "privacy": "public",
        "steps": [{"name": "code", "lane": lane}],
    }


class NoteTests(unittest.TestCase):
    def setUp(self):
        # #742 requires measured eligibility for explicit claims. These
        # tests exercise notes/release, not real provider certification.
        guard = patch("panel.jobs.load_register", side_effect=fixture_register)
        guard.start()
        self.addCleanup(guard.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = JobStore(Path(self.tmp.name) / "jobs.sqlite3")
        self.addCleanup(self.store.close)
        self.store.create(make_job("notes-job"))

    def test_note_appears_in_next_lanes_context(self):
        note = self.store.add_note("notes-job", "codex", "use the v2 API")
        self.assertEqual(note["status"], "active")
        claim = self.store.claim("codex")
        self.assertEqual([item["text"] for item in claim["notes"]],
                         ["use the v2 API"])
        context = self.store.public_context("notes-job")
        self.assertEqual([item["id"] for item in context["notes"]],
                         [note["id"]])

    def test_superseded_note_leaves_context_but_stays_in_history(self):
        old = self.store.add_note("notes-job", "codex", "use the v1 API")
        self.store.add_note("notes-job", "codex", "use the v2 API")
        self.assertTrue(self.store.supersede_note(
            "notes-job", old["id"], lane="factory",
            reason="v1 API was removed",
        ))
        # Out of the context the next lane gets, both ways it is handed on.
        self.assertEqual(
            [item["text"] for item in self.store.notes("notes-job")],
            ["use the v2 API"],
        )
        claim = self.store.claim("codex")
        self.assertEqual([item["text"] for item in claim["notes"]],
                         ["use the v2 API"])
        self.assertEqual(
            [item["text"] for item in
             self.store.public_context("notes-job")["notes"]],
            ["use the v2 API"],
        )
        # Still in the full history, with who marked it and why.
        history = self.store.notes("notes-job", include_superseded=True)
        self.assertEqual(len(history), 2)
        marked = history[0]
        self.assertEqual(marked["status"], "superseded")
        self.assertEqual(marked["superseded_by"], "factory")
        self.assertEqual(marked["supersede_reason"], "v1 API was removed")
        self.assertIsNotNone(marked["superseded_at"])
        self.assertEqual(self.store.get("notes-job")["notes"], history)

    def test_wrong_note_is_marked_wrong(self):
        note = self.store.add_note("notes-job", "codex", "tests live in /tmp")
        self.assertTrue(self.store.supersede_note(
            "notes-job", note["id"], lane="codex",
            reason="tests live in panel/tests", wrong=True,
        ))
        history = self.store.notes("notes-job", include_superseded=True)
        self.assertEqual(history[0]["status"], "wrong")
        self.assertEqual(self.store.notes("notes-job"), [])

    def test_supersede_reason_must_be_one_line(self):
        note = self.store.add_note("notes-job", "codex", "a note")
        for bad in ("", "  ", "two\nlines", "x" * 257):
            with self.assertRaises(ValueError):
                self.store.supersede_note(
                    "notes-job", note["id"], lane="codex", reason=bad)
        # The failed attempts did not mark the note.
        self.assertEqual(self.store.notes("notes-job")[0]["id"], note["id"])

    def test_supersede_unknown_or_already_marked_returns_false(self):
        note = self.store.add_note("notes-job", "codex", "a note")
        self.assertFalse(self.store.supersede_note(
            "notes-job", "no-such-note", lane="codex", reason="stale"))
        self.assertFalse(self.store.supersede_note(
            "missing-job", note["id"], lane="codex", reason="stale"))
        self.assertTrue(self.store.supersede_note(
            "notes-job", note["id"], lane="codex", reason="stale"))
        self.assertFalse(self.store.supersede_note(
            "notes-job", note["id"], lane="codex", reason="stale again"))

    def test_add_note_validation(self):
        self.assertFalse(self.store.add_note("missing-job", "codex", "hi"))
        for lane, text in (("", "hi"), ("codex", ""), ("codex", "  "),
                           ("codex", "x" * 1025)):
            with self.assertRaises(ValueError):
                self.store.add_note("notes-job", lane, text)


class HelperReleaseTests(unittest.TestCase):
    def setUp(self):
        # #742 requires measured eligibility for explicit claims. These
        # tests exercise notes/release, not real provider certification.
        guard = patch("panel.jobs.load_register", side_effect=fixture_register)
        guard.start()
        self.addCleanup(guard.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = JobStore(Path(self.tmp.name) / "jobs.sqlite3")
        self.addCleanup(self.store.close)
        self.store.create(make_job("help-job"))
        self.claim = self.store.claim("codex")
        self.event = self.store.request_help(
            "help-job", self.claim["lease_token"],
            stuck_on="stuck", kind="review",
        )
        self.assertEqual(self.event["status"], "open")
        self.helper = self.event["helper"]
        self.assertIsNotNone(self.helper)

    def test_helper_is_active_until_released(self):
        self.assertEqual(self.store.active_helpers("help-job"), [self.helper])
        self.assertTrue(self.store.is_helper("help-job", self.helper))
        # Only the assigned helper can release itself.
        self.assertFalse(self.store.release_helper(
            "help-job", self.event["id"], "codex"))
        self.assertTrue(self.store.is_helper("help-job", self.helper))
        self.assertTrue(self.store.release_helper(
            "help-job", self.event["id"], self.helper))
        self.assertEqual(self.store.active_helpers("help-job"), [])
        self.assertFalse(self.store.is_helper("help-job", self.helper))
        # The release is recorded in the history, and a second release fails.
        record = self.store.get("help-job")
        event = record["help_events"][0]
        self.assertEqual(event["status"], "released")
        self.assertTrue(event["helper_released"])
        self.assertEqual(event["released_by"], self.helper)
        self.assertIsNotNone(event["released_at"])
        self.assertFalse(self.store.release_helper(
            "help-job", self.event["id"], self.helper))
        # A released helper no longer shows as an open help request.
        self.assertEqual(self.store.help_requests(), [])

    def test_answering_releases_the_helper(self):
        self.assertTrue(self.store.answer_help(
            "help-job", self.event["id"], self.helper, {"status": "done"}))
        self.assertEqual(self.store.active_helpers("help-job"), [])
        self.assertFalse(self.store.is_helper("help-job", self.helper))
        event = self.store.get("help-job")["help_events"][0]
        self.assertEqual(event["status"], "answered")
        self.assertTrue(event["helper_released"])
        self.assertEqual(event["released_by"], self.helper)
        # The job's lease still belongs to the requesting lane throughout.
        record = self.store.get("help-job")
        self.assertEqual(record["lease_lane"], "codex")


if __name__ == "__main__":
    unittest.main()
