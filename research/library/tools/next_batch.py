#!/usr/bin/env python3
"""Print the next papers to work on.

Usage:
    python3 research/library/tools/next_batch.py N [--tier abstract|deep]

abstract tier: unread papers, topic 1 first, then topics 8 and 9, then by
keyword score.
deep tier: papers whose cards contain "deep-read candidate".

Standard library only.
"""

import argparse
import sys
from pathlib import Path

import common


def _topic_rank(topics):
    """Order topic 1 first, then the software factory and offline brain."""
    if 1 in topics:
        return 0
    if 8 in topics or 9 in topics:
        return 1
    return 2


def _sort_key(row):
    return (_topic_rank(row["topics"]),
            -common.keyword_score(row),
            row.get("date", ""),
            row.get("arxiv_id", ""))


def _is_deep_candidate(text):
    for line in text.lower().splitlines():
        if ("deep-read candidate" in line
                and "not a deep-read candidate" not in line):
            return True
    return False


def select(rows, status, cards_dir, n, tier="abstract"):
    """Return the next n index rows for the requested tier (no printing)."""
    by_id = {row["arxiv_id"]: row for row in rows}
    if tier == "abstract":
        picked = []
        for row in rows:
            entry = status.get(row["arxiv_id"], {})
            if entry.get("tier", "unread") == "unread":
                picked.append(row)
        picked.sort(key=_sort_key)
        return picked[:n]

    if tier == "deep":
        picked = []
        cards_dir = Path(cards_dir)
        if not cards_dir.exists():
            return []
        for card in sorted(cards_dir.glob("*.md")):
            try:
                text = card.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if not _is_deep_candidate(text):
                continue
            arxiv_id = card.stem
            entry = status.get(arxiv_id, {})
            if entry.get("tier") in ("deep", "skip"):
                continue
            row = by_id.get(arxiv_id)
            if row is not None:
                picked.append(row)
        picked.sort(key=lambda row: (-common.keyword_score(row),
                                     row.get("date", ""),
                                     row.get("arxiv_id", "")))
        return picked[:n]

    raise ValueError("unknown tier: %s" % tier)


def print_batch(rows, out=None):
    out = out or sys.stdout
    for index, row in enumerate(rows):
        if index:
            out.write("\n")
        out.write("%s\n" % row.get("arxiv_id", ""))
        out.write("%s\n" % row.get("title", ""))
        out.write("%s\n" % row.get("abstract", ""))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("n", type=int, help="how many papers to print")
    parser.add_argument("--tier", choices=("abstract", "deep"),
                        default="abstract")
    args = parser.parse_args(argv)

    if args.n < 1:
        parser.error("N must be a positive integer")

    rows = common.load_index()
    status = common.load_status()
    picked = select(rows, status, common.CARDS_DIR, args.n, args.tier)
    if not picked:
        sys.stderr.write("No %s-tier papers to work on.\n" % args.tier)
        return 0
    print_batch(picked)
    return 0


if __name__ == "__main__":
    sys.exit(main())
