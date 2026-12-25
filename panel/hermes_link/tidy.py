"""Nightly tidy (3 AM, no model calls): unload finished work from Hermes's working memory.

- A job card whose boxes are all ticked moves to ~/hermes-jobs/cards/done/, cut down to its
  title, its ticks and their one-line results. Its long part files go into a .tar.gz.
- Answer folders of shared jobs that finished more than 14 days ago are packed into
  ~/hermes-archive/jobs/<job>.tar.gz, so they can still be searched or read back.
- Per-run usage files older than 62 days are deleted (the monthly view only needs ~2 months).
Prints nothing unless something went wrong.
"""

import os
import re
import shutil
import sys
import tarfile
import time
from pathlib import Path

from panel.hermes_link import common

KEEP_DAYS = 14
USAGE_DAYS = 62
BOX = re.compile(r"^\s*-\s*\[( |x|X)\]", re.M)


def archive_dir():
    path = common.HOME / "hermes-archive" / "jobs"
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def pack(folder, target):
    with tarfile.open(target, "w:gz") as tar:
        tar.add(folder, arcname=folder.name)
    os.chmod(target, 0o600)
    shutil.rmtree(folder)


def compact_card(text):
    keep = [l for l in text.splitlines() if l.startswith("# ") or BOX.match(l)]
    return "\n".join(keep) + "\n"


def tidy_cards(now=None):
    cards = common.jobs_dir() / "cards"
    done = cards / "done"
    moved = []
    if not cards.is_dir():
        return moved
    for card in sorted(cards.glob("*.md")):
        text = card.read_text(encoding="utf-8", errors="replace")
        boxes = BOX.findall(text)
        if not boxes or any(b == " " for b in boxes):
            continue
        done.mkdir(mode=0o700, parents=True, exist_ok=True)
        common.write_private(done / card.name, compact_card(text))
        parts = cards / card.stem
        if parts.is_dir():
            pack(parts, done / (card.stem + ".tar.gz"))
        card.unlink()
        moved.append(card.stem)
    return moved


def tidy_jobs(store, now=None):
    now = now or time.time()
    packed = []
    for record in store.list():
        if record["status"] != "done" or now - record["updated"] < KEEP_DAYS * 86400:
            continue
        folder = common.jobs_dir() / re.sub(r"[^A-Za-z0-9_.-]", "_", record["job"]["id"])
        if folder.is_dir():
            pack(folder, archive_dir() / (folder.name + ".tar.gz"))
            packed.append(folder.name)
    return packed


def tidy_usage(now=None):
    now = now or time.time()
    removed = 0
    folder = common.jobs_dir() / ".usage"
    for path in folder.glob("*.json") if folder.is_dir() else []:
        if now - path.stat().st_mtime > USAGE_DAYS * 86400:
            path.unlink()
            removed += 1
    return removed


def main(argv=None):
    try:
        tidy_cards()
        tidy_jobs(common.open_store())
        tidy_usage()
    except Exception as exc:
        print("Hermes nightly tidy failed: %s" % str(exc)[:200])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
