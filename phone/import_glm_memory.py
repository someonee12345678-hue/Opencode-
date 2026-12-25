#!/usr/bin/env python3
"""Move Micah's GLM-chat memory into Hermes's live memory, and finish his Hermes settings.

What it does (safe to run again):
  1. Hermes settings: blocks GitHub commands that read the login token, delete a repo,
     change a repo's visibility, or touch secrets and SSH keys; adds "new repos stay private".
  2. Working rules from the GLM memory (~/.glm_brain/memory.db) that Hermes's SOUL.md
     doesn't have yet are added to SOUL.md's "How you work" section.
  3. Hermes's MEMORY.md gets short, current notes (lanes, shared jobs, past chats, open
     projects from the GLM memory and ~/memory/index.json), within Hermes's 2,200-character
     limit, as separate entries. Existing entries Micah or Hermes wrote are kept.
  4. Older rule files (~/.oathbreaker_rules.md, ~/.glm_persona.txt) are compared with
     SOUL.md; rules Hermes doesn't have yet go to ~/hermes-archive/old-rules-not-in-hermes.md
     for review (not straight into Hermes), and a copy goes to Drive if rclone is set up.
Nothing with a key, token or password in it is ever copied. Every changed file gets a .bak.
"""
import json
import os
import re
import shutil
import sqlite3
import subprocess
import time

H = os.path.expanduser("~")
HERMES = os.path.join(H, ".hermes")
SOUL = os.path.join(HERMES, "SOUL.md")
CONFIG = os.path.join(HERMES, "config.yaml")
MEMORY = os.path.join(HERMES, "memories", "MEMORY.md")
GLM_DB = os.path.join(H, ".glm_brain", "memory.db")
DELIM = "\n§\n"
LIMIT = 2200
SECRET = re.compile(r"(sk-[A-Za-z0-9_-]{12,}|ghp_\w{12,}|github_pat_\w{12,}|-----BEGIN|"
                    r"(?i:api[_-]?key|token|secret|password|passwd)\s*[:=]\s*\S{6,})")
TAG = time.strftime("%Y%m%d-%H%M")
said = []


def backup(path):
    if os.path.exists(path):
        shutil.copy2(path, path + ".bak-" + TAG)


def read(path):
    try:
        return open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    backup(path)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def words(text):
    return {w for w in re.findall(r"[a-z]{4,}", text.lower())} - {
        "that", "this", "with", "from", "before", "never", "always", "when", "then", "your", "micah"}


def already_said(rule, text):
    """True when SOUL.md already says roughly the same thing (most key words present)."""
    w = words(rule)
    if not w:
        return True
    have = words(text)
    return len(w & have) / len(w) >= 0.6


# ---- 1. settings from the earlier settings paste ----
cfg = read(CONFIG)
if cfg:
    add = ['"gh auth token*"', '"gh repo delete*"', '"gh repo edit*visibility*"', '"gh secret*"',
           '"gh ssh-key*"', '"git config --global credential*"']
    anchor = '    - "*.config/gh/hosts.yml*"\n'
    new = "".join("    - %s\n" % a for a in add if a not in cfg)
    if anchor in cfg and new:
        cfg = cfg.replace(anchor, anchor + new)
    cfg = cfg.replace("# The last one is the local model on the phone, so the brain keeps working offline\n"
                      "# or if Oathbreaker goes away.\n",
                      "# The backup brain (hermes-brain) uses the phone's own model if all of these fail.\n")
    if cfg != read(CONFIG):
        write(CONFIG, cfg)
        said.append("GitHub safety blocks added to Hermes's settings.")

soul = read(SOUL)
if soul:
    line = "- New GitHub repos are private unless Micah says otherwise. Never make a private repo public.\n"
    if "Never make a private repo public" not in soul:
        soul = soul.replace("- Don't check Micah's email unless he asks.\n",
                            "- Don't check Micah's email unless he asks.\n" + line)

# ---- 2. GLM working rules into SOUL "How you work" ----
glm_rules, glm_projects = [], []
if os.path.exists(GLM_DB):
    db = sqlite3.connect("file:%s?mode=ro" % GLM_DB, uri=True)
    try:
        glm_rules = [r[0] for r in db.execute("SELECT rule FROM global_rules ORDER BY id")]
    except sqlite3.Error:
        pass
    try:
        glm_projects = db.execute("SELECT name, status, updated, note FROM projects "
                                  "ORDER BY updated DESC").fetchall()
    except sqlite3.Error:
        pass
    db.close()

PLAIN = {  # GLM rules that Hermes needs, reworded for Hermes (the rest are about the GLM ledger)
    "Halt cleanly": "- If something breaks, stop cleanly; never carry on in a broken state.\n",
    "multi-step job": ("- Run a multi-step job Micah approved to the end without progress check-ins. "
                       "Still ask before delete, publish, push or spend.\n"),
}
added_rules = 0
if soul:
    for rule in glm_rules:
        if SECRET.search(rule):
            continue
        for key, text in PLAIN.items():
            if key.lower() in rule.lower() and not already_said(text, soul):
                soul = re.sub(r"(# How you work\n\n(?:- .*\n)+)", lambda m: m.group(1) + text, soul, count=1)
                added_rules += 1
    if soul != read(SOUL):
        write(SOUL, soul)
        said.append("SOUL.md: private-repo rule%s." % (
            " and %d working rule%s from the GLM memory" % (added_rules, "s" if added_rules != 1 else "")
            if added_rules else ""))

