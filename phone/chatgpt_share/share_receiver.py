#!/usr/bin/env python3
"""Post a shared ChatGPT answer back to its wake job issue.

Termux calls ``~/bin/termux-file-editor <path>`` when the owner shares a
file or text to Termux, and ``~/bin/termux-url-opener <url>`` when the
owner shares a link. ``install.sh`` points both hooks at this script,
chaining to whatever hook was installed before.

For a shared text (the ChatGPT answer):

1. the text is read (cap 256 KB) and must not be empty;
2. the issue number comes from the result marker the answer ends with,
   ``<!-- chatgpt-result:<issue>:<16 hex> -->``; if there is no marker,
   the issue in the current ``.wake/job.json`` on branch
   ``chatgpt/wake`` is used and a marker with 16 random hex characters
   is appended so the posted comment ends with one (the factory's
   intake only accepts a comment whose marker ends it);
3. before posting, the issue is checked through ``gh api``: it must be
   open, in this repository, opened by the owner, labelled
   ``chatgpt-job`` and never labelled ``legal``;
4. the answer is posted as one comment on that issue. That owner
   comment is what the factory's intake reads.

A shared link is never fetched: a ``chatgpt.com/share/...`` link can't
be read reliably, so the owner is asked by notification to share the
answer text instead.

Every share gets one ``termux-notification`` with the outcome
("Posted to #<n>" or the reason it wasn't) and one line in
``~/.local/state/chatgpt-share/log`` (no answer text in the log).

The GitHub token stays inside ``gh`` (the owner's existing sign-in);
this script never reads, stores or prints it.

Usage:
    share_receiver.py --file <path>     # from termux-file-editor
    share_receiver.py --url <url>       # from termux-url-opener
    share_receiver.py <path-or-url>     # either, detected from the value
"""

from __future__ import annotations

import json
import re
import secrets
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

OWNER = "someonee12345678-hue"
REPO = "Opencode-"
WAKE_BRANCH = "chatgpt/wake"
WAKE_PATH = ".wake/job.json"

MAX_TEXT_BYTES = 256 * 1024
LOG_FILE = Path.home() / ".local" / "state" / "chatgpt-share" / "log"

# The factory's marker shape (factory/core/factory/chatgpt_wake.py):
# the marker must end the comment, trailing whitespace aside.
MARKER_RE = re.compile(r"<!-- chatgpt-result:(\d+):[0-9a-fA-F]{16} -->\s*\Z")
URL_RE = re.compile(r"https?://", re.IGNORECASE)

LINK_MESSAGE = (
    "That share was a link, and links can't be read reliably. "
    "In the ChatGPT app, long-press the answer, tap Share, "
    "and share the text to Termux instead."
)


class ShareError(Exception):
    """A share was refused; str(exc) is the owner-facing reason."""


# --------------------------------------------------------------------------
# GitHub through `gh api` (the owner's existing sign-in; no token here)
# --------------------------------------------------------------------------

class GhClient:
    """The three GitHub calls the receiver needs, over `gh api`."""

    def __init__(self, run=subprocess.run):
        self._run = run

    def _api(self, args: list[str], payload: dict | None = None) -> bytes:
        cmd = ["gh", "api"] + args
        data = None
        if payload is not None:
            cmd += ["--input", "-"]
            data = json.dumps(payload).encode("utf-8")
        try:
            out = self._run(cmd, input=data, capture_output=True, timeout=60)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ShareError(f"could not run gh: {exc}") from exc
        if out.returncode != 0:
            raise ShareError("a gh api call failed")
        return out.stdout

    def get_issue(self, number: int) -> dict:
        try:
            raw = self._api([f"repos/{OWNER}/{REPO}/issues/{number}"])
            issue = json.loads(raw.decode("utf-8"))
        except ShareError:
            raise ShareError(
                f"issue #{number} could not be read in {OWNER}/{REPO}"
            ) from None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ShareError(
                f"issue #{number} could not be read in {OWNER}/{REPO}"
            ) from None
        if not isinstance(issue, dict):
            raise ShareError(
                f"issue #{number} could not be read in {OWNER}/{REPO}"
            )
        return issue

    def get_wake_issue_number(self) -> int:
        """The issue named by the current .wake/job.json on chatgpt/wake."""
        try:
            raw = self._api([
                "-H", "Accept: application/vnd.github.raw+json",
                f"repos/{OWNER}/{REPO}/contents/{WAKE_PATH}?ref={WAKE_BRANCH}",
            ])
            job = json.loads(raw.decode("utf-8"))
        except (ShareError, UnicodeDecodeError, json.JSONDecodeError):
            raise ShareError(
                "the shared text has no result marker, and the current "
                "wake job could not be read"
            ) from None
        number = job.get("issue_number") if isinstance(job, dict) else None
        if type(number) is not int or number < 1:
            raise ShareError(
                "the shared text has no result marker, and the current "
                "wake job names no issue"
            )
        return number

    def post_comment(self, number: int, body: str) -> None:
        self._api(
            ["--method", "POST",
             f"repos/{OWNER}/{REPO}/issues/{number}/comments"],
            payload={"body": body},
        )


