"""Job slips: capture owner words, review a plain card, and require agreement."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import hmac
import json
import math
import sqlite3
import time
from typing import Any, Callable, Iterator
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from panel.botlog import sanitize_text

SLIP_SCHEMA = "job-slip/1"
ERROR_SCHEMA = "error/1"

VALID_PRIVACY = frozenset({"public", "private", "family", "legal"})
ALLOWED_CHANGE_KEYS = frozenset(
    {"goal", "will_do", "wont_do", "done_when", "examples", "limits"}
)
ALLOWED_LIMIT_KEYS = frozenset({"usd", "minutes", "repair_rounds"})
EXAMPLE_KEYS = frozenset({"given", "press", "expect"})
VALID_ERROR_CODES = frozenset(
    {"MISSING_INFO", "NOT_AGREED", "LIMIT_REACHED", "STOPPED", "BAD_ANSWER_FORMAT"}
)

DEFAULT_LIMITS = {"usd": 0.25, "minutes": 30, "repair_rounds": 2}

MAX_OWNER_WORDS_LEN = 6000
MAX_GOAL_LEN = 500
MAX_ITEM_LEN = 300
MAX_LIST_ITEMS = 20
MAX_EXAMPLES = 10
MAX_EXAMPLE_FIELDS = 20
MAX_LABEL_LEN = 120
MAX_VALUE_LEN = 300
MAX_LIST_LIMIT = 100

VANCOUVER_TZ = ZoneInfo("America/Vancouver")

_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS job_slips (
    job_id TEXT PRIMARY KEY,
    day_key TEXT NOT NULL,
    seq INTEGER NOT NULL,
    replaces TEXT UNIQUE,
    agreed_at TEXT,
    slip_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(day_key, seq)
)
"""


def make_error(
    code: str,
    plain: str,
    *,
    step: int = 2,
    tried: list[str] | None = None,
    next_action: str = "ask",
    retry_at: str | None = None,
) -> dict[str, Any]:
    """Build a standard error/1 payload with a safe plain-English sentence."""
    safe_code = code if code in VALID_ERROR_CODES else "STOPPED"
    return {
        "schema": ERROR_SCHEMA,
        "code": safe_code,
        "step": step,
        "plain": plain,
        "tried": list(tried) if tried is not None else [],
        "next": next_action,
        "retry_at": retry_at,
    }


class SlipError(Exception):
    """Structured error carrying an HTTP status and an error/1 body."""

    def __init__(
        self,
        status: int,
        code: str,
        plain: str,
        *,
        step: int = 2,
        next_action: str = "ask",
        retry_at: str | None = None,
    ) -> None:
        super().__init__(plain)
        self.status = status
        self.code = code
        self.plain = plain
        self.step = step
        self.next_action = next_action
        self.retry_at = retry_at

    def to_dict(self) -> dict[str, Any]:
        return make_error(
            self.code,
            self.plain,
            step=self.step,
            next_action=self.next_action,
            retry_at=self.retry_at,
        )


def _utc_iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _vancouver_day(ts: float) -> str:
    return (
        datetime.fromtimestamp(ts, tz=timezone.utc)
        .astimezone(VANCOUVER_TZ)
        .strftime("%Y%m%d")
    )


def _has_secret(text: str) -> bool:
    cleaned, marks = sanitize_text(text)
    return marks > 0 or cleaned != text


def _is_real_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _is_real_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _compute_missing(slip: dict[str, Any]) -> list[str]:
    missing: list[str] = []
    if not isinstance(slip.get("goal"), str) or not slip["goal"].strip():
        missing.append("goal")
    if not isinstance(slip.get("will_do"), list) or len(slip["will_do"]) == 0:
        missing.append("will_do")
    if not isinstance(slip.get("done_when"), list) or len(slip["done_when"]) == 0:
        missing.append("done_when")
    if not isinstance(slip.get("examples"), list) or len(slip["examples"]) == 0:
        missing.append("examples")
    return missing