# ---- 3. Hermes MEMORY.md ----
entries = [e.strip() for e in read(MEMORY).split(DELIM) if e.strip()] if os.path.exists(MEMORY) else []
entries = [e for e in entries if not e.startswith(("Lanes as of", "Lanes (", "Shared jobs:", "Past chats:",
                                                    "GLM web chat", "Keys:", "Files from Claude",
                                                    "Open project", "Older rules"))]
mine = [
    "Lanes (Dec 25 2026; check before routing, update when they change): Copilot out of credits until "
    "January. Codex full. ChatGPT reads GitHub only and can't push; its steps go out as chatgpt-job issues. "
    "Muse: backup reviewer, for-muse issues, big batches approved once. Folder Agent stopped. Qwen: "
    "Qwen4-Max only, paste mode. DeepSeek: non-legal work only. Gemini, OpenCode: off.",
    ("Past chats: ~/hermes-archive (past-chats skill). Legal chats are in ~/hermes-archive/legal: read them "
     "for Micah, but never send their text to DeepSeek, a shared job, GitHub or another bot."
     if os.path.exists(os.path.join(H, "hermes-archive", ".include-legal")) else
     "Past chats: ~/hermes-archive (past-chats skill). Legal-looking chats are in "
     "~/hermes-archive-legal-hold: never search, quote or send them anywhere."),
    "GLM web chat (~/glm_web.py, browser on port 8001) is retired as the brain: it ran stray text as shell "
    "commands. Its memory (~/.glm_brain/memory.db) is a read-only archive.",
    "Keys: the Oathbreaker key is only in ~/.hermes/.env. Never put it in a reply, file or job.",
    "Files from Claude reach this phone through GitHub (curl from the Opencode- branch), not app downloads.",
]
if os.path.isdir(os.path.join(H, "repos", "opencode-hermes-link")):
    mine.insert(1, "Shared jobs: the panel_jobs tools reach the same job list as the panel and the other bots. "
                   "Lanes hermes and hermes-backup run here; use the shared-jobs skill.")
projects = []
for name, status, updated, note in glm_projects:
    if status != "done" and note and not SECRET.search(note):
        projects.append("Open project from the GLM memory: %s (%s, %s): %s" % (
            name, status, (updated or "")[:10], note[:160]))
try:
    idx = json.loads(read(os.path.join(H, "memory", "index.json")) or "{}")
    for name, info in (idx.get("active") or {}).items():
        goal = (info or {}).get("goal", "")
        if not SECRET.search(goal):
            projects.append("Open project from ~/memory: %s (active since %s): %s" % (
                name, str((info or {}).get("started", ""))[:10], goal[:160]))
except (ValueError, AttributeError):
    pass

final = []
for e in entries + mine + projects + [
        "Older rules not in SOUL yet: ~/hermes-archive/old-rules-not-in-hermes.md (being reviewed)."]:
    if SECRET.search(e) or e in final:
        continue
    if len(DELIM.join(final + [e])) <= LIMIT:
        final.append(e)
skipped = len(entries + mine + projects) + 1 - len(final)
if DELIM.join(final) != read(MEMORY).strip():
    write(MEMORY, DELIM.join(final) + "\n")
said.append("Hermes memory: %d notes, %d of %d characters%s." % (
    len(final), len(DELIM.join(final)), LIMIT,
    ("; %d left out to stay under the limit" % skipped) if skipped > 0 else ""))

# ---- 4. older rule files: list what Hermes doesn't have yet ----
soul = read(SOUL)
old = []
for path in (os.path.join(H, ".oathbreaker_rules.md"), os.path.join(H, ".glm_persona.txt"),
             os.path.join(H, "AGENTS.md")):
    for line in read(path).splitlines():
        text = re.sub(r"^\s*(?:[-*]|\d+[.)])\s+", "", line).strip()
        if len(text) < 12 or line.lstrip().startswith("#") or SECRET.search(text):
            continue
        item = "%s  (from %s%s)" % (text, os.path.basename(path),
                                    "; Hermes has a similar line" if already_said(text, soul) else "")
        if item not in old:
            old.append(item)
review = os.path.join(H, "hermes-archive", "old-rules-not-in-hermes.md")
write(review, "# Older rules from the GLM chat and Oathbreaker\n\nNot active in Hermes: kept for review.\n\n" +
      "".join("- %s\n" % r for r in old))
new_count = len([r for r in old if "similar line" not in r])
said.append("%d older rules checked, %d not in Hermes yet; listed in ~/hermes-archive/old-rules-not-in-hermes.md."
            % (len(old), new_count))
if shutil.which("rclone"):
    up = subprocess.run(["rclone", "copy", review,
                         "gdrive:Autonomous builder bot backup files./diagnostics/hermes-settings/"],
                        capture_output=True, text=True, timeout=120)
    if up.returncode == 0:
        said.append("Sent that list to Drive for review.")

for line in said:
    print(line)
if "basic_auth" not in read(CONFIG) and shutil.which("hermes"):
    print("Last step: choose a username and password for the dashboard, so other apps on your phone can't use Hermes.")
    subprocess.run(["hermes", "dashboard", "password"])
