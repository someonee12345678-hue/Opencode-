"""Append-only routing metadata and privacy classes; never write task content or exception messages."""

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


class Ledger:
    def __init__(self, path):
        self.path = Path(path)

    def append(self, *, event, lane, kind, privacy="unknown", error, next_action,
               reference=None, occurred_at=None, measurement=None, runner_up=None, task_type=None):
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
        if task_type is not None:
            from panel.task_types import TASK_TYPES
            if task_type not in TASK_TYPES:
                raise ValueError("invalid task type")
            record["task_type"] = task_type
        if event == "decision":
            record.update(decision_id=str(uuid4()), runner_up=runner_up,
                          reason_code=error or next_action or "unspecified")
        if reference is not None:
            record["reference"] = reference
        if measurement is not None:
            if event != "lane_measurement" or not isinstance(measurement, dict):
                raise ValueError("measurements are only valid on lane measurement events")
            expected = {
                "duration_seconds", "reported_tokens", "reported_requests", "retries",
            }
            if set(measurement) != expected:
                raise ValueError("invalid measurement fields")
            cleaned = {}
            for name, value in measurement.items():
                if value == "unknown":
                    cleaned[name] = value
                    continue
                if name == "duration_seconds":
                    if (isinstance(value, bool) or not isinstance(value, (int, float))
                            or not math.isfinite(value) or value < 0):
                        raise ValueError("invalid measurement value")
                    cleaned[name] = float(value)
                else:
                    if type(value) is not int or value < 0:
                        raise ValueError("invalid measurement value")
                    cleaned[name] = value
            record["measurement"] = cleaned
        with self.path.open("a", encoding="utf-8") as output:
            output.write(json.dumps(record, ensure_ascii=True) + "\n")

    def decisions(self, *, limit=100):
        from collections import deque

        records = deque(maxlen=limit)
        try:
            with self.path.open(encoding="utf-8") as source:
                for line in source:
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if (isinstance(record, dict) and record.get("event") == "decision"
                            and record.get("decision_id") and record.get("privacy") == "public"):
                        records.append(record)
        except FileNotFoundError:
            pass
        return list(reversed(records))

    def limit_observed(self, lane, kind, error, *, reference, occurred_at=None):
        """Retain only recognized provider limit codes, never raw exception text."""
        from panel.register import LIMIT_ERRORS, validate_limits_v2
        if error not in LIMIT_ERRORS or type(error) not in {str, int}:
            raise ValueError("unrecognized limit error")
        stamp = occurred_at or datetime.now(timezone.utc).isoformat()
        entry = {"kind": "requests", "value": None, "window": None,
                 "reset_rule": "unknown", "error": error,
                 "source": "measured: ledger/" + reference,
                 "confidence": "high", "role": "wall", "observed_at": stamp}
        validate_limits_v2([entry])
        record = {"time": stamp, "event": "limit_observed", "lane": lane,
                  "kind": kind, "privacy": "unknown", "error": error,
                  "next": "reconcile_allowance", "reference": reference,
                  "limit_entry": entry}
        with self.path.open("a", encoding="utf-8") as output:
            output.write(json.dumps(record, ensure_ascii=True) + "\n")

    def allowance_records(self, lane, now):
        """Read local evidence only; damaged/incomplete logs are not zero usage."""
        try:
            records = []
            with self.path.open(encoding="utf-8") as source:
                for line in source:
                    item = json.loads(line)
                    if item.get("lane") != lane or item.get("event") not in {
                            "lane_measurement", "limit_observed"}:
                        continue
                    stamp = datetime.fromisoformat(item["time"].replace("Z", "+00:00"))
                    if stamp.tzinfo is None or stamp > now:
                        return None
                    records.append((stamp, item))
            return records
        except (OSError, UnicodeError, TypeError, ValueError, KeyError, AttributeError):
            return None