def slip_fingerprint(slip: dict[str, Any]) -> str:
    """SHA-256 of the slip JSON with sorted keys, excluding agreed_at."""
    payload = {key: value for key, value in slip.items() if key != "agreed_at"}
    encoded = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _validate_goal(value: Any) -> str:
    if not isinstance(value, str):
        raise SlipError(400, "BAD_ANSWER_FORMAT", "The goal must be text.")
    if _has_secret(value):
        raise SlipError(
            400,
            "STOPPED",
            "The goal looks like it holds a password or key.",
        )
    cleaned = value.strip()
    if len(cleaned) > MAX_GOAL_LEN:
        raise SlipError(
            400,
            "LIMIT_REACHED",
            f"The goal is too long. Keep it under {MAX_GOAL_LEN} characters.",
        )
    return cleaned


def _validate_string_list(name: str, value: Any) -> list[str]:
    if not isinstance(value, list):
        raise SlipError(400, "BAD_ANSWER_FORMAT", f"Field {name} must be a list.")
    if len(value) > MAX_LIST_ITEMS:
        raise SlipError(
            400,
            "LIMIT_REACHED",
            f"A list can have at most {MAX_LIST_ITEMS} lines.",
        )
    result: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                "Every line in a list must be text.",
            )
        if _has_secret(item):
            raise SlipError(
                400,
                "STOPPED",
                "A line looks like it holds a password or key.",
            )
        cleaned = item.strip()
        if not cleaned:
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                "List lines cannot be blank.",
            )
        if len(cleaned) > MAX_ITEM_LEN:
            raise SlipError(
                400,
                "LIMIT_REACHED",
                f"Each list line must stay under {MAX_ITEM_LEN} characters.",
            )
        result.append(cleaned)
    return result


def _validate_kv_map(
    raw: Any,
    *,
    field_name: str,
    allow_empty_value: bool,
) -> dict[str, str]:
    if not isinstance(raw, dict):
        raise SlipError(
            400,
            "BAD_ANSWER_FORMAT",
            f"Example {field_name} must be a map of names and values.",
        )
    if len(raw) == 0:
        raise SlipError(
            400,
            "BAD_ANSWER_FORMAT",
            f"Each example needs at least one {field_name} entry.",
        )
    if len(raw) > MAX_EXAMPLE_FIELDS:
        raise SlipError(
            400,
            "LIMIT_REACHED",
            f"Each example can have at most {MAX_EXAMPLE_FIELDS} {field_name} rows.",
        )
    cleaned: dict[str, str] = {}
    for key, val in raw.items():
        if not isinstance(key, str) or not isinstance(val, str):
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                f"Example {field_name} names and values must be text.",
            )
        if _has_secret(key) or _has_secret(val):
            raise SlipError(
                400,
                "STOPPED",
                "An example looks like it holds a password or key.",
            )
        k_clean = key.strip()
        v_clean = val.strip()
        if not k_clean:
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                f"Every {field_name} row needs a field name.",
            )
        if len(k_clean) > MAX_LABEL_LEN:
            raise SlipError(
                400,
                "LIMIT_REACHED",
                f"Field names must stay under {MAX_LABEL_LEN} characters.",
            )
        if not allow_empty_value and not v_clean:
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                f"Every {field_name} row needs a value.",
            )
        if len(v_clean) > MAX_VALUE_LEN:
            raise SlipError(
                400,
                "LIMIT_REACHED",
                f"Example values must stay under {MAX_VALUE_LEN} characters.",
            )
        if k_clean in cleaned:
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                "Two rows in an example have the same name. Give each its own name.",
            )
        cleaned[k_clean] = v_clean
    return cleaned


def _validate_examples(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise SlipError(400, "BAD_ANSWER_FORMAT", "Examples must be a list.")
    if len(value) > MAX_EXAMPLES:
        raise SlipError(
            400,
            "LIMIT_REACHED",
            f"You can add at most {MAX_EXAMPLES} examples.",
        )
    cleaned_examples: list[dict[str, Any]] = []
    for item in value:
        if not isinstance(item, dict):
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                "Each example must have given, press, and expect.",
            )
        if set(item.keys()) != EXAMPLE_KEYS:
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                "Each example must have only given, press, and expect.",
            )
        given = _validate_kv_map(
            item["given"], field_name="given", allow_empty_value=True
        )
        press_raw = item["press"]
        if not isinstance(press_raw, str):
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                "The button to press must be text.",
            )
        if _has_secret(press_raw):
            raise SlipError(
                400,
                "STOPPED",
                "An example looks like it holds a password or key.",
            )
        press = press_raw.strip()
        if not press:
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                "Each example needs a button to press.",
            )
        if len(press) > MAX_LABEL_LEN:
            raise SlipError(
                400,
                "LIMIT_REACHED",
                f"Button names must stay under {MAX_LABEL_LEN} characters.",
            )
        expect = _validate_kv_map(
            item["expect"], field_name="expect", allow_empty_value=False
        )
        cleaned_examples.append({"given": given, "press": press, "expect": expect})
    return cleaned_examples


