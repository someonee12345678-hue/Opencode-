"""Append-only routing metadata and privacy classes; never write task content or exception messages."""

import json
from datetime import datetime, timezone
from pathlib import Path


class Ledger:
    def __init__(self, path):
        self.path = Path(path)

    def append(self, *, event, lane, kind, privacy="unknown", error, next_action):
        record = {
            "time": datetime.now(timezone.utc).isoformat(),
            "event": event,
            "lane": lane,
            "kind": kind,
            "privacy": privacy,
            "error": error,
            "next": next_action,
        }
        with self.path.open("a", encoding="utf-8") as output:
            output.write(json.dumps(record, ensure_ascii=True) + "\n")
