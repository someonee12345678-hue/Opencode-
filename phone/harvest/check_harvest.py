#!/usr/bin/env python3
"""Check that a harvest pull request only adds papers to the library.

Usage:
    python3 phone/harvest/check_harvest.py [--base origin/main]
        [--branch HEAD] [--repo-root PATH]

The base ref defaults to ``origin/main`` and the branch defaults to the
checked-out ``HEAD``. The command prints one line per problem and exits 0
only when every check passes. It uses the standard library only.

The checks are:
1. The only changed files are ``research/arxiv/2026/index.csv``,
   ``research/library/status.csv`` and ``research/arxiv/2026/seen_ids.txt``.
   Nothing is deleted.
2. ``index.csv`` keeps its header and every row it already had. The new rows
   are appended at the end, have the right number of columns, carry a new
   arXiv ID, a real date, a title, a link and topics from the library's list.
3. ``status.csv`` keeps its header and every row it already had. The new rows
   are appended at the end, are at tier ``unread`` and name exactly the papers
   that ``index.csv`` gained.
4. ``seen_ids.txt`` only grows: every old line is still there, in the same
   order, and the new lines are well formed. No key is written twice.
5. ``library.db`` is not committed.
6. The harvest tests pass, when the checkout has them.
"""

import argparse
import csv
import io
import json
import re
import subprocess
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parents[1]

INDEX_CSV = "research/arxiv/2026/index.csv"
STATUS_CSV = "research/library/status.csv"
LEDGER_CSV = "research/arxiv/2026/seen_ids.txt"
DB_PATH = "research/library/library.db"
TESTS_DIR = "phone/harvest/tests"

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
ALLOWED_PATHS = (INDEX_CSV, STATUS_CSV, LEDGER_CSV)

ARXIV_ID_RE = re.compile(r"\d{4}\.\d{4,5}")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
LEDGER_LINE_RE = re.compile(r"^[a-z]+:\S+(?: [a-z]+:\S+)*$")
def _topic_count():
    """The number of questions in the library's search list.

    The list is research/keywords/keywords_v2.json; when it cannot be
    read from this checkout, fall back to its known size, 30.
    """
    path = (Path(__file__).resolve().parents[2]
            / "research" / "keywords" / "keywords_v2.json")
    try:
        with open(path, encoding="utf-8") as f:
            return len(json.load(f)["questions"])
    except Exception:
        return 30


TOPIC_COUNT = _topic_count()


def git(args, cwd):
    """Run one git command and return the completed process."""
    return subprocess.run(
        ["git"] + list(args),
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )


def parse_name_status(text):
    """Turn ``git diff --name-status`` output into structured changes."""
    changes = []
    for line in (text or "").splitlines():
        parts = line.split("\t")
        if not parts or not parts[0].strip():
            continue
        status = parts[0].strip()
        letter = status[0].upper()
        if letter in {"R", "C"} and len(parts) >= 3:
            changes.append({"status": status, "old": parts[1], "new": parts[2]})
        elif letter == "D" and len(parts) >= 2:
            changes.append({"status": status, "old": parts[1], "new": None})
        elif letter == "A" and len(parts) >= 2:
            changes.append({"status": status, "old": None, "new": parts[1]})
        elif len(parts) >= 2:
            changes.append({"status": status, "old": parts[1], "new": parts[1]})
    return changes


def check_changes(changes):
    """Return (failures, changed paths) for the diff."""
    failures = []
    paths = set()
    for change in changes:
        status = str(change.get("status") or "")
        letter = status[:1].upper()
        old = change.get("old")
        new = change.get("new")
        path = new or old or ""
        if old:
            paths.add(old)
        if new:
            paths.add(new)
        if letter == "D":
            failures.append("file deleted: %s" % (path or "(unknown)"))
            continue
        if letter in {"R", "C"}:
            failures.append("file renamed or copied: %s -> %s" % (old or "", new or ""))
            continue
        if path not in ALLOWED_PATHS:
            failures.append("unexpected changed file: %s" % path)
    return failures, paths


def parse_rows(text):
    """Parse a CSV string into rows as lists, the header first."""
    reader = csv.reader(io.StringIO(text or ""))
    return [list(row) for row in reader]


def _header_problem(name, base_rows, branch_rows):
    base_header = base_rows[0] if base_rows else []
    branch_header = branch_rows[0] if branch_rows else []
    if base_header != branch_header:
        return "%s: the header changed" % name
    return None