def _validate_limits(value: Any, base: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(value, dict) or len(value) == 0:
        raise SlipError(400, "BAD_ANSWER_FORMAT", "Limits must be a non-empty object.")
    unknown = set(value.keys()) - ALLOWED_LIMIT_KEYS
    if unknown:
        raise SlipError(400, "BAD_ANSWER_FORMAT", "Limits has an unknown field.")
    merged = dict(base)
    if "usd" in value:
        raw_usd = value["usd"]
        if not _is_real_number(raw_usd):
            raise SlipError(400, "BAD_ANSWER_FORMAT", "Dollar limit must be a number.")
        usd = float(raw_usd)
        if usd <= 0 or usd > 1.0:
            raise SlipError(
                400,
                "LIMIT_REACHED",
                "Dollar limit must be above 0 and at most 1.",
            )
        merged["usd"] = usd
    if "minutes" in value:
        raw_minutes = value["minutes"]
        if not _is_real_int(raw_minutes):
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                "Minutes limit must be a whole number.",
            )
        if raw_minutes < 1 or raw_minutes > 60:
            raise SlipError(
                400,
                "LIMIT_REACHED",
                "Minutes limit must be between 1 and 60.",
            )
        merged["minutes"] = raw_minutes
    if "repair_rounds" in value:
        raw_rounds = value["repair_rounds"]
        if not _is_real_int(raw_rounds):
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                "Repair rounds must be a whole number.",
            )
        if raw_rounds < 0 or raw_rounds > 2:
            raise SlipError(
                400,
                "LIMIT_REACHED",
                "Repair rounds must be between 0 and 2.",
            )
        merged["repair_rounds"] = raw_rounds
    return merged


def _missing_plain_message(missing: list[str]) -> str:
    if missing == ["examples"]:
        return "The slip still needs an example."
    labels = {
        "goal": "what it will be",
        "will_do": "what it will do",
        "done_when": "when it is done",
        "examples": "an example",
    }
    names = [labels.get(item, item) for item in missing]
    if len(names) == 1:
        return f"The slip still needs {names[0]}."
    return "The slip still needs " + ", ".join(names[:-1]) + " and " + names[-1] + "."


