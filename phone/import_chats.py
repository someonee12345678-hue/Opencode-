#!/usr/bin/env python3
"""Load Micah's past chats into Hermes as a searchable archive (not into its context).

Reads, never changes:
  - GLM web chat threads        ~/glm_data/threads/*.json
  - GLM brain database          ~/.glm_brain/memory.db (projects, notes, threads)
  - Finished-project summaries  ~/memory/finished/*/summary.md
  - ChatGPT and Claude exports  any .zip in the phone's Download folder that holds conversations*.json
Writes:
  - ~/hermes-archive/<source>/<date>_<title>.md   one file per conversation, keys and tokens blanked out
  - ~/hermes-archive/INDEX.md                      one line per conversation, newest first
  - ~/hermes-archive-legal-hold/                   chats that look legal: kept on the phone, out of the archive,
                                                   so no cloud model is ever handed them
    With --include-legal (Micah's choice, remembered for later runs) those chats go to
    ~/hermes-archive/legal/ instead, searchable, with a rule that their text never goes to
    DeepSeek, a shared job, GitHub or another bot.
  - ~/.hermes/skills/past-chats/SKILL.md           tells Hermes to search the archive when you mention earlier work
Safe to run again: files already there are kept, new ones are added.
"""
import datetime
import glob
import io
import json
import os
import re
import sqlite3
import sys
import zipfile

HOME = os.path.expanduser("~")
ARCH = os.path.join(HOME, "hermes-archive")
HOLD = os.path.join(HOME, "hermes-archive-legal-hold")
LEGAL_DIR = os.path.join(ARCH, "legal")
INCLUDE_FLAG = os.path.join(ARCH, ".include-legal")
INCLUDE_LEGAL = "--include-legal" in sys.argv or os.path.exists(INCLUDE_FLAG)
DOWNLOADS = [os.path.join(HOME, "storage", "downloads"), "/storage/emulated/0/Download"]

SECRET_RES = [
    re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),
    re.compile(r"\bxox[abpr]-[A-Za-z0-9\-]{10,}"),
    re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._\-]{20,}"),
    re.compile(r"(?i)\b((?:api[_-]?key|token|secret|password|passwd)\s*[:=]\s*)['\"]?[^\s'\"]{8,}"),
    re.compile(r"\b[A-Fa-f0-9]{40,}\b"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S),
]
LEGAL_RE = re.compile(
    r"\b(uclrcde|lawsuit|litigant|plaintiff|defendant|affidavit|tribunal|court file|"
    r"statement of claim|small claims|case law|caselaw|my lawyer|legal aid|hearing date)\b", re.I)


def own_key():
    p = os.path.join(HOME, ".hermes", ".env")
    keys = []
    if os.path.exists(p):
        for line in open(p, errors="replace"):
            v = line.split("=", 1)[-1].strip().strip("'\"")
            if len(v) > 8:
                keys.append(v)
    kf = os.path.join(HOME, "glm_key.txt")
    if os.path.exists(kf):
        keys += [l.strip() for l in open(kf, errors="replace") if len(l.strip()) > 8]
    return keys


KEYS = own_key()


def redact(text):
    text = text or ""
    for k in KEYS:
        text = text.replace(k, "[key removed]")
    for r in SECRET_RES:
        text = r.sub(lambda m: (m.group(1) if m.groups() and m.group(1) else "") + "[secret removed]", text)
    return text


def slug(s, n=60):
    s = re.sub(r"[^A-Za-z0-9]+", "-", (s or "untitled")).strip("-").lower()
    return (s or "untitled")[:n]


def as_date(v):
    try:
        if isinstance(v, (int, float)):
            return datetime.datetime.fromtimestamp(v, datetime.timezone.utc).strftime("%Y-%m-%d")
        if isinstance(v, str) and len(v) >= 10:
            return v[:10]
    except Exception:
        pass
    return "undated"


INDEX = []
COUNTS = {}


def save(source, title, date, turns):
    """turns: list of (role, text)."""
    turns = [(r, t) for r, t in turns if (t or "").strip()]
    if not turns:
        return
    body = "\n\n".join("**%s:** %s" % (r, redact(t).strip()) for r, t in turns)
    legal = bool(LEGAL_RE.search(title or "") or LEGAL_RE.search(body))
    root = (LEGAL_DIR if INCLUDE_LEGAL else HOLD) if legal else ARCH
    folder = os.path.join(root, source)
    os.makedirs(folder, exist_ok=True)
    name = "%s_%s.md" % (date, slug(title))
    path = os.path.join(folder, name)
    i = 2
    while os.path.exists(path) and open(path, errors="replace").read().split("\n", 3)[0] != "# " + (title or "Untitled"):
        path = os.path.join(folder, name[:-3] + "-%d.md" % i)
        i += 1
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write("# %s\n\nSource: %s · Date: %s · Messages: %d\n\n%s\n" % (
                title or "Untitled", source, date, len(turns), body))
    key = ("legal" if INCLUDE_LEGAL else "legal-hold") if legal else source
    COUNTS[key] = COUNTS.get(key, 0) + 1
    if not legal or INCLUDE_LEGAL:
        INDEX.append((date, "legal: " + source if legal else source, title or "Untitled",
                      os.path.relpath(path, ARCH)))


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(text_of(c) for c in content)
    if isinstance(content, dict):
        for k in ("text", "content", "parts"):
            if k in content:
                return text_of(content[k])
    return ""


