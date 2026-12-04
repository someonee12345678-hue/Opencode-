#!/usr/bin/env python3
"""Standard-library tests for check_cards.py.

Run with:
    python3 -m unittest discover -s research/library/tests -v

Every card and index row here is made up. These tests never touch the network
or a real repository.
"""

import csv
import io
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import check_cards  # noqa: E402

CARD_ID = "2611.00001"
OTHER_ID = "2611.00002"
STATUS_PATH = check_cards.STATUS_CSV


def index_row(arxiv_id=CARD_ID, title="A study of 12 datasets",
              abstract="We use 12 datasets and reach 70% accuracy."):
    return {
        "arxiv_id": arxiv_id,
        "date": "2026-12-01",
        "title": title,
        "first_author": "Test Author",
        "categories": "cs.CL",
        "topics": "1",
        "link": "https://arxiv.org/abs/" + arxiv_id,
        "github_links": "",
        "abstract": abstract,
    }


def make_card(
    arxiv_id=CARD_ID,
    evidence="We use 12 datasets and reach 70% accuracy.",
    title="A made-up paper",
    date="2026-12-03",
):
    return """# {title}

- **arXiv:** <https://arxiv.org/abs/{arxiv_id}>
- **Date:** {date}
- **Topics:** 1 Recency bias
- **Tier:** abstract

## Claim

The made-up paper claims a small effect.

## Evidence

{evidence}

## Limits

Only one made-up benchmark.

## Relevance to our work

- **UCLRCDE:** A made-up use.
- **APCCS:** A made-up use.
- **Prompt optimizer:** A made-up use.
- **Local model server:** A made-up use.

## Techniques

- A made-up technique.

## Code links

- None found

## Deep-read decision

not a deep-read candidate: made-up reason.

## Written by

- Bot: Test
- Model: test-model
- Date: {date}
""".format(title=title, arxiv_id=arxiv_id, date=date, evidence=evidence)


def status_text(rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["arxiv_id", "tier", "reason", "updated"])
    for row in rows:
        writer.writerow(row)
    return buffer.getvalue()


def base_status():
    return status_text([
        [CARD_ID, "unread", "", "2026-12-02"],
        [OTHER_ID, "unread", "", "2026-12-02"],
    ])


def branch_status(tier="abstract", other_tier="unread"):
    return status_text([
        [CARD_ID, tier, "abstract card written", "2026-12-03"],
        [OTHER_ID, other_tier, "", "2026-12-02"],
    ])


class ChangeTests(unittest.TestCase):
    def test_accepts_new_cards_and_modified_status(self):
        changes = check_cards.parse_name_status(
            "A\t%s%s.md\nM\t%s\n"
            % (check_cards.CARDS_PREFIX, CARD_ID, STATUS_PATH)
        )
        failures, new_ids, paths = check_cards.check_changes(changes)
        self.assertEqual(failures, [])
        self.assertEqual(new_ids, {CARD_ID})
        self.assertEqual(
            paths,
            {
                "%s%s.md" % (check_cards.CARDS_PREFIX, CARD_ID),
                STATUS_PATH,
            },
        )

    def test_rejects_deleted_modified_and_outside_files(self):
        cases = [
            ("D\t%s\n" % STATUS_PATH, "deleted"),
            ("M\t%s%s.md\n" % (check_cards.CARDS_PREFIX, CARD_ID), "not a new file"),
            ("A\tREADME.md\n", "unexpected changed file"),
            ("A\t%snotes.txt\n" % check_cards.CARDS_PREFIX, "unexpected changed file"),
        ]
        for text, expected in cases:
            with self.subTest(expected=expected):
                failures, _ids, _paths = check_cards.check_changes(
                    check_cards.parse_name_status(text)
                )
                self.assertTrue(any(expected in line for line in failures), failures)

    def test_rejects_a_renamed_card(self):
        text = "R100\t%s%s.md\t%s%s.md\n" % (
            check_cards.CARDS_PREFIX,
            CARD_ID,
            check_cards.CARDS_PREFIX,
            OTHER_ID,
        )
        failures, _ids, _paths = check_cards.check_changes(
            check_cards.parse_name_status(text)
        )
        self.assertTrue(any("renamed" in line for line in failures), failures)


class IdAndStatusTests(unittest.TestCase):
    def test_card_id_must_be_in_the_index(self):
        failures = check_cards.check_card_ids({CARD_ID, OTHER_ID}, [index_row()])
        self.assertEqual(failures, ["card id not in index: %s" % OTHER_ID])

    def test_good_status_transition_passes(self):
        failures = check_cards.check_status(
            base_status(), branch_status(), {CARD_ID}
        )
        self.assertEqual(failures, [])

    def test_other_row_change_is_refused(self):
        failures = check_cards.check_status(
            base_status(), branch_status(other_tier="abstract"), {CARD_ID}
        )
        self.assertTrue(
            any("row changed without a new card" in line for line in failures),
            failures,
        )

    def test_new_card_must_start_unread_and_become_abstract(self):
        failures = check_cards.check_status(
            status_text([
                [CARD_ID, "abstract", "", "2026-12-02"],
                [OTHER_ID, "unread", "", "2026-12-02"],
            ]),
            branch_status(),
            {CARD_ID},
        )
        self.assertTrue(any("was not unread" in line for line in failures), failures)

        failures = check_cards.check_status(
            base_status(), branch_status(tier="deep"), {CARD_ID}
        )
        self.assertTrue(any("did not become abstract" in line for line in failures))

    def test_missing_new_id_is_refused(self):
        failures = check_cards.check_status(
            status_text([[OTHER_ID, "unread", "", "2026-12-02"]]),
            branch_status(),
            {CARD_ID},
        )
        self.assertTrue(any("missing from base" in line for line in failures), failures)


