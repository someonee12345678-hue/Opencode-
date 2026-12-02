#!/usr/bin/env python3
"""Update one paper's row in status.csv safely.

Usage:
    python3 research/library/tools/mark.py ID TIER REASON

TIER is one of: unread, abstract, deep, skip.
Writes through a temporary file and an atomic rename.
Standard library only.
"""

import argparse
import sys
from pathlib import Path

import common


def update_status(status_csv, arxiv_id, tier, reason, updated=None):
    """Update one row and return the changed row. Raises on bad input."""
    if tier not in common.TIERS:
        raise ValueError("tier must be one of: %s" % ", ".join(common.TIERS))
    status = common.load_status(status_csv)
    if arxiv_id not in status:
        raise KeyError("arxiv_id not found in status.csv: %s" % arxiv_id)
    row = dict(status[arxiv_id])
    row["tier"] = tier
    row["reason"] = reason
    row["updated"] = updated or common.today()
    status[arxiv_id] = row
    common.write_status_atomic(status_csv, status)
    return row


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arxiv_id")
    parser.add_argument("tier", choices=common.TIERS)
    parser.add_argument("reason", nargs="+", help="why this tier was chosen")
    args = parser.parse_args(argv)

    reason = " ".join(args.reason).strip()
    if not reason:
        parser.error("reason must not be empty")

    try:
        row = update_status(common.STATUS_CSV, args.arxiv_id, args.tier, reason)
    except KeyError as exc:
        sys.stderr.write("%s\n" % exc)
        return 1
    except ValueError as exc:
        sys.stderr.write("%s\n" % exc)
        return 1

    print("%s -> %s (%s) on %s"
          % (row["arxiv_id"], row["tier"], row["reason"], row["updated"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
