#!/usr/bin/env python3
"""Check that a card-only pull request is safe to merge.

Usage:
    python3 research/library/tools/check_cards.py [--base origin/main]
        [--branch HEAD] [--repo-root PATH]

The base ref defaults to ``origin/main`` and the branch defaults to the
checked-out ``HEAD``. The command prints one line per problem and exits 0 only
when every check passes. It uses the standard library only.

The checks are:
1. Changed files are new cards under ``research/library/cards/`` plus
   ``research/library/status.csv``. Nothing else changes and nothing is deleted.
2. Every new card id is in ``research/arxiv/2026/index.csv``.
3. Status rows changed are exactly the new cards, each from ``unread`` to
   ``abstract``.
4. Every card has all template headings and no template placeholders.
5. Every quoted number of 2 or more characters in a card's Evidence section
   appears in that paper's abstract or title in the index.
6. ``library.db`` is not committed.
7. ``python3 -m unittest discover -s research/library/tests`` passes.
"""

import argparse
import csv
import io
import re
import subprocess
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parents[2]
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import verify_numbers  # noqa: E402

CARDS_PREFIX = "research/library/cards/"
STATUS_CSV = "research/library/status.csv"
INDEX_CSV = "research/arxiv/2026/index.csv"
DB_PATH = "research/library/library.db"
CARD_NAME_RE = re.compile(r"^research/library/cards/(\d{4}\.\d{4,5})\.md$")
CARD_FIELDS = (
    "Claim",
    "Evidence",
    "Limits",
    "Relevance to our work",
    "Techniques",
    "Code links",
    "Deep-read decision",
    "Written by",
)
PLACEHOLDERS = ("<title>", "YYYY", "ARXIV_ID")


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
    """Return (failures, new_card_ids, changed_paths) for the diff."""
    failures = []
    new_ids = set()
    changed_paths = set()
    for change in changes:
        status = str(change.get("status") or "")
        letter = status[:1].upper()
        old = change.get("old")
        new = change.get("new")
        if old:
            changed_paths.add(old)
        if new:
            changed_paths.add(new)

        if letter == "D":
            failures.append("file deleted: %s" % (old or new or "(unknown)"))
            continue
        if letter in {"R", "C"}:
            failures.append(
                "file renamed or copied: %s -> %s" % (old or "", new or "")
            )
            continue
        if letter not in {"A", "M"}:
            failures.append(
                "unexpected change %s: %s" % (status or "?", new or old or "")
            )
            continue

        path = new or old or ""
        if path == STATUS_CSV:
            continue

        match = CARD_NAME_RE.match(path)
        if not match:
            failures.append("unexpected changed file: %s" % path)
            continue
        if letter != "A":
            failures.append("card is not a new file: %s" % path)
            continue
        new_ids.add(match.group(1))
    return failures, new_ids, changed_paths


def parse_rows(text):
    """Parse a CSV string into (fieldnames, rows)."""
    reader = csv.DictReader(io.StringIO(text or ""))
    return list(reader.fieldnames or []), [dict(row) for row in reader]


def check_card_ids(new_ids, index_rows):
    """Return failures for new cards whose id is not in the index."""
    index_ids = {str(row.get("arxiv_id") or "").strip() for row in index_rows}
    failures = []
    for arxiv_id in sorted(new_ids):
        if arxiv_id not in index_ids:
            failures.append("card id not in index: %s" % arxiv_id)
    return failures


def check_status(base_text, branch_text, new_ids):
    """Return failures when status.csv changes are not exactly the new cards."""
    failures = []
    if not (base_text or "").strip():
        return ["status.csv is missing on the base branch"]
    if not (branch_text or "").strip():
        return ["status.csv is missing on the branch"]

    base_fields, base_rows = parse_rows(base_text)
    branch_fields, branch_rows = parse_rows(branch_text)
    if base_fields != branch_fields:
        failures.append("status.csv header changed")

    base = {str(row.get("arxiv_id") or ""): row for row in base_rows}
    branch = {str(row.get("arxiv_id") or ""): row for row in branch_rows}

    for arxiv_id in sorted(new_ids):
        if arxiv_id not in base:
            failures.append("status.csv: new card missing from base: %s" % arxiv_id)
            continue
        if arxiv_id not in branch:
            failures.append("status.csv: new card missing from branch: %s" % arxiv_id)
            continue
        if str(base[arxiv_id].get("tier") or "") != "unread":
            failures.append(
                "status.csv: %s was not unread on the base branch" % arxiv_id
            )
        if str(branch[arxiv_id].get("tier") or "") != "abstract":
            failures.append(
                "status.csv: %s did not become abstract" % arxiv_id
            )

    for arxiv_id in sorted(set(base) | set(branch)):
        if arxiv_id in new_ids:
            continue
        if base.get(arxiv_id) != branch.get(arxiv_id):
            failures.append(
                "status.csv: row changed without a new card: %s" % arxiv_id
            )
    return failures