def check_index(base_rows, branch_rows):
    """Return (failures, new arXiv IDs) for the index file."""
    failures = []
    new_ids = []
    if not base_rows:
        return ["index.csv: the file is missing on the base branch"], []
    problem = _header_problem("index.csv", base_rows, branch_rows)
    if problem:
        return [problem], []
    if branch_rows[0] != INDEX_HEADER:
        failures.append("index.csv: the header is not the library's header")
    base_data = base_rows[1:]
    branch_data = branch_rows[1:]
    if len(branch_data) < len(base_data):
        failures.append("index.csv: rows were removed")
        return failures, []
    for number, (base, branch) in enumerate(zip(base_data, branch_data), 2):
        if base != branch:
            failures.append("index.csv: row %d was changed" % number)
            break
    base_ids = {row[0] for row in base_data if row}
    seen = set()
    for number, row in enumerate(branch_data[len(base_data):], len(base_data) + 2):
        if len(row) != len(INDEX_HEADER):
            failures.append(
                "index.csv: new row %d has %d columns, not %d"
                % (number, len(row), len(INDEX_HEADER))
            )
            continue
        arxiv_id = row[0].strip()
        if not ARXIV_ID_RE.fullmatch(arxiv_id):
            failures.append("index.csv: new row %d has no arXiv ID: %s" % (number, arxiv_id))
            continue
        if arxiv_id in base_ids:
            failures.append("index.csv: %s is already in the library" % arxiv_id)
            continue
        if arxiv_id in seen:
            failures.append("index.csv: %s is written twice" % arxiv_id)
            continue
        seen.add(arxiv_id)
        if not DATE_RE.fullmatch(row[1].strip()):
            failures.append("index.csv: %s has no date: %s" % (arxiv_id, row[1]))
        if not row[2].strip():
            failures.append("index.csv: %s has no title" % arxiv_id)
        if not row[6].strip():
            failures.append("index.csv: %s has no link" % arxiv_id)
        for topic in row[5].replace(",", ";").split(";"):
            topic = topic.strip()
            if not topic:
                continue
            if not topic.isdigit() or not 1 <= int(topic) <= TOPIC_COUNT:
                failures.append(
                    "index.csv: %s has a topic outside the library's topics: %s"
                    % (arxiv_id, topic)
                )
        new_ids.append(arxiv_id)
    return failures, new_ids


def check_status(base_rows, branch_rows, new_ids):
    """Return failures for the status file."""
    failures = []
    if not base_rows:
        return ["status.csv: the file is missing on the base branch"]
    problem = _header_problem("status.csv", base_rows, branch_rows)
    if problem:
        return [problem]
    if branch_rows[0] != STATUS_HEADER:
        failures.append("status.csv: the header is not the library's header")
    base_data = base_rows[1:]
    branch_data = branch_rows[1:]
    if len(branch_data) < len(base_data):
        failures.append("status.csv: rows were removed")
        return failures
    for number, (base, branch) in enumerate(zip(base_data, branch_data), 2):
        if base != branch:
            failures.append("status.csv: row %d was changed" % number)
            break
    base_ids = {row[0] for row in base_data if row}
    added = []
    for number, row in enumerate(branch_data[len(base_data):], len(base_data) + 2):
        if len(row) != len(STATUS_HEADER):
            failures.append(
                "status.csv: new row %d has %d columns, not %d"
                % (number, len(row), len(STATUS_HEADER))
            )
            continue
        arxiv_id = row[0].strip()
        if arxiv_id in base_ids:
            failures.append("status.csv: %s is already in the library" % arxiv_id)
            continue
        if row[1].strip() != "unread":
            failures.append(
                "status.csv: %s is at tier %s, not unread" % (arxiv_id, row[1].strip())
            )
        if not DATE_RE.fullmatch(row[3].strip()):
            failures.append("status.csv: %s has no date: %s" % (arxiv_id, row[3]))
        added.append(arxiv_id)
    for arxiv_id in new_ids:
        if arxiv_id not in added:
            failures.append("status.csv: missing a row for the new paper %s" % arxiv_id)
    for arxiv_id in added:
        if arxiv_id not in new_ids:
            failures.append(
                "status.csv: %s is not in the index rows this pull request added" % arxiv_id
            )
    return failures


def check_ledger(base_text, branch_text):
    """Return failures for the seen ledger."""
    failures = []
    base_lines = (base_text or "").splitlines()
    branch_lines = (branch_text or "").splitlines()
    if len(branch_lines) < len(base_lines):
        failures.append("seen ledger: lines were removed")
        return failures
    for number, (base, branch) in enumerate(zip(base_lines, branch_lines), 1):
        if base != branch:
            failures.append("seen ledger: line %d was changed" % number)
            break
    keys = {}
    for number, line in enumerate(branch_lines, 1):
        if not line.strip():
            failures.append("seen ledger: line %d is empty" % number)
            continue
        if not LEDGER_LINE_RE.match(line.strip()):
            failures.append("seen ledger: line %d is not a ledger line: %s" % (number, line))
            continue
        for key in line.split():
            if key in keys:
                failures.append(
                    "seen ledger: %s is written twice (lines %d and %d)"
                    % (key, keys[key], number)
                )
            else:
                keys[key] = number
    return failures