# --------------------------------------------------------------------------
# Checks before posting
# --------------------------------------------------------------------------

def check_issue(gh: GhClient, number: int) -> None:
    """Raise ShareError unless the issue may take a shared answer."""
    issue = gh.get_issue(number)
    if "pull_request" in issue:
        raise ShareError(f"#{number} is a pull request, not an issue")
    if issue.get("state") != "open":
        raise ShareError(f"issue #{number} is closed; not posted")
    author = issue.get("user")
    login = author.get("login") if isinstance(author, dict) else None
    if not isinstance(login, str) or login.casefold() != OWNER.casefold():
        raise ShareError(
            f"issue #{number} was not opened by the owner; not posted"
        )
    labels = issue.get("labels")
    names = set()
    if isinstance(labels, list):
        for label in labels:
            if isinstance(label, dict) and isinstance(label.get("name"), str):
                names.add(label["name"])
    if any(name.casefold() == "legal" for name in names):
        raise ShareError(
            f"issue #{number} is labelled legal; not posted"
        )
    if "chatgpt-job" not in names:
        raise ShareError(
            f"issue #{number} is not labelled chatgpt-job; not posted"
        )


# --------------------------------------------------------------------------
# One share
# --------------------------------------------------------------------------

def process_text_file(path: Path, gh: GhClient) -> int:
    """Check and post one shared text file. Returns the issue number."""
    try:
        with path.open("rb") as fh:
            raw = fh.read(MAX_TEXT_BYTES + 1)
    except OSError:
        raise ShareError("the shared file could not be read") from None
    if len(raw) > MAX_TEXT_BYTES:
        raise ShareError(
            f"the shared text is over the {MAX_TEXT_BYTES // 1024} KB cap; "
            "not posted"
        )
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ShareError("the shared file is not text; not posted") from None
    if not text.strip():
        raise ShareError("the shared text is empty; not posted")
    match = MARKER_RE.search(text)
    if match:
        number = int(match.group(1))
        body = text
    else:
        number = gh.get_wake_issue_number()
        marker = "<!-- chatgpt-result:{}:{} -->".format(
            number, secrets.token_hex(8)
        )
        body = text.rstrip() + "\n" + marker
    check_issue(gh, number)
    gh.post_comment(number, body)
    return number


def notify(message: str) -> None:
    """One termux-notification. Missing Termux:API is not fatal."""
    try:
        subprocess.run(
            ["termux-notification", "--title", "ChatGPT share",
             "--content", message],
            capture_output=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        pass


def append_log(line: str, log_file: Path = LOG_FILE) -> None:
    """One line per share; the line never contains answer text."""
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        with log_file.open("a", encoding="utf-8") as fh:
            fh.write(f"{stamp} {line}\n")
    except OSError:
        pass


def handle_share(arg: str, gh: GhClient, *, notify_fn=notify,
                 log_file: Path = LOG_FILE) -> str:
    """Do one share; returns the outcome message. Refusals don't raise."""
    if URL_RE.match(arg):
        message = LINK_MESSAGE
        append_log("refused: link shared, asked for the text instead",
                   log_file)
    else:
        try:
            number = process_text_file(Path(arg), gh)
        except ShareError as exc:
            message = str(exc)
            append_log(f"refused: {message}", log_file)
        else:
            message = f"Posted to #{number}"
            append_log(f"posted #{number}", log_file)
    notify_fn(message)
    return message


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) == 2 and argv[0] in ("--file", "--url"):
        arg = argv[1]
    elif len(argv) == 1:
        arg = argv[0]
    else:
        print("usage: share_receiver.py [--file <path> | --url <url>]",
              file=sys.stderr)
        return 2
    handle_share(arg, GhClient())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
