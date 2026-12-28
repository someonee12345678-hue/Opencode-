"""Savings meter data: tokens-per-job estimated from payload sizes.

The Factory's metered chatbot adapter writes ``tokens`` lines into the
factory ledger (~/factory/data/ledger.jsonl); this module turns those lines
into the numbers behind ``/v1/savings``.

Token estimate: ~4 bytes per token for plain text payloads (0.25 tokens per
byte). It is an estimate by design - the point is the trend, not the count.
"""

import json
import math
import os

TOKENS_PER_BYTE = 0.25

_ENTRY_KEYS = {"in_bytes", "out_bytes", "in_tokens", "out_tokens", "saved_bytes"}


def estimate_tokens(data) -> int:
    size = len(data.encode("utf-8") if isinstance(data, str) else data)
    return int(math.ceil(size * TOKENS_PER_BYTE)) if size else 0


def savings_from_ledger(path) -> dict:
    """Aggregate ``tokens`` entries from a factory ledger into savings data."""
    result = {
        "available": False,
        "jobs": 0,
        "sends": 0,
        "tokens_raw_total": 0,
        "tokens_sent_total": 0,
        "saved_tokens": 0,
        "per_job": [],
    }
    if not path or not os.path.exists(path):
        result["reason"] = "ledger not found"
        return result
    per_job = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if entry.get("state") != "tokens":
                continue
            try:
                detail = json.loads(entry.get("detail", ""))
            except ValueError:
                continue
            if not isinstance(detail, dict) or not set(detail) <= _ENTRY_KEYS:
                continue
            job = str(entry.get("job", ""))
            slot = per_job.setdefault(
                job,
                {
                    "job": job,
                    "sends": 0,
                    "tokens_raw": 0,
                    "tokens_sent": 0,
                    "saved_tokens": 0,
                },
            )
            slot["sends"] += 1
            slot["tokens_raw"] += int(detail.get("in_tokens", 0))
            slot["tokens_sent"] += int(detail.get("out_tokens", 0))
            slot["saved_tokens"] += int(detail.get("in_tokens", 0)) - int(
                detail.get("out_tokens", 0)
            )
    if not per_job:
        result["reason"] = "no token entries yet"
        return result
    result["available"] = True
    result["jobs"] = len(per_job)
    result["sends"] = sum(slot["sends"] for slot in per_job.values())
    result["tokens_raw_total"] = sum(slot["tokens_raw"] for slot in per_job.values())
    result["tokens_sent_total"] = sum(slot["tokens_sent"] for slot in per_job.values())
    result["saved_tokens"] = sum(slot["saved_tokens"] for slot in per_job.values())
    result["per_job"] = sorted(per_job.values(), key=lambda slot: slot["job"])
    return result
