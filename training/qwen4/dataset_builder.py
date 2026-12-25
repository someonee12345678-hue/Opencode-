"""Build the Qwen4 coder training dataset (issue #717, Part 3, step 5).

Sources, in order:
- apccs job receipts written by apccs code/apccs2_traces.py (JSONL files
  named YYYY-MM.jsonl; fields task_text, final_patch, test_results,
  outcome, tokens). Only outcome == "OK" rows are used: their checks ran
  and passed.
- Factory pipeline runs and Hermes job records (JSON or JSONL) whose
  record says its checks actually ran and passed (checks_passed is True,
  or test_result/passed True with evidence). A record that merely claims
  success is not used.
- Made-up Termux, Python, shell and Git task files (JSONL: name, prompt,
  code, tests), including the corrected rows ChatGPT writes from failed
  exam items (Part 5). A task row is kept only if its code runs and its
  tests pass here, in a subprocess, before it joins.

Filters, each counted in the report:
- redact personal identifiers with the same secret patterns the receipts
  use (apccs2_traces SECRET / PROVIDER_SECRET / PRIVATE_KEY), plus email
  and phone patterns;
- drop every row that is legal or legal-looking, uclrcde, a case file,
  kid data, or carries a key or a street address;
- strip bot names and job-format lines;
- format with the Qwen chat template, at most 4,096 tokens a row (token
  count is a conservative stdlib estimate, characters / 3, because the
  real tokenizer is not stdlib);
- hold out the newest 15% by date as the phone exam set.

If fewer than 300 real rows survive, checked made-up tasks are generated
to make up the difference, and the report says so. The output is written
only outside this repository: datasets are uploaded as a PRIVATE Kaggle
dataset by dataset_upload.py and are never committed.
"""
import argparse
import datetime
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

MIN_REAL_ROWS = 300
MAX_TOKENS = 4096
HOLDOUT_FRACTION = 0.15
SYSTEM = "You are a coding assistant. Answer with working code and say plainly when something fails."

SECRET = re.compile(
    r"""(?ix)
    \b(?:password|passwd|secret|(?:api|private|client|access|auth|refresh)[_-]?(?:key|token|secret)|token|authorization)
    ["']?\s*[:=]\s*["']?(?:bearer\s+)?([^\s"'\x60,;}{]+)
    |\bbearer\s+([^\s"'\x60,;]{10,})
    """
)
PRIVATE_KEY = re.compile(r"-----BEGIN [^-\n]*PRIVATE KEY-----[\s\S]*?(?:-----END [^-\n]*PRIVATE KEY-----|\Z)")
PROVIDER_SECRET = re.compile(r"\b(?:gh[pousr]_|github_pat_|sk-(?:proj-)?|xox[baprs]-|AKIA)[A-Za-z0-9_-]{10,}\b")
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE = re.compile(r"\b(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b")
ADDRESS = re.compile(r"\b\d{1,6}\s+[A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+){0,3}\s+"
                     r"(?:Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Lane|Ln|Court|Ct|Way|Blvd)\b")
PERSON = re.compile(r"""(?im)\b(?:full[_ ]?name|first[_ ]?name|last[_ ]?name|name)["']?\s*[:=]\s*["']?([^\n"'\x60,;}{]+)""")

LEGAL_WORDS = (
    "legal", "lawyer", "attorney", "court", "judge", "plaintiff", "defendant",
    "custody", "divorce", "statute", "tribunal", "affidavit", "litigation",
    "case file", "case law", "caselaw", "uclrcde", "small claims", "landlord",
    "tenant", "contract dispute", "negligence", "damages claim", "settlement offer",
)
KID_WORDS = ("kid profile", "kids' qwen", "kid data", "child profile")
BOT_NAMES = ("ChatGPT", "Muse", "Codex", "Copilot", "DeepSeek", "Gemini",
             "Hermes", "Jules", "OpenCode", "Muse")
JOB_FORMAT = re.compile(r"(?im)^\s*(?:FOR:|FROM:|ABOUT:|RESULT:|JOB\s*#|🟣|=== END_OF_PACKET ===).*$")


def estimate_tokens(text):
    return math.ceil(len(text) / 3)


def redact(text):
    text = PRIVATE_KEY.sub("[REDACTED]", text)
    text = PROVIDER_SECRET.sub("[REDACTED]", text)
    text = SECRET.sub("[REDACTED]", text)
    text = EMAIL.sub("[REDACTED]", text)
    text = PHONE.sub("[REDACTED]", text)
    text = PERSON.sub(lambda m: m.group(0).split(m.group(1))[0] + "[REDACTED]", text)
    return text


def has_secret(text):
    return bool(PRIVATE_KEY.search(text) or PROVIDER_SECRET.search(text))