def load_chatgpt(conv):
    title = conv.get("title") or "Untitled"
    mapping = conv.get("mapping") or {}
    node = conv.get("current_node")
    chain = []
    seen = set()
    while node and node in mapping and node not in seen:
        seen.add(node)
        chain.append(mapping[node])
        node = mapping[node].get("parent")
    turns = []
    for n in reversed(chain):
        m = n.get("message") or {}
        role = ((m.get("author") or {}).get("role")) or ""
        if role not in ("user", "assistant"):
            continue
        turns.append(("Micah" if role == "user" else "ChatGPT", text_of((m.get("content") or {}).get("parts") or m.get("content"))))
    save("chatgpt", title, as_date(conv.get("create_time")), turns)


def load_claude(conv):
    title = conv.get("name") or "Untitled"
    turns = [("Micah" if m.get("sender") == "human" else "Claude",
              m.get("text") or text_of(m.get("content"))) for m in conv.get("chat_messages") or []]
    save("claude", title, as_date(conv.get("created_at")), turns)


def load_export_json(data):
    if isinstance(data, dict):
        data = data.get("conversations") or [data]
    for conv in data if isinstance(data, list) else []:
        if not isinstance(conv, dict):
            continue
        if "mapping" in conv:
            load_chatgpt(conv)
        elif "chat_messages" in conv:
            load_claude(conv)


def load_exports():
    seen = set()
    for d in DOWNLOADS:
        for z in sorted(glob.glob(os.path.join(d, "*.zip"))):
            real = os.path.realpath(z)
            if real in seen:
                continue
            seen.add(real)
            try:
                with zipfile.ZipFile(z) as zf:
                    for n in zf.namelist():
                        if re.search(r"(^|/)conversations[^/]*\.json$", n):
                            load_export_json(json.load(io.TextIOWrapper(zf.open(n), encoding="utf-8", errors="replace")))
                            print("  read", os.path.basename(z), "->", n)
            except (zipfile.BadZipFile, ValueError, OSError):
                continue


def load_glm_threads():
    for p in sorted(glob.glob(os.path.join(HOME, "glm_data", "threads", "*.json"))):
        try:
            t = json.load(open(p, errors="replace"))
        except ValueError:
            continue
        log = t.get("log", []) if isinstance(t, dict) else t
        turns = [("Micah" if x.get("role") == "user" else "GLM", x.get("content"))
                 for x in log if isinstance(x, dict) and x.get("role") in ("user", "assistant")]
        first = next((tx for r, tx in turns if r == "Micah"), "GLM chat")
        name = os.path.basename(p)[:-5]
        save("glm-chat", first[:70], (name[:4] + "-" + name[4:6] + "-" + name[6:8]) if name[:8].isdigit() else "undated", turns)


def load_glm_brain():
    db = os.path.join(HOME, ".glm_brain", "memory.db")
    if not os.path.exists(db):
        return
    try:
        c = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
        c.row_factory = sqlite3.Row
        for r in c.execute("SELECT name, note, status, updated FROM projects"):
            det = c.execute("SELECT d.title, d.body FROM details d JOIN projects p ON p.id=d.project_id WHERE p.name=?",
                            (r["name"],)).fetchall()
            turns = [("Note", "%s (status: %s)" % (r["note"] or "", r["status"] or ""))] + \
                    [("Detail: " + (d["title"] or ""), d["body"]) for d in det]
            save("glm-projects", r["name"], as_date(r["updated"]), turns)
        for r in c.execute("SELECT bot, title, started, transcript FROM threads"):
            try:
                tr = json.loads(r["transcript"] or "[]")
            except ValueError:
                tr = []
            turns = [("Micah" if (x.get("role") == "user") else (r["bot"] or "bot"), x.get("content"))
                     for x in tr if isinstance(x, dict)]
            save("glm-brain", r["title"] or "GLM thread", as_date(r["started"]), turns)
    except sqlite3.Error as e:
        print("  couldn't read the GLM brain database:", e)


def load_finished():
    for p in sorted(glob.glob(os.path.join(HOME, "memory", "finished", "*", "summary.md"))):
        save("finished-projects", os.path.basename(os.path.dirname(p)), "undated",
             [("Summary", open(p, errors="replace").read())])