class CardTextTests(unittest.TestCase):
    def test_every_heading_is_required(self):
        text = make_card()
        failures = check_cards.check_card_text(CARD_ID, text, index_row())
        self.assertEqual(failures, [])

        broken = text.replace("## Evidence", "## Proof")
        failures = check_cards.check_card_text(CARD_ID, broken, index_row())
        self.assertIn(
            "card %s: missing heading: Evidence" % CARD_ID, failures
        )

    def test_template_placeholders_are_refused(self):
        text = make_card(title="<title>")
        failures = check_cards.check_card_text(CARD_ID, text, index_row())
        self.assertTrue(any("<title>" in line for line in failures), failures)

        text = make_card(date="YYYY-MM-DD")
        failures = check_cards.check_card_text(CARD_ID, text, index_row())
        self.assertTrue(any("YYYY" in line for line in failures), failures)

    def test_numbers_in_evidence_must_appear_in_the_paper(self):
        text = make_card(evidence="We use 12 datasets and reach 99% accuracy.")
        failures = check_cards.check_card_text(CARD_ID, text, index_row())
        self.assertEqual(
            failures,
            ["card %s: number not in abstract or title: 99%%" % CARD_ID],
        )

    def test_single_character_numbers_are_ignored(self):
        text = make_card(evidence="We use 5 models.")
        failures = check_cards.check_card_text(CARD_ID, text, index_row())
        self.assertEqual(failures, [])

    def test_numbers_can_match_the_title(self):
        text = make_card(evidence="The 12 datasets are made up.")
        failures = check_cards.check_card_text(CARD_ID, text, index_row())
        self.assertEqual(failures, [])


class DbAndTestsTests(unittest.TestCase):
    def test_library_db_is_refused(self):
        self.assertEqual(
            check_cards.check_library_db({check_cards.DB_PATH}, False),
            ["library.db is committed"],
        )
        self.assertEqual(
            check_cards.check_library_db(set(), True),
            ["library.db is committed"],
        )
        self.assertEqual(check_cards.check_library_db(set(), False), [])

    def test_full_check_uses_the_test_runner(self):
        changes = check_cards.parse_name_status(
            "A\t%s%s.md\nM\t%s\n"
            % (check_cards.CARDS_PREFIX, CARD_ID, STATUS_PATH)
        )
        failures = check_cards.check_all(
            changes,
            base_status(),
            branch_status(),
            [index_row()],
            {CARD_ID: make_card()},
            False,
            test_runner=lambda: [],
        )
        self.assertEqual(failures, [])

        failures = check_cards.check_all(
            changes,
            base_status(),
            branch_status(),
            [index_row()],
            {CARD_ID: make_card()},
            False,
            test_runner=lambda: ["tests failed"],
        )
        self.assertEqual(failures, ["tests failed"])

    def test_full_check_reports_every_failure(self):
        changes = check_cards.parse_name_status(
            "A\t%s%s.md\nM\t%s\n"
            % (check_cards.CARDS_PREFIX, OTHER_ID, STATUS_PATH)
        )
        failures = check_cards.check_all(
            changes,
            base_status(),
            branch_status(),
            [index_row()],
            {OTHER_ID: make_card(OTHER_ID, title="<title>")},
            True,
            test_runner=lambda: [],
        )
        self.assertTrue(any("not in index" in line for line in failures), failures)
        self.assertTrue(any("placeholder" in line for line in failures), failures)
        self.assertTrue(any("library.db" in line for line in failures), failures)


class LibraryTestOutputTests(unittest.TestCase):
    """The test runner must show the unittest output when the tests fail."""

    PASSING_TEST = (
        "import unittest\n"
        "\n"
        "\n"
        "class SampleTests(unittest.TestCase):\n"
        "    def test_ok(self):\n"
        "        self.assertTrue(True)\n"
    )

    FAILING_TEST = (
        "import sys\n"
        "import unittest\n"
        "\n"
        "\n"
        "class SampleTests(unittest.TestCase):\n"
        "    def test_bad(self):\n"
        "        for number in range(40):\n"
        "            sys.stderr.write('noise %d\\n' % number)\n"
        "        self.fail('made up failure')\n"
    )

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        tests_dir = self.root / "research" / "library" / "tests"
        tests_dir.mkdir(parents=True)
        self.test_file = tests_dir / "test_sample.py"

    def tearDown(self):
        self._tmp.cleanup()

    def write_test(self, body):
        self.test_file.write_text(body, encoding="utf-8")

    def test_passing_tests_report_nothing(self):
        self.write_test(self.PASSING_TEST)
        self.assertEqual(check_cards.run_library_tests(self.root), [])

    def test_failure_reports_the_last_output_lines(self):
        self.write_test(self.FAILING_TEST)
        failures = check_cards.run_library_tests(self.root)
        self.assertEqual(failures[0], "research/library tests failed (exit 1)")
        self.assertEqual(len(failures), 16)
        self.assertEqual(failures[-1], "FAILED (failures=1)")
        self.assertTrue(
            any("FAIL: test_bad" in line for line in failures), failures
        )
        self.assertTrue(
            any("made up failure" in line for line in failures), failures
        )


if __name__ == "__main__":
    unittest.main()