def is_legal(text):
    low = text.lower()
    return any(word in low for word in LEGAL_WORDS)


def is_kid(text, source):
    low = (text + " " + source).lower()
    return any(word in low for word in KID_WORDS) or "/kid/" in low or "kid_" in low


def clean(text):
    text = JOB_FORMAT.sub("", text)
    for name in BOT_NAMES:
        text = re.sub(rf"\b{name}\b", "the assistant", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def chat_text(user, assistant):
    return (f"<|im_start|>system\n{SYSTEM}<|im_end|>\n"
            f"<|im_start|>user\n{user}<|im_end|>\n"
            f"<|im_start|>assistant\n{assistant}<|im_end|>")


def verify_task(code, tests, timeout=20):
    """Run a made-up/corrected task's code against its tests. True only if all pass."""
    if not code or not tests:
        return False
    harness = ["import json, sys", code, "", "task = json.loads(sys.argv[1])", "ok = True",
               "for case in task['tests']:",
               "    try:",
               "        got = TASK_FN(*case['args'])",
               "        ok = ok and (got == case['expected'])",
               "    except Exception:",
               "        ok = False",
               "print('TASK-OK' if ok else 'TASK-NO')"]
    name_match = re.search(r"def\s+(\w+)\s*\(", code)
    if not name_match:
        return False
    harness = [line.replace("TASK_FN", name_match.group(1)) for line in harness]
    payload = {"tests": [{"args": list(case[0]), "expected": case[1]} for case in tests]}
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "task.py"
        script.write_text("\n".join(harness), encoding="utf-8")
        try:
            proc = subprocess.run([sys.executable, str(script), json.dumps(payload)],
                                  capture_output=True, text=True, timeout=timeout,
                                  stdin=subprocess.DEVNULL)
        except Exception:
            return False
    return proc.returncode == 0 and "TASK-OK" in proc.stdout


def generated_tasks(needed, seed=20261225):
    """Deterministic made-up tasks (Termux/Python/shell/Git flavoured), verified by the caller."""
    import random
    rng = random.Random(seed)
    tasks = []
    templates = [
        ("add_offset_{i}", "In a Termux Python helper, write offset_add(values, k) that returns "
         "each number in values raised by k.", "def offset_add(values, k):\n    return [v + k for v in values]\n"),
        ("count_lines_{i}", "Write count_nonempty(text) that counts the lines of text that are "
         "not blank, like counting non-empty lines of a shell log.",
         "def count_nonempty(text):\n    return sum(1 for line in text.splitlines() if line.strip())\n"),
        ("parse_status_{i}", "Write porcelain_files(text) that returns the file paths from "
         "`git status --porcelain` output lines.",
         "def porcelain_files(text):\n    return [line[3:] for line in text.splitlines() if len(line) > 3]\n"),
        ("slug_{i}", "Write slugify(text) that lowercases text, replaces runs of non-alphanumeric "
         "characters with single dashes, and strips dashes at the ends.",
         "import re\ndef slugify(text):\n    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')\n"),
    ]
    cases = {
        "add_offset": [(([1, 2, 3], 10), [11, 12, 13]), (([], 5), []), (([-1, 0, 1], 1), [0, 1, 2])],
        "count_lines": [(("a\n\nb\n",), 2), (("",), 0), (("x\ny\nz",), 3)],
        "parse_status": [((" M a.py\n?? b.txt\n",), ["a.py", "b.txt"]), (("",), [])],
        "slug": [(("Hello, World!",), "hello-world"), (("  A  B  ",), "a-b"), (("one",), "one")],
    }
    index = 0
    while len(tasks) < needed:
        name, prompt, code = templates[index % len(templates)]
        key = name.split("_{")[0]
        tasks.append({"name": name.format(i=index), "prompt": prompt, "code": code,
                      "tests": cases[key], "date": datetime.date.today().isoformat(),
                      "source": "generated"})
        index += 1
    return tasks


def load_receipts(folder):
    rows = []
    for path in sorted(Path(folder).rglob("*.jsonl")) if folder else []:
        month = re.search(r"(\d{4}-\d{2})", path.name)
        date = f"{month.group(1)}-01" if month else "1970-01-01"
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                item = json.loads(line)
            except ValueError:
                continue
            if item.get("outcome") != "OK":
                continue
            rows.append({"user": item.get("task_text", ""), "assistant": item.get("final_patch", ""),
                         "date": date, "source": "receipts"})
    return rows


def checks_passed(record):
    if record.get("checks_passed") is True:
        return True
    if record.get("test_result") is True and record.get("evidence"):
        return True
    if record.get("passed") is True and record.get("checks_ran") is True:
        return True
    return False


def load_job_records(folder):
    rows = []
    if not folder:
        return rows
    for path in sorted(Path(folder).rglob("*")):
        if path.suffix not in (".json", ".jsonl") or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        items = []
        if path.suffix == ".jsonl":
            for line in text.splitlines():
                try:
                    items.append(json.loads(line))
                except ValueError:
                    continue
        else:
            try:
                data = json.loads(text)
            except ValueError:
                continue
            items = data if isinstance(data, list) else [data]
        for item in items:
            if not isinstance(item, dict) or not checks_passed(item):
                continue
            user = item.get("goal") or item.get("task") or item.get("title") or ""
            assistant = item.get("result") or item.get("summary") or item.get("outcome_text") or ""
            if user and assistant:
                rows.append({"user": str(user), "assistant": str(assistant),
                             "date": str(item.get("date") or item.get("at") or "1970-01-01")[:10],
                             "source": "job-records"})
    return rows


def load_tasks(folder):
    rows = []
    if not folder:
        return rows
    for path in sorted(Path(folder).rglob("*.jsonl")):
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                item = json.loads(line)
            except ValueError:
                continue
            if all(key in item for key in ("prompt", "code", "tests")):
                rows.append({"user": item["prompt"], "assistant": item["code"],
                             "tests": item["tests"], "name": item.get("name", "task"),
                             "date": str(item.get("date") or "1970-01-01")[:10],
                             "source": "tasks"})
    return rows


def build(receipts_dir=None, jobs_dir=None, tasks_dir=None, today=None):
    """Returns (train_rows, holdout_rows, counts). All rows are dicts with text."""
    counts = {"by_source": {}, "dropped": {"secret": 0, "address": 0, "legal": 0,
                                           "kid": 0, "too_long": 0, "unverified_task": 0,
                                           "empty": 0},
              "real_rows": 0, "generated_rows": 0, "kept": 0}
    raw = load_receipts(receipts_dir) + load_job_records(jobs_dir) + load_tasks(tasks_dir)
    kept = []
    for row in raw:
        counts["by_source"][row["source"]] = counts["by_source"].get(row["source"], 0) + 1
        text = f"{row['user']}\n{row['assistant']}"
        if has_secret(text):
            counts["dropped"]["secret"] += 1
            continue
        if ADDRESS.search(text):
            counts["dropped"]["address"] += 1
            continue
        if is_legal(text):
            counts["dropped"]["legal"] += 1
            continue
        if is_kid(text, row["source"]):
            counts["dropped"]["kid"] += 1
            continue
        if row["source"] == "tasks" and not verify_task(row["assistant"], row["tests"]):
            counts["dropped"]["unverified_task"] += 1
            continue
        user, assistant = clean(redact(row["user"])), clean(redact(row["assistant"]))
        if not user or not assistant:
            counts["dropped"]["empty"] += 1
            continue
        full = chat_text(user, assistant)
        if estimate_tokens(full) > MAX_TOKENS:
            counts["dropped"]["too_long"] += 1
            continue
        kept.append({"text": full, "date": row["date"], "source": row["source"],
                     **({"name": row["name"], "prompt": row["user"], "tests": row["tests"]}
                        if row["source"] == "tasks" else {})})
    counts["real_rows"] = len(kept)
    if len(kept) < MIN_REAL_ROWS:
        for task in generated_tasks(MIN_REAL_ROWS - len(kept)):
            if not verify_task(task["code"], task["tests"]):
                counts["dropped"]["unverified_task"] += 1
                continue
            kept.append({"text": chat_text(task["prompt"], task["code"]),
                         "date": task["date"], "source": "generated",
                         "name": task["name"], "prompt": task["prompt"], "tests": task["tests"]})
            counts["generated_rows"] += 1
    kept.sort(key=lambda row: row["date"])
    holdout_count = math.ceil(len(kept) * HOLDOUT_FRACTION)
    holdout = kept[len(kept) - holdout_count:] if holdout_count else []
    train = kept[:len(kept) - holdout_count] if holdout_count else kept
    counts["kept"] = len(kept)
    counts["train"] = len(train)
    counts["holdout"] = len(holdout)
    return train, holdout, counts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipts", type=Path)
    parser.add_argument("--jobs", type=Path)
    parser.add_argument("--tasks", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    out = args.out.resolve()
    if (out / ".git").exists() or any((parent / ".git").exists() for parent in out.parents):
        parser.error("Refusing to write a dataset inside a git repository; it is never committed.")
    train, holdout, counts = build(args.receipts, args.jobs, args.tasks)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("train.jsonl", train), ("holdout.jsonl", holdout)):
        (out / name).write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                                encoding="utf-8")
    (out / "counts.json").write_text(json.dumps(counts, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(counts, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