HOLD_RULE = ("4. Never open `~/hermes-archive-legal-hold/`. Those chats look legal and stay on the phone; "
             "never send them to any model.\n")
LEGAL_RULE = ("4. Chats under `~/hermes-archive/legal/` are legal chats (mostly made-up test cases). You may "
              "search and read them for Micah. Never send their text to a DeepSeek model, into a shared job, "
              "a GitHub issue or pull request, or to another bot; quote only what Micah needs.\n")


def move_held_chats():
    """Move chats held back on an earlier run into ~/hermes-archive/legal/."""
    if not os.path.isdir(HOLD):
        return 0
    moved = 0
    for src_dir, _dirs, files in os.walk(HOLD):
        for name in files:
            src = os.path.join(src_dir, name)
            dst = os.path.join(LEGAL_DIR, os.path.relpath(src, HOLD))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if not os.path.exists(dst):
                os.replace(src, dst)
                moved += 1
            else:
                os.remove(src)
    for src_dir, _dirs, _files in sorted(os.walk(HOLD), reverse=True):
        try:
            os.rmdir(src_dir)
        except OSError:
            pass
    return moved


def update_memory_note():
    path = os.path.join(HOME, ".hermes", "memories", "MEMORY.md")
    if not os.path.exists(path):
        return
    text = open(path, errors="replace").read()
    new = re.sub(r"Past chats: [^\n§]*", "Past chats: ~/hermes-archive (past-chats skill). Legal chats are in "
                 "~/hermes-archive/legal: read them for Micah, but never send their text to DeepSeek, a shared "
                 "job, GitHub or another bot.", text)
    new = new.replace("~/hermes-archive-legal-hold/", "~/hermes-archive/legal/")
    if new != text:
        with open(path, "w") as f:
            f.write(new)


def write_index_and_skill():
    os.makedirs(ARCH, exist_ok=True)
    old = []
    ip = os.path.join(ARCH, "INDEX.md")
    if os.path.exists(ip):
        old = [l for l in open(ip, errors="replace").read().splitlines() if l.startswith("- ")]
    rows = {l for l in old}
    for d, s, t, rel in INDEX:
        rows.add("- %s · %s · %s · %s" % (d, s, t.replace("\n", " ")[:90], rel))
    with open(ip, "w") as f:
        f.write("# Micah's past chats\n\nOne line per conversation: date · source · title · file. "
                "Search the files with `rg -i \"words\" ~/hermes-archive`.\n\n")
        f.write("\n".join(sorted(rows, reverse=True)) + "\n")
    sk = os.path.join(HOME, ".hermes", "skills", "past-chats")
    os.makedirs(sk, exist_ok=True)
    with open(os.path.join(sk, "SKILL.md"), "w") as f:
        f.write("""---
name: past-chats
description: Search Micah's past chats (ChatGPT, Claude, GLM, finished projects) when he mentions earlier work, a decision, or something he said before, so he never has to repeat himself.
---

# Past chats

Micah's earlier conversations are saved as Markdown in `~/hermes-archive/`, one file per conversation, with
keys removed. `~/hermes-archive/INDEX.md` lists them newest first.

1. Before asking Micah to explain something again, search: `rg -i -l "<a few distinctive words>" ~/hermes-archive`.
2. Read only the matching files you need (`rg -i -C 3 "<words>" <file>`), not the whole archive.
3. Say which chat and date your answer came from. Older chats can be out of date: check the current files or repos before acting on them.
""" + (LEGAL_RULE if INCLUDE_LEGAL else HOLD_RULE))


def main():
    print("Reading your past chats...")
    if INCLUDE_LEGAL:
        os.makedirs(ARCH, exist_ok=True)
        open(INCLUDE_FLAG, "w").close()
        moved = move_held_chats()
        if moved:
            print("Moved %d held-back legal chats into %s." % (moved, LEGAL_DIR))
    load_glm_threads()
    load_glm_brain()
    load_finished()
    load_exports()
    write_index_and_skill()
    if not COUNTS:
        print("No chats found yet.")
    for k, v in sorted(COUNTS.items()):
        print("  %-18s %d conversation(s)" % (k, v))
    print("Archive: %s (index: INDEX.md). Hermes searches it with the past-chats skill." % ARCH)
    if COUNTS.get("legal-hold"):
        print("Chats that look legal were kept in %s, outside the archive." % HOLD)
    if INCLUDE_LEGAL:
        update_memory_note()
        print("Legal chats are searchable in %s. Their text never goes to DeepSeek, shared jobs, "
              "GitHub or other bots." % LEGAL_DIR)
    return 0


if __name__ == "__main__":
    sys.exit(main())
