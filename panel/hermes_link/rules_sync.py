"""Copy Micah's hard rules from rules/HARD_RULES.md into Hermes's SOUL.md.

The rules section of ~/.hermes/SOUL.md (from "# Hard rules" to the next "# "
heading) is replaced with the bullet lines of rules/HARD_RULES.md. Everything
else in SOUL.md is kept. Run after a git pull; the boot script runs it too.
"""

import os
import re
import sys

from panel.hermes_link import common

RULES = common.REPO / "rules" / "HARD_RULES.md"
HEADING = "# Hard rules (Micah's)"


def rule_lines(path=RULES):
    return [line.rstrip() for line in open(path, encoding="utf-8") if line.startswith("- ")]


def sync(soul_path=None, rules_path=RULES):
    soul_path = soul_path or os.path.expanduser("~/.hermes/SOUL.md")
    rules = rule_lines(rules_path)
    if not rules:
        raise ValueError("no rules found in %s" % rules_path)
    block = HEADING + "\n\n" + "\n".join(rules) + "\n\n"
    text = open(soul_path, encoding="utf-8").read() if os.path.exists(soul_path) else ""
    pattern = re.compile(r"^# Hard rules[^\n]*\n.*?(?=^# |\Z)", re.S | re.M)
    if pattern.search(text):
        new = pattern.sub(lambda _m: block, text, count=1)
    else:
        new = text.rstrip() + ("\n\n" if text.strip() else "") + block
    if new != text:
        common.write_private(soul_path, new)
        return True
    return False


AUTOPILOT_HEADING = "# Autopilot (Micah's playbook)"
AUTOPILOT_BLOCK = AUTOPILOT_HEADING + """

- You run Micah's bots on your own. Your playbook is the micah-autopilot skill: load it for every
  shared-job step, every scheduled run, and when Micah asks what the bots are doing.
- Work starts by itself: GitHub issues labelled hermes-job, steps in the shared job record, and the
  scheduled micah- jobs. Don't wait for Micah to start anything.
- Tell Micah only about problems and blockers, each with the link to the page he must open.

"""


def sync_autopilot(soul_path=None):
    """Add (or refresh) the short autopilot section that points Hermes at its playbook."""
    soul_path = soul_path or os.path.expanduser("~/.hermes/SOUL.md")
    text = open(soul_path, encoding="utf-8").read() if os.path.exists(soul_path) else ""
    pattern = re.compile(r"^# Autopilot[^\n]*\n.*?(?=^# |\Z)", re.S | re.M)
    if pattern.search(text):
        new = pattern.sub(lambda _m: AUTOPILOT_BLOCK, text, count=1)
    else:
        new = text.rstrip() + ("\n\n" if text.strip() else "") + AUTOPILOT_BLOCK
    if new != text:
        common.write_private(soul_path, new)
        return True
    return False


CLIENT_HEADING = "# Hermes is Micah's client (no job taking)"
CLIENT_BLOCK = CLIENT_HEADING + """

- Micah, 27 Dec 2026: "I do not want it to be taking jobs." You are his own client for AI models
  on this phone. Do what he asks in this chat and nothing else.
- Never take work from GitHub issues, the shared job record or the scheduled micah- jobs, and never
  start a job, a step or a pull request on your own. Never use the Oathbreaker account for job work.
- If something looks broken, tell Micah in one line with the page he must open.

"""


def sync_client(soul_path=None):
    """Swap the autopilot section (if any) for the client section, keeping a .bak of SOUL.md."""
    soul_path = soul_path or os.path.expanduser("~/.hermes/SOUL.md")
    text = open(soul_path, encoding="utf-8").read() if os.path.exists(soul_path) else ""
    pattern = re.compile(r"^# (Autopilot|Hermes is Micah's client)[^\n]*\n.*?(?=^# |\Z)", re.S | re.M)
    new = pattern.sub("", text)
    new = new.rstrip() + ("\n\n" if new.strip() else "") + CLIENT_BLOCK
    if new != text:
        if text:
            common.write_private(soul_path + ".bak-client", text)
        common.write_private(soul_path, new)
        return True
    return False


if __name__ == "__main__":
    changed = sync()
    if "--client" in sys.argv:
        changed = sync_client() or changed
    elif "--autopilot" in sys.argv:
        changed = sync_autopilot() or changed
    print("Hermes rules updated from rules/HARD_RULES.md." if changed else "Hermes rules already match.")
    sys.exit(0)
