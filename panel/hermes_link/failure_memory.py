"""Failure memory: every resolved failure leaves a short diagnostic record.

Before a step spends tokens on a failure, plain code checks this memory for a
matching record (symptom, cause, fix, where it was fixed). A match hands the
worker the known fix for free; no match is what sends the failure to a model.

Records live as JSON lines in ~/hermes-jobs/failure-memory.jsonl (private).
Matching is plain text work: error codes and the distinctive words of the
symptom, never a model call.
"""

import json
import re

from panel.hermes_link import common

_WORD = re.compile(r"[a-z0-9_.+-]+")
_CODE = re.compile(r"\b(1[0-3]\d{2}|[45]\d{2})\b")
_STOP = {"the", "a", "an", "in", "on", "of", "to", "is", "it", "at", "by", "for",
         "with", "failed", "failure", "error", "step", "job"}


def memory_path():
    return common.jobs_dir() / "failure-memory.jsonl"


def _tokens(text):
    words = {w for w in _WORD.findall(str(text or "").lower()) if len(w) > 2 and w not in _STOP}
    return words


def _codes(text):
    return set(_CODE.findall(str(text or "")))


def record(symptom, cause, fix, where, path=None):
    """Save one resolved failure. Returns the stored record."""
    entry = {"symptom": str(symptom)[:500], "cause": str(cause)[:500],
             "fix": str(fix)[:1000], "where": str(where)[:200]}
    path = path or memory_path()
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, sort_keys=True) + "\n")
    return entry


def load(path=None):
    path = path or memory_path()
    out = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("symptom"):
            out.append(entry)
    return out


def lookup(symptom, path=None, *, min_overlap=2):
    """The best matching record for a new failure's symptom text, or None.

    A shared error code is strong evidence on its own; otherwise at least
    `min_overlap` distinctive words must match the recorded symptom.
    """
    codes = _codes(symptom)
    words = _tokens(symptom)
    best, best_score = None, 0
    for entry in load(path):
        shared_codes = codes & _codes(entry["symptom"])
        shared_words = words & _tokens(entry["symptom"])
        score = 3 * len(shared_codes) + len(shared_words)
        if (shared_codes or len(shared_words) >= min_overlap) and score > best_score:
            best, best_score = entry, score
    return best
