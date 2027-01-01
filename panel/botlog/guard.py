"""Repository hygiene guard: forbid staging or tracking botlog data in Opencode-."""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Iterable

_DATA_EXTENSIONS = (
    ".jsonl",
    ".sqlite",
    ".sqlite3",
    ".sqlite-wal",
    ".sqlite-shm",
    ".sqlite-journal",
    ".db",
    ".db-wal",
    ".db-shm",
    ".db-journal",
)


def is_forbidden_staged_path(path: str) -> bool:
    """Return True if ``path`` is a ``*.jsonl``, ``*.sqlite*`` or ``botlog/`` data path."""
    norm = path.replace("\\", "/").lstrip("./")
    lower = norm.lower()

    if lower.endswith((".jsonl", ".sqlite", ".sqlite3", ".sqlite-wal", ".sqlite-shm", ".sqlite-journal")):
        return True

    # Any top-level botlog/ directory or nested */botlog/ outside panel/botlog/ code.
    if lower == "botlog" or lower.startswith("botlog/"):
        return True
    if "/botlog/" in lower and not lower.startswith("panel/botlog/"):
        return True

    # Inside panel/botlog/, code (.py, .md, etc.) is allowed; data files are forbidden.
    if lower.startswith("panel/botlog/") and lower.endswith(_DATA_EXTENSIONS):
        return True

    return False


def find_forbidden_staged_paths(paths: Iterable[str]) -> list[str]:
    """Filter ``paths`` to those forbidden from being staged in the public repo."""
    return [p for p in paths if is_forbidden_staged_path(p)]


def check_repo_staged_log_data(repo_root: str | Path) -> list[str]:
    """Inspect a git repository for staged ``*.jsonl``, ``*.sqlite*``, or ``botlog/`` data paths.

    Also checks tracked files for any ``*.sqlite*``, ``botlog/`` data directory,
    or data files inside ``panel/botlog/``.
    """
    root = str(Path(repo_root).resolve())
    offending: list[str] = []

    staged = subprocess.check_output(
        ["git", "-C", root, "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
        text=True,
    ).splitlines()
    for p in find_forbidden_staged_paths(staged):
        if p not in offending:
            offending.append(p)

    tracked = subprocess.check_output(
        ["git", "-C", root, "ls-files"],
        text=True,
    ).splitlines()
    for p in tracked:
        norm = p.replace("\\", "/").lstrip("./").lower()
        if (
            norm.endswith((".sqlite", ".sqlite3", ".sqlite-wal", ".sqlite-shm", ".sqlite-journal"))
            or norm == "botlog"
            or norm.startswith("botlog/")
            or ("/botlog/" in norm and not norm.startswith("panel/botlog/"))
            or (norm.startswith("panel/botlog/") and norm.endswith(_DATA_EXTENSIONS))
        ):
            if p not in offending:
                offending.append(p)

    return offending