def run_harvest_tests(repo_root):
    """Run the harvest tests and return one failure line on error."""
    if not (Path(repo_root) / TESTS_DIR).is_dir():
        return []
    result = subprocess.run(
        ["python3", "-m", "unittest", "discover", "-s", TESTS_DIR],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        return []
    failures = ["harvest tests failed (exit %d)" % result.returncode]
    output = (result.stdout or "") + (result.stderr or "")
    failures.extend(output.splitlines()[-15:])
    return failures


def check_all(
    changes,
    base_index_text,
    branch_index_text,
    base_status_text,
    branch_status_text,
    base_ledger_text,
    branch_ledger_text,
    db_committed,
    test_runner=None,
):
    """Run every check on already-loaded data and return failure lines."""
    failures, changed_paths = check_changes(changes)
    base_index = parse_rows(base_index_text)
    branch_index = parse_rows(branch_index_text)
    base_status = parse_rows(base_status_text)
    branch_status = parse_rows(branch_status_text)
    index_failures, new_ids = check_index(base_index, branch_index)
    failures.extend(index_failures)
    failures.extend(check_status(base_status, branch_status, new_ids))
    failures.extend(check_ledger(base_ledger_text, branch_ledger_text))
    if db_committed or DB_PATH in changed_paths:
        failures.append("library.db is committed")
    if test_runner is not None:
        failures.extend(test_runner())
    return failures


def _show(cwd, spec):
    result = git(["show", spec], cwd)
    return result.stdout if result.returncode == 0 else ""


def is_harvest_branch(root, ref="HEAD"):
    """Return True when ``ref`` is a harvest branch.

    The phone runner only calls this check for ``harvest/`` pull requests. On
    any other branch there are no harvest rows to validate, so the check has
    nothing to reject. A detached HEAD (as a review checkout leaves it) is not
    a harvest branch either.
    """
    result = git(["rev-parse", "--abbrev-ref", ref], root)
    if result.returncode != 0:
        return False
    name = result.stdout.strip()
    return name.startswith("harvest/") or name.startswith("origin/harvest/")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "base_ref", nargs="?", default=None, help="base ref (origin/main)"
    )
    parser.add_argument(
        "branch_ref", nargs="?", default=None, help="branch to check (HEAD)"
    )
    parser.add_argument("--base", dest="base_option", default=None, help="base ref")
    parser.add_argument(
        "--branch", dest="branch_option", default=None, help="branch to check"
    )
    parser.add_argument(
        "--repo-root", default=str(REPO_ROOT), help="repository checkout"
    )
    args = parser.parse_args(argv)
    base = args.base_option or args.base_ref or "origin/main"
    branch = args.branch_option or args.branch_ref or "HEAD"
    root = Path(args.repo_root)

    if not is_harvest_branch(root, branch):
        print("Not a harvest branch; nothing to check.")
        return 0

    diff = git(
        ["diff", "--name-status", "--find-renames", "%s...%s" % (base, branch)],
        root,
    )
    if diff.returncode != 0:
        first = (diff.stderr or diff.stdout or "git diff failed").strip().splitlines()
        print(first[0] if first else "git diff failed")
        return 1
    changes = parse_name_status(diff.stdout)

    base_index = _show(root, "%s:%s" % (base, INDEX_CSV))
    branch_index = _show(root, "%s:%s" % (branch, INDEX_CSV))
    base_status = _show(root, "%s:%s" % (base, STATUS_CSV))
    branch_status = _show(root, "%s:%s" % (branch, STATUS_CSV))
    base_ledger = _show(root, "%s:%s" % (base, LEDGER_CSV))
    branch_ledger = _show(root, "%s:%s" % (branch, LEDGER_CSV))

    db = git(["cat-file", "-e", "%s:%s" % (branch, DB_PATH)], root)
    failures = check_all(
        changes,
        base_index,
        branch_index,
        base_status,
        branch_status,
        base_ledger,
        branch_ledger,
        db.returncode == 0,
        test_runner=lambda: run_harvest_tests(root),
    )

    for line in failures:
        print(line)
    if failures:
        return 1
    print("Harvest check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
