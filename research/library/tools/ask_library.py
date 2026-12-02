#!/usr/bin/env python3
"""Ask the research library a question.

Usage:
    python3 research/library/tools/ask_library.py "question" [--k 8]

Rebuilds research/library/library.db if it is out of date, then prints the top
matches: title, arXiv link, card path (if any), and a two-line snippet.

Standard library only.
"""

import argparse
import sys

import build_index
import common


def ask(db_path, question, k=8, ensure=True, force_plain=False,
        index_csv=None, cards_dir=None):
    if ensure:
        build_index.ensure_index(
            db_path, index_csv or common.INDEX_CSV,
            cards_dir or common.CARDS_DIR, force_plain=force_plain)
    return build_index.search(db_path, question, k)


def format_results(results, out=None):
    out = out or sys.stdout
    for index, result in enumerate(results, 1):
        out.write("%d. %s\n" % (index, result["title"]))
        out.write("   %s\n" % result["link"])
        out.write("   card: %s\n" % (result["card_path"] or "-"))
        snippet = result["snippet"] or "(no snippet)"
        for line in snippet.splitlines():
            out.write("   %s\n" % line)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--k", type=int, default=8,
                        help="number of matches to print (default 8)")
    parser.add_argument("--plain", action="store_true",
                        help="force the non-FTS5 fallback index")
    args = parser.parse_args(argv)

    if args.k < 1:
        parser.error("--k must be a positive integer")

    rebuilt = build_index.ensure_index(
        common.DB_PATH, common.INDEX_CSV, common.CARDS_DIR,
        force_plain=args.plain)
    if rebuilt:
        sys.stderr.write("Rebuilt %s\n" % common.DB_PATH)

    results = build_index.search(common.DB_PATH, args.question, args.k)
    if not results:
        sys.stderr.write("No matches.\n")
        return 0
    format_results(results)
    return 0


if __name__ == "__main__":
    sys.exit(main())