class JobSlips:
    """Stores, validates, versions, and approves job slips inside JobStore."""

    def __init__(
        self,
        job_store: Any,
        open_log: Callable[[], Any],
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._job_store = job_store
        self._open_log = open_log
        self._clock = clock
        with self._job_store._lock, self._job_store.db:
            self._job_store.db.execute(_CREATE_TABLE_SQL)

    @contextmanager
    def _change(self) -> Iterator[None]:
        """One change at a time, also when another program has the same database open."""
        with self._job_store._lock, self._job_store.db:
            self._job_store.db.execute("BEGIN IMMEDIATE")
            yield

    def _write_log(
        self,
        *,
        text: str,
        legal: bool,
        corr_id: str | None = None,
        step: int = 1,
    ) -> None:
        log = None
        try:
            log = self._open_log()
            log.add_message(
                source="panel",
                conversation="job-slips",
                author="micah",
                role="user",
                text=text,
                ts_utc=_utc_iso(self._clock()),
                legal=legal,
                corr_id=corr_id,
            )
        except Exception as exc:
            raise SlipError(
                503,
                "STOPPED",
                "Could not write to the log. Nothing was saved.",
                step=step,
                next_action="retry",
            ) from exc
        finally:
            if log is not None:
                try:
                    log.close()
                except Exception:
                    pass

    def _next_job_id_locked(self, now_ts: float) -> tuple[str, str, int]:
        day_key = _vancouver_day(now_ts)
        row = self._job_store.db.execute(
            "SELECT COALESCE(MAX(seq), 0) FROM job_slips WHERE day_key = ?",
            (day_key,),
        ).fetchone()
        next_seq = int(row[0]) + 1
        return f"job-{day_key}-{next_seq:04d}", day_key, next_seq

    def _wrap(self, slip: dict[str, Any]) -> dict[str, Any]:
        return {"slip": slip, "fingerprint": slip_fingerprint(slip)}

    def create(self, owner_words: str, privacy: str) -> dict[str, Any]:
        if not isinstance(owner_words, str) or not isinstance(privacy, str):
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                "Send your words and a privacy choice.",
                step=1,
            )
        if privacy not in VALID_PRIVACY:
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                "Choose public, private, family, or legal.",
                step=1,
            )
        try:
            owner_words.encode("utf-8")
        except UnicodeEncodeError:
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                "Your words hold a broken character. Type them again.",
                step=1,
            ) from None
        if not owner_words.strip():
            raise SlipError(
                400,
                "MISSING_INFO",
                "Say what you want to make first.",
                step=1,
            )
        if len(owner_words) > MAX_OWNER_WORDS_LEN:
            raise SlipError(
                400,
                "LIMIT_REACHED",
                "Your message is too long. Keep it under 6,000 characters.",
                step=1,
            )

        is_legal = privacy != "public"
        self._write_log(text=owner_words, legal=is_legal, step=1)

        if _has_secret(owner_words):
            raise SlipError(
                400,
                "STOPPED",
                "Your words look like they hold a password or key. Take it out and try again.",
                step=1,
            )

        if privacy != "public":
            raise SlipError(
                400,
                "STOPPED",
                "Jobs made here are public, so private, family, and legal jobs cannot be made here.",
                step=1,
            )

        try:
            with self._change():
                now_ts = self._clock()
                job_id, day_key, seq = self._next_job_id_locked(now_ts)
                slip: dict[str, Any] = {
                    "schema": SLIP_SCHEMA,
                    "job_id": job_id,
                    "owner_words": owner_words,
                    "goal": "",
                    "will_do": [],
                    "wont_do": [],
                    "done_when": [],
                    "examples": [],
                    "missing": ["goal", "will_do", "done_when", "examples"],
                    "privacy": "public",
                    "limits": dict(DEFAULT_LIMITS),
                    "agreed_at": None,
                    "replaces": None,
                }
                encoded = json.dumps(slip, ensure_ascii=False)
                self._job_store.db.execute(
                    """
                    INSERT INTO job_slips
                        (job_id, day_key, seq, replaces, agreed_at, slip_json, created_at)
                    VALUES (?, ?, ?, NULL, NULL, ?, ?)
                    """,
                    (job_id, day_key, seq, encoded, _utc_iso(now_ts)),
                )
        except SlipError:
            raise
        except Exception as exc:
            raise SlipError(
                503,
                "STOPPED",
                "Could not save the slip right now. Try again.",
                step=1,
                next_action="retry",
            ) from exc

        return self._wrap(slip)

    def change(self, job_id: str, changes: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(job_id, str) or not job_id.strip():
            raise SlipError(400, "BAD_ANSWER_FORMAT", "Slip number is required.")
        if not isinstance(changes, dict) or len(changes) == 0:
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                "Send at least one field to change.",
            )
        unknown = set(changes.keys()) - ALLOWED_CHANGE_KEYS
        if unknown:
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                "That field cannot be changed.",
            )

        validated: dict[str, Any] = {}
        if "goal" in changes:
            validated["goal"] = _validate_goal(changes["goal"])
        if "will_do" in changes:
            validated["will_do"] = _validate_string_list("will_do", changes["will_do"])
        if "wont_do" in changes:
            validated["wont_do"] = _validate_string_list("wont_do", changes["wont_do"])
        if "done_when" in changes:
            validated["done_when"] = _validate_string_list(
                "done_when", changes["done_when"]
            )
        if "examples" in changes:
            validated["examples"] = _validate_examples(changes["examples"])

        try:
            with self._change():
                row = self._job_store.db.execute(
                    "SELECT slip_json FROM job_slips WHERE job_id = ?",
                    (job_id,),
                ).fetchone()
                if row is None:
                    raise SlipError(404, "MISSING_INFO", "That slip was not found.")
                replaced = self._job_store.db.execute(
                    "SELECT 1 FROM job_slips WHERE replaces = ?",
                    (job_id,),
                ).fetchone()
                if replaced is not None:
                    raise SlipError(
                        409,
                        "STOPPED",
                        "This slip was already changed. Open the newest one.",
                    )

                old_slip = json.loads(row[0])
                new_limits = dict(old_slip["limits"])
                if "limits" in changes:
                    new_limits = _validate_limits(changes["limits"], new_limits)

                now_ts = self._clock()
                new_job_id, day_key, seq = self._next_job_id_locked(now_ts)
                new_slip: dict[str, Any] = {
                    "schema": SLIP_SCHEMA,
                    "job_id": new_job_id,
                    "owner_words": old_slip["owner_words"],
                    "goal": validated.get("goal", old_slip["goal"]),
                    "will_do": list(validated.get("will_do", old_slip["will_do"])),
                    "wont_do": list(validated.get("wont_do", old_slip["wont_do"])),
                    "done_when": list(
                        validated.get("done_when", old_slip["done_when"])
                    ),
                    "examples": list(validated.get("examples", old_slip["examples"])),
                    "missing": [],
                    "privacy": old_slip["privacy"],
                    "limits": new_limits,
                    "agreed_at": None,
                    "replaces": job_id,
                }
                new_slip["missing"] = _compute_missing(new_slip)
                encoded = json.dumps(new_slip, ensure_ascii=False)
                self._job_store.db.execute(
                    """
                    INSERT INTO job_slips
                        (job_id, day_key, seq, replaces, agreed_at, slip_json, created_at)
                    VALUES (?, ?, ?, ?, NULL, ?, ?)
                    """,
                    (new_job_id, day_key, seq, job_id, encoded, _utc_iso(now_ts)),
                )
        except SlipError:
            raise
        except sqlite3.IntegrityError as exc:
            raise SlipError(
                409,
                "STOPPED",
                "This slip was already changed. Open the newest one.",
            ) from exc
        except Exception as exc:
            raise SlipError(
                503,
                "STOPPED",
                "Could not save your changes right now. Try again.",
                next_action="retry",
            ) from exc

        return self._wrap(new_slip)

    def agree(self, job_id: str, seen: str) -> dict[str, Any]:
        if not isinstance(job_id, str) or not job_id.strip():
            raise SlipError(400, "BAD_ANSWER_FORMAT", "Slip number is required.")
        if not isinstance(seen, str) or not seen.strip():
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                "A slip fingerprint is required to agree.",
            )

        try:
            with self._change():
                row = self._job_store.db.execute(
                    "SELECT slip_json FROM job_slips WHERE job_id = ?",
                    (job_id,),
                ).fetchone()
                if row is None:
                    raise SlipError(404, "MISSING_INFO", "That slip was not found.")
                replaced = self._job_store.db.execute(
                    "SELECT 1 FROM job_slips WHERE replaces = ?",
                    (job_id,),
                ).fetchone()
                if replaced is not None:
                    raise SlipError(
                        409,
                        "STOPPED",
                        "This slip was already changed. Open the newest one.",
                    )

                slip = json.loads(row[0])
                current_fp = slip_fingerprint(slip)
                if not hmac.compare_digest(seen, current_fp):
                    raise SlipError(
                        409,
                        "NOT_AGREED",
                        "This slip changed since you opened it. Check it again.",
                    )

                missing = _compute_missing(slip)
                if missing or not slip.get("examples"):
                    raise SlipError(
                        400,
                        "MISSING_INFO",
                        _missing_plain_message(missing or ["examples"]),
                    )

                if slip.get("agreed_at") is not None:
                    return {"slip": slip, "fingerprint": current_fp}

                self._write_log(
                    text=f"Agreed to slip {job_id} (fingerprint {current_fp})",
                    legal=(slip.get("privacy") != "public"),
                    corr_id=job_id,
                    step=2,
                )

                agreed_at = _utc_iso(self._clock())
                slip["agreed_at"] = agreed_at
                encoded = json.dumps(slip, ensure_ascii=False)
                self._job_store.db.execute(
                    "UPDATE job_slips SET agreed_at = ?, slip_json = ? WHERE job_id = ?",
                    (agreed_at, encoded, job_id),
                )
        except SlipError:
            raise
        except Exception as exc:
            raise SlipError(
                503,
                "STOPPED",
                "Could not save your agreement right now. Try again.",
                next_action="retry",
            ) from exc

        return {"slip": slip, "fingerprint": current_fp}

    def can_start(self, job_id: str) -> bool:
        if not isinstance(job_id, str) or not job_id.strip():
            return False
        try:
            with self._job_store._lock:
                row = self._job_store.db.execute(
                    "SELECT slip_json FROM job_slips WHERE job_id = ?",
                    (job_id,),
                ).fetchone()
                if row is None:
                    return False
                replaced = self._job_store.db.execute(
                    "SELECT 1 FROM job_slips WHERE replaces = ?",
                    (job_id,),
                ).fetchone()
                if replaced is not None:
                    return False
                slip = json.loads(row[0])
        except Exception:
            return False

        if not isinstance(slip, dict):
            return False
        if slip.get("schema") != SLIP_SCHEMA or slip.get("job_id") != job_id:
            return False
        if slip.get("privacy") != "public":
            return False
        agreed_at = slip.get("agreed_at")
        if not isinstance(agreed_at, str) or not agreed_at.strip():
            return False
        if slip.get("missing") != [] or _compute_missing(slip) != []:
            return False
        examples = slip.get("examples")
        if not isinstance(examples, list) or len(examples) == 0:
            return False
        return True

    def get(self, job_id: str) -> dict[str, Any] | None:
        if not isinstance(job_id, str) or not job_id.strip():
            return None
        try:
            with self._job_store._lock:
                row = self._job_store.db.execute(
                    "SELECT slip_json FROM job_slips WHERE job_id = ?",
                    (job_id,),
                ).fetchone()
        except Exception as exc:
            raise SlipError(
                503,
                "STOPPED",
                "Could not read slips right now. Try again.",
                next_action="retry",
            ) from exc
        if row is None:
            return None
        slip = json.loads(row[0])
        return self._wrap(slip)

    def newest(self, limit: int = 20) -> list[dict[str, Any]]:
        if not _is_real_int(limit) or limit < 1 or limit > MAX_LIST_LIMIT:
            raise SlipError(
                400,
                "BAD_ANSWER_FORMAT",
                f"Limit must be a whole number between 1 and {MAX_LIST_LIMIT}.",
            )
        try:
            with self._job_store._lock:
                rows = self._job_store.db.execute(
                    """
                    SELECT s.slip_json
                    FROM job_slips s
                    WHERE NOT EXISTS (
                        SELECT 1 FROM job_slips newer WHERE newer.replaces = s.job_id
                    )
                    ORDER BY s.rowid DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
        except Exception as exc:
            raise SlipError(
                503,
                "STOPPED",
                "Could not read slips right now. Try again.",
                next_action="retry",
            ) from exc
        return [self._wrap(json.loads(row[0])) for row in rows]

    def history(self, job_id: str) -> list[dict[str, Any]]:
        if not isinstance(job_id, str) or not job_id.strip():
            return []
        try:
            with self._job_store._lock:
                row = self._job_store.db.execute(
                    "SELECT slip_json FROM job_slips WHERE job_id = ?",
                    (job_id,),
                ).fetchone()
                if row is None:
                    return []

                current = json.loads(row[0])
                seen_ids: set[str] = {current["job_id"]}

                # Walk back to the first slip in the chain.
                root = current
                while root.get("replaces"):
                    parent_id = root["replaces"]
                    if parent_id in seen_ids:
                        break
                    parent_row = self._job_store.db.execute(
                        "SELECT slip_json FROM job_slips WHERE job_id = ?",
                        (parent_id,),
                    ).fetchone()
                    if parent_row is None:
                        break
                    root = json.loads(parent_row[0])
                    seen_ids.add(root["job_id"])

                # Walk forward from first to last.
                chain: list[dict[str, Any]] = [self._wrap(root)]
                visited_forward: set[str] = {root["job_id"]}
                cursor_id = root["job_id"]
                while True:
                    next_row = self._job_store.db.execute(
                        "SELECT slip_json FROM job_slips WHERE replaces = ?",
                        (cursor_id,),
                    ).fetchone()
                    if next_row is None:
                        break
                    nxt = json.loads(next_row[0])
                    nxt_id = nxt["job_id"]
                    if nxt_id in visited_forward:
                        break
                    visited_forward.add(nxt_id)
                    chain.append(self._wrap(nxt))
                    cursor_id = nxt_id
        except Exception as exc:
            raise SlipError(
                503,
                "STOPPED",
                "Could not read slip history right now. Try again.",
                next_action="retry",
            ) from exc
        return chain

    def handle(
        self,
        method: str,
        path: str,
        body: Any = None,
    ) -> tuple[int, dict[str, Any]]:
        try:
            if not isinstance(method, str) or not isinstance(path, str):
                raise SlipError(
                    400,
                    "BAD_ANSWER_FORMAT",
                    "Request method and address must be text.",
                    step=1,
                )
            verb = method.upper()
            parsed = urlsplit(path)
            route = parsed.path
            parts = [segment for segment in route.split("/") if segment]

            # /v1/slips
            if parts == ["v1", "slips"]:
                if verb == "GET":
                    query = parse_qs(parsed.query, keep_blank_values=True)
                    extra_q = set(query.keys()) - {"limit"}
                    if extra_q:
                        raise SlipError(
                            400,
                            "BAD_ANSWER_FORMAT",
                            "Unknown option in address.",
                            step=1,
                        )
                    limit = 20
                    if "limit" in query:
                        if len(query["limit"]) != 1:
                            raise SlipError(
                                400,
                                "BAD_ANSWER_FORMAT",
                                "Limit must be one whole number.",
                                step=1,
                            )
                        raw_limit = query["limit"][0]
                        if not raw_limit.isdigit():
                            raise SlipError(
                                400,
                                "BAD_ANSWER_FORMAT",
                                "Limit must be a whole number.",
                                step=1,
                            )
                        limit = int(raw_limit)
                    return 200, {"slips": self.newest(limit=limit)}

                if verb == "POST":
                    if not isinstance(body, dict):
                        raise SlipError(
                            400,
                            "BAD_ANSWER_FORMAT",
                            "Send a JSON object with your words and privacy choice.",
                            step=1,
                        )
                    if set(body.keys()) != {"owner_words", "privacy"}:
                        raise SlipError(
                            400,
                            "BAD_ANSWER_FORMAT",
                            "Send only owner_words and privacy.",
                            step=1,
                        )
                    created = self.create(body["owner_words"], body["privacy"])
                    return 201, created

                return 405, make_error(
                    "BAD_ANSWER_FORMAT",
                    "That action is not allowed here.",
                    step=1,
                )

            # /v1/slips/<job_id>
            if len(parts) == 3 and parts[0] == "v1" and parts[1] == "slips":
                job_id = parts[2]
                if verb == "GET":
                    item = self.get(job_id)
                    if item is None:
                        raise SlipError(404, "MISSING_INFO", "That slip was not found.")
                    chain = self.history(job_id)
                    return 200, {
                        "slip": item["slip"],
                        "fingerprint": item["fingerprint"],
                        "history": chain,
                    }
                return 405, make_error(
                    "BAD_ANSWER_FORMAT",
                    "That action is not allowed here.",
                    step=1,
                )

            # /v1/slips/<job_id>/change or /v1/slips/<job_id>/agree
            if (
                len(parts) == 4
                and parts[0] == "v1"
                and parts[1] == "slips"
                and parts[3] in {"change", "agree"}
            ):
                job_id = parts[2]
                action = parts[3]
                if verb != "POST":
                    return 405, make_error(
                        "BAD_ANSWER_FORMAT",
                        "That action is not allowed here.",
                        step=1,
                    )
                if not isinstance(body, dict):
                    raise SlipError(
                        400,
                        "BAD_ANSWER_FORMAT",
                        "Send a JSON object.",
                        step=2,
                    )
                if action == "change":
                    if set(body.keys()) != {"changes"}:
                        raise SlipError(
                            400,
                            "BAD_ANSWER_FORMAT",
                            "Send only changes.",
                            step=2,
                        )
                    updated = self.change(job_id, body["changes"])
                    return 201, updated

                if set(body.keys()) != {"seen"}:
                    raise SlipError(
                        400,
                        "BAD_ANSWER_FORMAT",
                        "Send only seen.",
                        step=2,
                    )
                agreed = self.agree(job_id, body["seen"])
                return 200, agreed

            return 404, make_error(
                "MISSING_INFO",
                "That address was not found.",
                step=1,
            )
        except SlipError as err:
            return err.status, err.to_dict()
        except Exception:
            return 503, make_error(
                "STOPPED",
                "Something went wrong with storage. Try again.",
                step=2,
                next_action="retry",
            )
