"""Validation for the adapter/1 task envelope."""

import json
from datetime import datetime
from uuid import UUID


KINDS = frozenset({"chat", "code", "scrape", "health", "control", "report"})
TASK_TYPES = frozenset(f"T{number}" for number in range(1, 13))
FIELDS = frozenset({
    "version", "id", "kind", "target", "privacy", "payload", "payload_ref",
    "priority", "idempotency_key", "deadline", "approval", "reply_to", "created",
})
PHONE_HEARTBEAT_FIELDS = frozenset({"battery", "charging", "wifi"})


def validate_phone_heartbeat_fields(heartbeat):
    """Validate optional phone telemetry without inventing unknown readings."""
    if "battery" in heartbeat:
        battery = heartbeat["battery"]
        if type(battery) is not int or not 0 <= battery <= 100:
            raise ValueError("battery must be an integer percentage")
    for field in ("charging", "wifi"):
        if field in heartbeat and type(heartbeat[field]) is not bool:
            raise ValueError(f"{field} must be a boolean")


def _timestamp(value):
    if not isinstance(value, str):
        raise ValueError("timestamp must be an ISO-8601 string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("invalid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None:
        raise ValueError("timestamp must include a timezone")


def validate(envelope):
    """Validate an envelope; return it unchanged or raise ValueError."""
    if not isinstance(envelope, dict) or set(envelope) - (FIELDS | {"sig", "parent_id", "task_type"}):
        raise ValueError("invalid envelope fields")
    if "task_type" in envelope and (not isinstance(envelope["task_type"], str)
                                    or envelope["task_type"] not in TASK_TYPES):
        raise ValueError("invalid task type")
    if FIELDS - set(envelope):
        raise ValueError("missing envelope fields")
    if envelope["version"] != "adapter/1":
        raise ValueError("unknown adapter version")
    for field in ("id", "idempotency_key"):
        try:
            UUID(envelope[field])
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError(f"{field} must be a UUID") from exc
    if envelope.get("parent_id") is not None:
        try:
            UUID(envelope["parent_id"])
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("parent_id must be a UUID or null") from exc
        if envelope["parent_id"] == envelope["id"]:
            raise ValueError("job cannot be its own parent")
    for field, choices in (
        ("kind", KINDS),
        ("target", {"panel", "laptop", "phone", "any"}),
        ("privacy", {"kid", "micah", "public"}),
        ("approval", {"none", "panel", "micah"}),
        ("reply_to", {"queue", "webhook", "issue"}),
    ):
        if not isinstance(envelope[field], str) or envelope[field] not in choices:
            raise ValueError(f"invalid {field}")
    if envelope["privacy"] == "kid" and envelope["target"] != "laptop":
        raise ValueError("kid jobs must target the laptop")
    if envelope["kind"] == "control" and not envelope.get("sig"):
        raise ValueError("control jobs must be signed")
    if "sig" in envelope and (not isinstance(envelope["sig"], str) or not envelope["sig"]):
        raise ValueError("invalid signature")
    if not isinstance(envelope["payload"], dict):
        raise ValueError("payload must be an object")
    if envelope["payload_ref"] is not None and (
        not isinstance(envelope["payload_ref"], str) or not envelope["payload_ref"]
    ):
        raise ValueError("invalid payload reference")
    try:
        size = len(json.dumps(envelope["payload"], ensure_ascii=False, allow_nan=False).encode("utf-8"))
    except (TypeError, ValueError, UnicodeError) as exc:
        raise ValueError("payload must be JSON") from exc
    if size > 64 * 1024:
        raise ValueError("payload exceeds 64 KB; use a reference")
    if not isinstance(envelope["priority"], int) or isinstance(envelope["priority"], bool):
        raise ValueError("priority must be an integer")
    _timestamp(envelope["created"])
    if envelope["deadline"] is not None:
        _timestamp(envelope["deadline"])
    return envelope
