"""Tests for the harvest pull request check. Offline, and no network."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HARVEST_DIR = Path(__file__).resolve().parents[1]
if str(HARVEST_DIR) not in sys.path:
    sys.path.insert(0, str(HARVEST_DIR))

import check_harvest  # noqa: E402

INDEX_HEADER = [
    "arxiv_id",
    "date",
    "title",
    "first_author",
    "categories",
    "topics",
    "link",
    "github_links",
    "abstract",
]
STATUS_HEADER = ["arxiv_id", "tier", "reason", "updated"]

BASE_INDEX = [INDEX_HEADER] + [
    ["2612.00001", "2026-12-01", "An older paper", "Ada Lovelace", "cs.CL", "1",
     "https://arxiv.org/abs/2612.00001", "", "We study the lost in the middle."],
]
NEW_INDEX_ROW = [
    "2612.02448",
    "2026-12-05",
    "Lost in the Middle",
    "Grace Hopper",
    "cs.CL",
    "1",
    "https://arxiv.org/abs/2612.02448",
    "",
    "We study the lost in the middle problem.",
]
BASE_STATUS = [STATUS_HEADER] + [["2612.00001", "unread", "", "2026-12-02"]]
NEW_STATUS_ROW = ["2612.02448", "unread", "", "2026-12-06"]


def index_text(rows):
    return "\n".join(",".join(row) for row in rows) + "\n"


def status_text(rows):
    return "\n".join(",".join(row) for row in rows) + "\n"


class ChangeTest(unittest.TestCase):
    def test_the_three_library_files_may_change(self):
        failures, _paths = check_harvest.check_changes(
            [
                {"status": "M", "old": "research/arxiv/2026/index.csv",
                 "new": "research/arxiv/2026/index.csv"},
                {"status": "M", "old": "research/library/status.csv",
                 "new": "research/library/status.csv"},
                {"status": "A", "old": None,
                 "new": "research/arxiv/2026/seen_ids.txt"},
            ]
        )
        self.assertEqual(failures, [])

    def test_another_file_may_not_change(self):
        failures, _paths = check_harvest.check_changes(
            [
                {"status": "M", "old": "phone/phone_runner.py",
                 "new": "phone/phone_runner.py"},
            ]
        )
        self.assertEqual(len(failures), 1)
        self.assertIn("phone/phone_runner.py", failures[0])

    def test_a_deleted_file_is_refused(self):
        failures, _paths = check_harvest.check_changes(
            [{"status": "D", "old": "research/arxiv/2026/seen_ids.txt", "new": None}]
        )
        self.assertEqual(len(failures), 1)
        self.assertIn("deleted", failures[0])


class IndexTest(unittest.TestCase):
    def test_a_good_row_passes(self):
        failures, new_ids = check_harvest.check_index(
            BASE_INDEX, BASE_INDEX + [NEW_INDEX_ROW]
        )
        self.assertEqual(failures, [])
        self.assertEqual(new_ids, ["2612.02448"])

    def test_an_edited_row_is_refused(self):
        changed = list(BASE_INDEX[1])
        changed[2] = "A different title"
        failures, _new_ids = check_harvest.check_index(
            BASE_INDEX, [BASE_INDEX[0], changed, NEW_INDEX_ROW]
        )
        self.assertTrue(any("was changed" in line for line in failures))

    def test_a_removed_row_is_refused(self):
        failures, _new_ids = check_harvest.check_index(BASE_INDEX, BASE_INDEX[:1])
        self.assertTrue(any("removed" in line for line in failures))

    def test_a_changed_header_is_refused(self):
        header = list(INDEX_HEADER)
        header[0] = "id"
        failures, _new_ids = check_harvest.check_index(
            BASE_INDEX, [header] + BASE_INDEX[1:] + [NEW_INDEX_ROW]
        )
        self.assertTrue(any("header" in line for line in failures))

    def test_an_id_that_is_already_in_the_library_is_refused(self):
        failures, _new_ids = check_harvest.check_index(
            BASE_INDEX, BASE_INDEX + [list(NEW_INDEX_ROW)]
        )
        self.assertEqual(failures, [])

    def test_a_repeated_new_id_is_refused(self):
        failures, _new_ids = check_harvest.check_index(
            BASE_INDEX, BASE_INDEX + [NEW_INDEX_ROW, list(NEW_INDEX_ROW)]
        )
        self.assertTrue(any("twice" in line for line in failures))

    def test_an_id_that_is_not_an_arxiv_id_is_refused(self):
        row = list(NEW_INDEX_ROW)
        row[0] = "doi:10.1234/paper"
        failures, _new_ids = check_harvest.check_index(
            BASE_INDEX, BASE_INDEX + [row]
        )
        self.assertTrue(any("arXiv ID" in line for line in failures))

    def test_a_bad_date_is_refused(self):
        row = list(NEW_INDEX_ROW)
        row[1] = "last tuesday"
        failures, _new_ids = check_harvest.check_index(
            BASE_INDEX, BASE_INDEX + [row]
        )
        self.assertTrue(any("date" in line for line in failures))

    def test_a_topic_outside_the_library_is_refused(self):
        row = list(NEW_INDEX_ROW)
        row[5] = "10"
        failures, _new_ids = check_harvest.check_index(
            BASE_INDEX, BASE_INDEX + [row]
        )
        self.assertTrue(any("topic" in line for line in failures))

    def test_topics_eight_and_nine_are_allowed(self):
        row = list(NEW_INDEX_ROW)
        row[5] = "8;9"
        failures, _new_ids = check_harvest.check_index(
            BASE_INDEX, BASE_INDEX + [row]
        )
        self.assertEqual(failures, [])

    def test_a_row_with_the_wrong_number_of_columns_is_refused(self):
        failures, _new_ids = check_harvest.check_index(
            BASE_INDEX, BASE_INDEX + [NEW_INDEX_ROW[:5]]
        )
        self.assertTrue(any("columns" in line for line in failures))

    def test_a_row_without_a_title_is_refused(self):
        row = list(NEW_INDEX_ROW)
        row[2] = ""
        failures, _new_ids = check_harvest.check_index(
            BASE_INDEX, BASE_INDEX + [row]
        )
        self.assertTrue(any("title" in line for line in failures))


class StatusTest(unittest.TestCase):
    def test_a_good_row_passes(self):
        failures = check_harvest.check_status(
            BASE_STATUS, BASE_STATUS + [NEW_STATUS_ROW], ["2612.02448"]
        )
        self.assertEqual(failures, [])

    def test_a_row_that_is_not_unread_is_refused(self):
        row = list(NEW_STATUS_ROW)
        row[1] = "abstract"
        failures = check_harvest.check_status(
            BASE_STATUS, BASE_STATUS + [row], ["2612.02448"]
        )
        self.assertTrue(any("unread" in line for line in failures))

    def test_a_changed_old_row_is_refused(self):
        changed = list(BASE_STATUS[1])
        changed[1] = "abstract"
        failures = check_harvest.check_status(
            BASE_STATUS, [BASE_STATUS[0], changed, NEW_STATUS_ROW], ["2612.02448"]
        )
        self.assertTrue(any("was changed" in line for line in failures))

    def test_a_row_for_another_paper_is_refused(self):
        row = list(NEW_STATUS_ROW)
        row[0] = "2612.09999"
        failures = check_harvest.check_status(
            BASE_STATUS, BASE_STATUS + [row], ["2612.02448"]
        )
        self.assertTrue(any("index" in line for line in failures))

    def test_a_missing_row_is_refused(self):
        failures = check_harvest.check_status(BASE_STATUS, BASE_STATUS, ["2612.02448"])
        self.assertTrue(any("missing" in line for line in failures))


class LedgerTest(unittest.TestCase):
    def test_new_lines_are_allowed(self):
        base = "arxiv:2612.00001\n"
        branch = base + "arxiv:2612.02448 doi:10.48550/arxiv.2612.02448 title:abc\n"
        failures = check_harvest.check_ledger(base, branch)
        self.assertEqual(failures, [])

    def test_a_changed_old_line_is_refused(self):
        base = "arxiv:2612.00001\n"
        branch = "arxiv:2612.00002\n"
        failures = check_harvest.check_ledger(base, branch)
        self.assertTrue(any("changed" in line for line in failures))

    def test_a_removed_line_is_refused(self):
        failures = check_harvest.check_ledger("arxiv:2612.00001\n", "")
        self.assertTrue(any("removed" in line for line in failures))

    def test_a_malformed_line_is_refused(self):
        failures = check_harvest.check_ledger("", "not a ledger line\n")
        self.assertTrue(any("ledger line" in line for line in failures))

    def test_a_repeated_key_is_refused(self):
        failures = check_harvest.check_ledger("", "arxiv:2612.02448\narxiv:2612.02448\n")
        self.assertTrue(any("twice" in line for line in failures))


class GitEndToEndTest(unittest.TestCase):
    """The check runs on a real checkout, like the phone runner runs it."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.git("init", "-q", "-b", "main")
        self.write(
            "research/arxiv/2026/index.csv", index_text(BASE_INDEX)
        )
        self.write("research/library/status.csv", status_text(BASE_STATUS))
        self.write("research/arxiv/2026/seen_ids.txt", "arxiv:2612.00001\n")
        self.git("add", "-A")
        self.commit("base")

    def tearDown(self):
        self.temp.cleanup()

    def git(self, *args):
        return subprocess.run(
            ["git"] + list(args),
            cwd=str(self.root),
            capture_output=True,
            text=True,
            check=False,
        )

    def commit(self, message):
        self.git(
            "-c", "user.name=Test", "-c", "user.email=test@example.test",
            "commit", "-qm", message,
        )

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def check(self):
        return subprocess.run(
            [
                sys.executable,
                str(HARVEST_DIR / "check_harvest.py"),
                "--base",
                "main",
                "--branch",
                "HEAD",
                "--repo-root",
                str(self.root),
            ],
            cwd=str(self.root),
            capture_output=True,
            text=True,
            check=False,
        )

    def test_a_good_harvest_branch_passes(self):
        self.git("checkout", "-qb", "harvest/2026-12-06")
        self.write(
            "research/arxiv/2026/index.csv", index_text(BASE_INDEX + [NEW_INDEX_ROW])
        )
        self.write(
            "research/library/status.csv", status_text(BASE_STATUS + [NEW_STATUS_ROW])
        )
        self.write(
            "research/arxiv/2026/seen_ids.txt",
            "arxiv:2612.00001\narxiv:2612.02448 title:abc\n",
        )
        self.git("add", "-A")
        self.commit("harvest")
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Harvest check passed", result.stdout)

    def test_a_branch_that_changes_something_else_fails(self):
        self.git("checkout", "-qb", "harvest/2026-12-06")
        self.write("phone/harvest/notes.md", "hello\n")
        self.git("add", "-A")
        self.commit("notes")
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("phone/harvest/notes.md", result.stdout)

    def test_a_branch_that_edits_an_old_row_fails(self):
        self.git("checkout", "-qb", "harvest/2026-12-06")
        rows = list(BASE_INDEX)
        rows[1] = list(rows[1])
        rows[1][2] = "An edited title"
        self.write("research/arxiv/2026/index.csv", index_text(rows))
        self.git("add", "-A")
        self.commit("edit")
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("was changed", result.stdout)

    def test_a_non_harvest_branch_has_nothing_to_check(self):
        self.git("checkout", "-qb", "opencode/issue385")
        self.write("phone/harvest/notes.md", "hello\n")
        self.git("add", "-A")
        self.commit("code change")
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Not a harvest branch", result.stdout)


if __name__ == "__main__":
    unittest.main()
