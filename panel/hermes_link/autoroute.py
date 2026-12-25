"""Hermes's routing playbook in code: which bot does which step of a job.

Given an issue (title, body, labels, repository) this picks the job's kind, whether it
is legal work, its size and when it may run, then lays out the steps with a lane for
each one. Lanes come from panel/register.json plus the phone's lane-health file, so a
lane that is off, out of allowance or broken is never picked; its backup is used
instead, and Hermes takes the step when no other lane is open.

The same table is written out for Hermes in skill/autopilot/SKILL.md.
"""

import re

from panel.hermes_link import common

KINDS = ("code", "review", "report", "chat")

# The playbook. Each kind lists its steps as (step name, preferred lane, extra choices).
# Legal work never leaves the phone: every step is Hermes or its backup brain.
PLAYBOOK = {
    # Small jobs stay on the phone so Muse only ever gets big batches (Micah's rule).
    ("code", "small"): [("plan", "hermes"), ("code", "hermes"), ("review", "hermes-backup"),
                        ("report", "hermes")],
    ("code", "big"): [("plan", "hermes"), ("code", "muse"), ("review", "hermes"),
                      ("report", "hermes")],
    ("review", "small"): [("review", "hermes"), ("report", "hermes")],
    ("review", "big"): [("review", "muse"), ("report", "hermes")],
    ("report", "small"): [("report", "hermes")],
    ("report", "big"): [("plan", "hermes"), ("report", "muse"), ("review", "hermes")],
    ("chat", "small"): [("report", "hermes")],
    ("chat", "big"): [("report", "hermes")],
}
LEGAL_PLAYBOOK = {
    "code": [("plan", "hermes"), ("code", "hermes"), ("review", "hermes-backup"),
             ("report", "hermes")],
    "other": [("plan", "hermes"), ("report", "hermes"), ("review", "hermes-backup")],
}
PHONE_LANES = ("hermes", "hermes-backup")

KIND_WORDS = [
    ("review", r"\b(review|check (?:the|this|my) (?:pr|pull|code)|audit|critic|verify)\b"),
    ("code", r"\b(build|code|fix|bug|implement|script|install|refactor|test|pull request|pr)\b"),
    ("report", r"\b(research|compare|find out|look into|summar(?:y|ise|ize)|report|list|survey)\b"),
]
CHECK_LINE = re.compile(r"(?im)^\s*check:\s*(.+?)\s*$")


def label_names(labels):
    names = []
    for label in labels or ():
        name = label.get("name") if isinstance(label, dict) else label
        if isinstance(name, str):
            names.append(name.strip().lower())
    return names


TITLE_TAG = re.compile(r"\[(big|night|legal|batch|kind:(?:code|review|report|chat))\]", re.I)


def classify(title, text="", labels=(), repo=None):
    # Labels, or tags typed in the title (easier on the phone): "Hermes: fix the X [big] [night]"
    names = label_names(labels) + [t.lower() for t in TITLE_TAG.findall(title or "")]
    kind = next((n.split(":", 1)[1] for n in names if n.startswith("kind:")
                 and n.split(":", 1)[1] in KINDS), None)
    words = "%s\n%s" % (title or "", text or "")
    if kind is None:
        kind = next((k for k, pattern in KIND_WORDS if re.search(pattern, words, re.I)), "chat")
    legal = ("legal" in names or (repo or "").lower().endswith("/uclrcde")
             or common.looks_legal(title, text))
    size = "big" if ("big" in names or "batch" in names or len(text or "") > 4000) else "small"
    when = "night" if "night" in names else "now"
    return {"kind": kind, "legal": legal, "size": size, "when": when}


def _open_lane(name, lanes, legal, seen=None):
    """The named lane if it is on, else the first open lane down its backup chain."""
    seen = seen or set()
    while name and name not in seen:
        seen.add(name)
        lane = lanes.get(name)
        if lane is None:
            return None
        if lane["on"] and not (legal and (lane.get("provider") == "deepseek"
                                          or name not in PHONE_LANES)):
            return name
        name = lane.get("backup")
    return None


def checks_from(text):
    """'Check: python3 -m pytest tests' lines in the issue become phone checks."""
    checks = []
    for line in CHECK_LINE.findall(text or "")[:10]:
        argv = line.split()
        if argv:
            checks.append({"argv": argv, "cwd": "~/repos"})
    return checks


def plan(title, text="", labels=(), repo=None, lanes=None):
    """Return {kind, legal, size, when, steps:[{name, lane}], checks, why:[...]}."""
    info = classify(title, text, labels, repo)
    lanes = lanes if lanes is not None else common.lane_map()
    if info["legal"]:
        template = LEGAL_PLAYBOOK["code" if info["kind"] == "code" else "other"]
    else:
        template = PLAYBOOK[(info["kind"], info["size"])]
    steps, why = [], []
    for name, wanted in template:
        lane = _open_lane(wanted, lanes, info["legal"])
        if lane is None:
            lane = _open_lane("hermes", lanes, info["legal"]) or "hermes-backup"
            why.append("%s: %s is not open, so %s takes it" % (name, wanted, lane))
        elif lane != wanted:
            why.append("%s: %s is not open, so its backup %s takes it" % (name, wanted, lane))
        steps.append({"name": name, "lane": lane})
    checks = checks_from(text)
    if checks and any(s["name"] == "code" for s in steps) and _open_lane("factory", lanes, False):
        at = next(i for i, s in enumerate(steps) if s["name"] == "code") + 1
        steps.insert(at, {"name": "phone-checks", "lane": "factory"})
    if info["legal"]:
        why.append("legal work stays on the phone (Hermes and its backup brain only)")
    return dict(info, steps=steps, checks=checks, why=why)