def section_body(text, heading):
    """Return the body of one ``## heading`` section, or None."""
    pattern = re.compile(
        r"^##\s+" + re.escape(heading) + r"\s*$", re.IGNORECASE | re.MULTILINE
    )
    match = pattern.search(text or "")
    if not match:
        return None
    rest = (text or "")[match.end():]
    next_heading = re.search(r"^##\s+\S", rest, re.MULTILINE)
    return rest[: next_heading.start()] if next_heading else rest


def check_card_text(arxiv_id, text, index_row):
    """Return failures for headings, placeholders and Evidence numbers."""
    failures = []
    for heading in CARD_FIELDS:
        if section_body(text, heading) is None:
            failures.append("card %s: missing heading: %s" % (arxiv_id, heading))

    for placeholder in PLACEHOLDERS:
        if placeholder in (text or ""):
            failures.append(
                "card %s: template placeholder remains: %s"
                % (arxiv_id, placeholder)
            )

    evidence = section_body(text, "Evidence")
    if evidence is not None:
        paper_text = verify_numbers.normalize_text(
            "%s. %s"
            % (index_row.get("title") or "", index_row.get("abstract") or "")
        )
        for number in verify_numbers.extract_numbers(evidence):
            if len(number) < 2:
                continue
            if not verify_numbers.contains_number(number, paper_text):
                failures.append(
                    "card %s: number not in abstract or title: %s"
                    % (arxiv_id, number)
                )
    return failures


def check_library_db(changed_paths, db_committed):
    """Return a failure when library.db is committed or changed."""
    if db_committed or DB_PATH in changed_paths:
        return ["library.db is committed"]
    return []


def run_library_tests(repo_root):
    """Run the research library tests and return one failure line on error."""
    result = subprocess.run(
        [
            "python3",
            "-m",
            "unittest",
            "discover",
            "-s",
            "research/library/tests",
        ],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        return []
    failures = ["research/library tests failed (exit %d)" % result.returncode]
    output = (result.stdout or "") + (result.stderr or "")
    failures.extend(output.splitlines()[-15:])
    return failures


def check_all(
    changes,
    base_status_text,
    branch_status_text,
    index_rows,
    card_texts,
    db_committed,
    test_runner=None,
):
    """Run every check on already-loaded data and return failure lines."""
    failures, new_ids, changed_paths = check_changes(changes)
    index_by_id = {
        str(row.get("arxiv_id") or "").strip(): row for row in index_rows
    }
    failures.extend(check_card_ids(new_ids, index_rows))
    failures.extend(check_status(base_status_text, branch_status_text, new_ids))
    for arxiv_id in sorted(new_ids):
        text = card_texts.get(arxiv_id)
        if text is None:
            failures.append("card file missing: %s" % arxiv_id)
            continue
        failures.extend(
            check_card_text(arxiv_id, text, index_by_id.get(arxiv_id, {}))
        )
    failures.extend(check_library_db(changed_paths, db_committed))
    if test_runner is not None:
        failures.extend(test_runner())
    return failures


def _show(cwd, spec):
    result = git(["show", spec], cwd)
    return result.stdout if result.returncode == 0 else ""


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

    diff = git(
        ["diff", "--name-status", "--find-renames", "%s...%s" % (base, branch)],
        root,
    )
    if diff.returncode != 0:
        first = (diff.stderr or diff.stdout or "git diff failed").strip().splitlines()
        print(first[0] if first else "git diff failed")
        return 1
    changes = parse_name_status(diff.stdout)

    index_text = _show(root, "%s:%s" % (branch, INDEX_CSV))
    _fields, index_rows = parse_rows(index_text)
    base_status = _show(root, "%s:%s" % (base, STATUS_CSV))
    branch_status = _show(root, "%s:%s" % (branch, STATUS_CSV))

    _change_failures, new_ids, _changed_paths = check_changes(changes)
    card_texts = {
        arxiv_id: _show(
            root, "%s:%s%s.md" % (branch, CARDS_PREFIX, arxiv_id)
        )
        for arxiv_id in new_ids
    }
    for arxiv_id, text in list(card_texts.items()):
        if not text.strip():
            card_texts[arxiv_id] = None

    db = git(["cat-file", "-e", "%s:%s" % (branch, DB_PATH)], root)
    failures = check_all(
        changes,
        base_status,
        branch_status,
        index_rows,
        card_texts,
        db.returncode == 0,
        test_runner=lambda: run_library_tests(root),
    )

    for line in failures:
        print(line)
    if failures:
        return 1
    print("Card check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
