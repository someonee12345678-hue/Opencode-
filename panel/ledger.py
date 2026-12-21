"""Append-only routing metadata and privacy classes; never write task content or exception messages."""

import json
from datetime import datetime, timezone
from pathlib import Path


class Ledger:
    def __init__(self, path):
        self.path = Path(path)

    def append(self, *, event, lane, kind, privacy="unknown", error, next_action,
               reference=None, occurred_at=None):
        if occurred_at is None:
            timestamp = datetime.now(timezone.utc).isoformat()
        else:
            if not isinstance(occurred_at, str):
                raise ValueError("event time must be an ISO-8601 string")
            try:
                parsed = datetime.fromisoformat(occurred_at.replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError("event time must be an ISO-8601 string") from exc
            if parsed.tzinfo is None:
                raise ValueError("event time must include a timezone")
            timestamp = parsed.astimezone(timezone.utc).isoformat()
        record = {
            "time": timestamp,
            "event": event,
            "lane": lane,
            "kind": kind,
            "privacy": privacy,
            "error": error,
            "next": next_action,
        }
        if reference is not None:
            record["reference"] = reference
        with self.path.open("a", encoding="utf-8") as output:
            output.write(json.dumps(record, ensure_ascii=True) + "\n")
