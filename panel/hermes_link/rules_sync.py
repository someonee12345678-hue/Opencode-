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


if __name__ == "__main__":
    print("Hermes rules updated from rules/HARD_RULES.md." if sync() else "Hermes rules already match.")
    sys.exit(0)
