import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import presidio_adapter
import scrub

FIXTURES = ROOT / "fixtures"
PEOPLE = FIXTURES / "made_up_people.json"
AFFIDAVIT = FIXTURES / "made_up_affidavit.txt"
CITATION = "Rule 9-1 of the Example Family Rules"
VALUES = (
    "Jane Quinn Example", "Jane Example", "Ms. Example", "Jane",
    "Robert Lee Sample", "Rob Sample", "Mr. Sample", "Sample",
    "Ava Example", "Ava", "EXAMPLE", "jane@example.com", "rob@example.com",
    "604-555-0199", "(604) 555-0188", "+1 604 555 0177", "V5A 1S6",
    "123 456 789", "9123 456 789", "#203-4455 Fictional Avenue",
    "F-12345", "March 3, 2015",
)


class ScrubTests(unittest.TestCase):
    def setUp(self):
        self.people = json.loads(PEOPLE.read_text(encoding="utf-8"))
        self.matter = scrub.Matter.from_people(self.people)
        self.original = AFFIDAVIT.read_text(encoding="utf-8")

    def assert_no_values(self, text):
        for value in VALUES:
            with self.subTest(value=value):
                self.assertIsNone(re.search(
                    r"(?<!\w)" + re.escape(value) + r"(?!\w)", text, re.I,
                ))

    def test_fixture_recall_and_preservation(self):
        result = scrub.scrub(self.original, self.matter, use_presidio=False)
        self.assert_no_values(result["text"].replace(CITATION, ""))
        self.assertEqual(scrub.leak_check(result["text"], self.matter), [])
        for literal in ("On May 4, 2026", "will", CITATION, "June 11, 2026", "2026-07-07"):
            self.assertIn(literal, result["text"])

    def test_save_and_load_preserves_assignments(self):
        first = scrub.scrub("Jane Quinn Example and 604-555-0199", self.matter, False)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "matter.json"
            self.matter.save(path)
            loaded = scrub.Matter.load(path)
            second = scrub.scrub("JANE and 604.555.0199", loaded, False)
        self.assertEqual(first["text"], second["text"])
        self.assert_no_values(repr(loaded))

    def test_avoids_real_initials(self):
        for name, initials in (
            ("Jane Quinn Example", "J.E."), ("Robert Lee Sample", "R.S."),
            ("Alix Blank", "A.B."),
        ):
            matter = scrub.Matter.from_people([{"role": "test", "names": [name]}])
            self.assertNotEqual(scrub.scrub(name, matter, False)["text"], initials)

    def test_possessive_titles_and_whole_words(self):
        result = scrub.scrub("Sample's, Dr. SAMPLE’s, Sampleton, EXAMPLE", self.matter, False)
        self.assertEqual(result["text"], "C.D.'s, C.D.’s, Sampleton, A.B.")

    def test_longest_match_and_unlisted_first_names(self):
        matter = scrub.Matter.from_people([
            {"role": "one", "names": ["May Quinn"]},
            {"role": "two", "names": ["Will Cedar"]},
        ])
        result = scrub.scrub("May and Will met Quinn at maya.quinn@example.com.", matter, False)
        self.assertEqual(result["text"], "May and Will met A.B. at [EMAIL-1].")

    def test_restore_and_preview(self):
        text = "Jane Quinn Example met Robert Lee Sample and Ava Example."
        result = scrub.scrub(text, self.matter, False)
        self.assertEqual(scrub.restore(result["text"], self.matter), text)
        self.assertEqual(scrub.preview(text, result), "⟦A.B.⟧ met ⟦C.D.⟧ and ⟦E.F.⟧.")
        self.assertEqual([text[start:end] for start, end, _ in result["spans"]],
                         [person["names"][0] for person in self.people])

    def test_detector_formats_and_placeholder_protection(self):
        text = (
            "6045550199 604.555.0199 v5a1s6 [PHONE-1]\n"
            "SIN 123456789\nPersonal Health Number: 9123456789\n"
            "Unit 5, 4455 Fictional Ave\nRegistry No. FS12345\n"
            "DOB 2015-03-03\nDate of birth 03/03/2015\n"
            "Court File E123456\nThe reference date is 2015-03-03."
        )
        result = scrub.scrub(text, self.matter, False)
        self.assertEqual(result["text"], (
            "[PHONE-1] [PHONE-1] [POSTAL-1] [PHONE-1]\n"
            "SIN [SIN-1]\nPersonal Health Number: [PHN-1]\n"
            "[ADDRESS-1]\nRegistry No. [FILE-1]\n"
            "DOB [DOB-1]\nDate of birth [DOB-2]\n"
            "Court File [FILE-2]\nThe reference date is 2015-03-03."
        ))

    def test_leak_check_and_gate_confirmation(self):
        result = scrub.scrub(self.original, self.matter, False)
        self.assertEqual(scrub.leak_check(result["text"] + "\nROB SAMPLE", self.matter),
                         ["Rob Sample", "Sample"])
        self.assert_no_values(json.dumps(result["receipt"]))
        with patch.object(presidio_adapter, "available", return_value=False):
            self.assertFalse(scrub.gate(self.original, self.matter)["ready"])
            self.assertTrue(scrub.gate(self.original, self.matter, confirmed=True)["ready"])
            # This ordinary reference date matches a DOB stored in the matter.
            leaked = scrub.gate("Meeting on March 3, 2015", self.matter, confirmed=True)
        self.assertFalse(leaked["ready"])
        self.assert_no_values(json.dumps(leaked["reasons"]))

    def test_gate_requires_flag_review_even_after_send_confirmation(self):
        result = {
            "text": "See [PLACE-1].",
            "receipt": [{"placeholder": "[PLACE-1]", "type": "LOCATION",
                         "count": 1, "needs_confirm": True}],
        }
        with patch.object(scrub, "scrub", return_value=result):
            held = scrub.gate("", self.matter, confirmed=True)
            self.assertFalse(held["ready"])
            self.assert_no_values(json.dumps(held["reasons"]))
            self.assertTrue(scrub.gate("", self.matter, True, True)["ready"])

    def test_optional_detection_integration_with_stub(self):
        text = "Nora Fiction met Nora Fiction in Imaginary Bay."
        spans = [(0, 12, "PERSON"), (17, 29, "PERSON"), (33, 46, "LOCATION")]
        with patch.object(presidio_adapter, "available", return_value=True):
            with patch.object(presidio_adapter, "analyze", return_value=spans):
                result = scrub.scrub(text, self.matter)
        self.assertEqual(result["text"], "G.H. met G.H. in [PLACE-1].")
        self.assertEqual([item["count"] for item in result["receipt"]], [2, 1])
        self.assertTrue(all(item["needs_confirm"] for item in result["receipt"]))
        with patch.object(presidio_adapter, "available", return_value=False):
            self.assertFalse(scrub.gate(result["text"], self.matter, confirmed=True)["ready"])

    @unittest.skipUnless(presidio_adapter.available(), "Optional English spaCy model unavailable")
    def test_presidio(self):
        text = "The witness, Oliver Quibble, traveled to Vancouver."
        result = scrub.scrub(text, self.matter, use_presidio=True)
        self.assertNotIn("Oliver Quibble", result["text"])
        self.assertNotIn("Vancouver", result["text"])
        self.assertTrue(all(item["needs_confirm"] for item in result["receipt"]))

    def test_cli(self):
        def run(*args):
            return subprocess.run(
                [sys.executable, str(ROOT / "cli.py"), *map(str, args)],
                cwd=directory, capture_output=True, text=True, check=True,
            )

        with tempfile.TemporaryDirectory() as directory:
            matter = Path(directory) / "matter.json"
            clean = Path(directory) / "scrubbed.txt"
            result = run("scrub", "--people", PEOPLE, "--matter", matter, AFFIDAVIT)
            self.assert_no_values(result.stdout.replace(CITATION, ""))
            self.assert_no_values(result.stderr)
            self.assertTrue(json.loads(result.stderr))
            clean.write_text(result.stdout, encoding="utf-8")
            restored = run("restore", "--matter", matter, clean)
            for person in self.people:
                self.assertIn(person["names"][0], restored.stdout)
            self.assertEqual(restored.stderr, "")
            forgotten = run("forget", "--matter", matter)
            self.assertEqual((forgotten.stdout, forgotten.stderr), ("", ""))
            self.assertFalse(matter.exists())

    @unittest.skipUnless(os.name == "posix", "POSIX permission bits required")
    def test_matter_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "matter.json"
            self.matter.save(path)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
