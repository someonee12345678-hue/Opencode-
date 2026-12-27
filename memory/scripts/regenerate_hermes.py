#!/usr/bin/env python3
"""Regenerate ~/.hermes/SOUL.md and ~/.hermes/memories/USER.md from the memory pack.

The pack wins: every rule comes from the public pack (Opencode- memory/) and the
personal half (~/memory-pack/personal/). Hand edits belong in those files, never in
the generated outputs. Deterministic: same sources, same bytes.

Pass test (spec B5 step 4): a rule added to the pack shows in SOUL.md after the next run.
"""

import re
import sys
from pathlib import Path

HOME = Path.home()
PACK_DIR = HOME / "repos" / "Opencode-" / "memory"
PERSONAL_DIR = HOME / "memory-pack" / "personal"
SOUL = HOME / ".hermes" / "SOUL.md"
USER = HOME / ".hermes" / "memories" / "USER.md"

VERSION_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def read(path: Path) -> str:
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise SystemExit(f"FATAL: {path} is empty")
    return text


def section(text: str, title: str) -> str:
    """Everything after an H1 heading, as plain body text."""
    match = re.search(rf"^# {re.escape(title)}[^\n]*\n(.*)$", text, re.DOTALL | re.MULTILINE)
    if not match:
        raise SystemExit(f"FATAL: no '# {title}' heading found")
    return match.group(1).strip()


def never_break_rules() -> list[str]:
    rules = read(PACK_DIR / "RULES.md")
    match = re.search(r"## Never-break five.*?\n(.*?)(?=\n## )", rules, re.DOTALL)
    if not match:
        raise SystemExit("FATAL: RULES.md has no 'Never-break five' section")
    items = [line.strip() for line in match.group(1).splitlines() if re.match(r"\d+\. ", line.strip())]
    if len(items) < 5:
        raise SystemExit(f"FATAL: expected at least 5 never-break rules, found {len(items)}")
    return [re.sub(r"^\d+\.\s*", "", item) for item in items]


def all_rules_block() -> str:
    """Never-break five as bullets, plus a pointer to the full numbered list."""
    bullets = "\n".join(f"- {item}" for item in never_break_rules())
    return (
        "# Hard rules (from the pack; these win over anything else you remember)\n\n"
        f"{bullets}\n"
        "- Never-auto list: paying, deleting, publishing, sign-ins and codes, terms, "
        "CAPTCHAs, control-file PRs, Qwen auto-send.\n\n"
        "The full numbered list lives in ~/repos/Opencode-/memory/RULES.md; read it "
        "when a job needs more than these.\n"
    )


def main() -> int:
    version = read(PACK_DIR / "VERSION")
    if not VERSION_RE.fullmatch(version):
        raise SystemExit(f"FATAL: memory/VERSION is not a date: {version!r}")

    who_text = re.sub(r"^#[^\n]*\n", "", read(PERSONAL_DIR / "WHO_MICAH_IS.md"), count=1).strip()
    who = who_text
    how = read(PERSONAL_DIR / "HOW_YOU_WORK.md")
    hermes_rules = read(PERSONAL_DIR / "HERMES_RULES.md")
    accounts = read(PERSONAL_DIR / "ACCOUNTS.md")

    soul = "\n\n".join([
        f"# Who you are\n\n{who}",
        all_rules_block(),
        hermes_rules,
        "# How you work\n\n" + section(how, "How you work"),
        "# Autopilot (Micah's playbook)\n\n" + section(how, "Autopilot (Micah's playbook)"),
        "# What's going on\n\n"
        f"Notes version: {version}. The system map (repos, lanes, panel, factory, "
        "Folder Agent, gateway) lives in ~/repos/Opencode-/memory/SYSTEM_MAP.md and "
        "LANES.md; the personal project files live in ~/memory-pack/personal/projects/. "
        "The pack wins when anything disagrees.\n\n"
        + section(accounts, "Accounts"),
    ]) + "\n"

    user = (
        "# Micah (generated from the memory pack; the pack wins)\n\n"
        f"Notes version: {version}.\n\n"
        + who_text
        + "\n"
    )

    SOUL.write_text(soul, encoding="utf-8")
    USER.write_text(user, encoding="utf-8")
    print(f"wrote {SOUL} ({len(soul)} chars) and {USER} ({len(user)} chars) "
          f"from pack version {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
