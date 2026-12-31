"""Master conversation log store backed by one SQLite file and daily JSONL mirrors.

Part 0 of #744 (issue #796). Pure Python standard library only.
Storage lives behind one plain Python class (:class:`BotLogStore`) so jobs
#760-#764 can build on it without creating a second store.
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import sqlite3
import subprocess
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping, Sequence
from zoneinfo import ZoneInfo

try:
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    fcntl = None  # type: ignore[assignment]

from panel.botlog.chain import (
    GENESIS_HASH,
    ChainFailure,
    ChainVerificationResult,
    compute_row_hash,
    verify_all_chains,
)
from panel.botlog.redact import sanitize_text
from panel.botlog.schema import (
    MESSAGE_COLUMNS,
    SCHEMA_SQL,
    VALID_BADGES,
    VALID_NODE_KINDS,
    VALID_NODE_STATES,
    VALID_TAGS,
)

VANCOUVER_TZ = ZoneInfo("America/Vancouver")
DEFAULT_DB_FILENAME = "botlog.sqlite"
LOCK_FILENAME = ".botlog.lock"
BUSY_TIMEOUT_MS = 30_000
_SOURCE_CODE_RE = re.compile(r"[^A-Za-z0-9]+")
_PROCESS_LOCKS_GUARD = threading.Lock()
_PROCESS_LOCKS: dict[Path, threading.RLock] = {}


def _get_thread_lock(path: Path) -> threading.RLock:
    resolved = path.resolve()
    with _PROCESS_LOCKS_GUARD:
        lock = _PROCESS_LOCKS.get(resolved)
        if lock is None:
            lock = threading.RLock()
            _PROCESS_LOCKS[resolved] = lock
        return lock


def resolve_botlog_dir(botlog_dir: str | Path | None = None) -> Path:
    """Resolve the botlog directory from explicit arg, ``BOTLOG_DIR`` env, or ``~/botlog``."""
    if botlog_dir is not None and str(botlog_dir).strip():
        return Path(botlog_dir).expanduser()
    env_dir = os.environ.get("BOTLOG_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser()
    return Path.home() / "botlog"


def is_legal_blocked(*, lane: str | None = None, public: bool = False) -> bool:
    """Return True when ``legal=1`` rows must never be returned (DeepSeek or public)."""
    if public:
        return True
    if lane is not None and "deepseek" in str(lane).lower():
        return True
    return False


def _normalize_source_code(source: str) -> str:
    cleaned = _SOURCE_CODE_RE.sub("", source or "").upper()
    return (cleaned[:12] or "UNK")


def _clean_text_field(value: str | None) -> tuple[str | None, int]:
    if value is None:
        return None, 0
    return sanitize_text(str(value))


def _parse_timestamps(ts_utc: str | datetime | None) -> tuple[str, str, str]:
    """Return ``(ts_utc_iso, ts_vancouver_iso, vancouver_yyyy_mm_dd)``."""
    if ts_utc is None:
        dt = datetime.now(timezone.utc)
    elif isinstance(ts_utc, datetime):
        dt = ts_utc if ts_utc.tzinfo is not None else ts_utc.replace(tzinfo=timezone.utc)
    elif isinstance(ts_utc, str):
        raw = ts_utc.strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
    else:
        raise ValueError("ts_utc must be an ISO-8601 string, datetime, or None")

    dt_utc = dt.astimezone(timezone.utc)
    dt_van = dt_utc.astimezone(VANCOUVER_TZ)
    return dt_utc.isoformat(), dt_van.isoformat(), dt_van.strftime("%Y-%m-%d")


def _row_to_message(row: sqlite3.Row) -> dict[str, Any]:
    return {col: row[col] for col in MESSAGE_COLUMNS}


def _escape_fts_query(query: str) -> str:
    tokens = [tok for tok in re.split(r"\s+", query.strip()) if tok]
    if not tokens:
        return '""'
    return " ".join('"' + tok.replace('"', '""') + '"' for tok in tokens)


def _split_lf_lines(content: str) -> list[str]:
    """Split JSONL text strictly on ``\\n`` (never U+2028, U+2029, or U+0085)."""
    if not content:
        return []
    if content.endswith("\n"):
        return content[:-1].split("\n")
    return content.split("\n")


class BotLogStore:
    """Single plain Python class for the master conversation log store.

    All tables (``messages``, ``nodes``, ``pointers``, ``tags``, ``summaries``,
    ``changes``) and FTS5 indexes live in one SQLite file (``botlog.sqlite``)
    inside ``botlog_dir`` (default ``$BOTLOG_DIR`` or ``~/botlog``), mirrored
    to one ``YYYY-MM-DD.jsonl`` per Vancouver calendar day and backed by a
    private git repository inside ``botlog_dir``.
    """

    def __init__(
        self,
        botlog_dir: str | Path | None = None,
        *,
        auto_git: bool = True,
    ) -> None:
        self.botlog_dir: Path = resolve_botlog_dir(botlog_dir)
        self.botlog_dir.mkdir(parents=True, exist_ok=True)
        self.db_path: Path = self.botlog_dir / DEFAULT_DB_FILENAME
        self._lock_path: Path = self.botlog_dir / LOCK_FILENAME
        self._thread_lock: threading.RLock = _get_thread_lock(self._lock_path)
        self.auto_git: bool = auto_git

        self._conn = sqlite3.connect(
            str(self.db_path),
            timeout=BUSY_TIMEOUT_MS / 1000.0,
            isolation_level=None,
        )
        self._conn.row_factory = sqlite3.Row
        self._conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS};")
        self._conn.execute("PRAGMA foreign_keys = ON;")
        with self._write_lock():
            self._conn.execute("PRAGMA journal_mode = WAL;")
            self._conn.execute("PRAGMA synchronous = NORMAL;")
            self._conn.executescript(SCHEMA_SQL)

    def close(self) -> None:
        """Close the underlying SQLite connection."""
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def __enter__(self) -> "BotLogStore":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Locking & transaction helpers
    # ------------------------------------------------------------------

    @contextlib.contextmanager
    def _write_lock(self) -> Iterator[None]:
        """Serialize SQLite + daily JSONL + private git writes across threads and processes."""
        with self._thread_lock:
            lock_fh = self._lock_path.open("a+b")
            try:
                if fcntl is not None:
                    fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    if fcntl is not None:
                        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
            finally:
                lock_fh.close()

    @contextlib.contextmanager
    def _read_lock(self) -> Iterator[None]:
        """Acquire a shared lock across processes so verify() sees a consistent SQLite+JSONL snapshot."""
        with self._thread_lock:
            lock_fh = self._lock_path.open("a+b")
            try:
                if fcntl is not None:
                    fcntl.flock(lock_fh.fileno(), fcntl.LOCK_SH)
                try:
                    yield
                finally:
                    if fcntl is not None:
                        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
            finally:
                lock_fh.close()

    @contextlib.contextmanager
    def _write_transaction(self) -> Iterator[None]:
        """Acquire cross-process lock and execute inside SQLite ``BEGIN IMMEDIATE``."""
        with self._write_lock():
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield
            except BaseException:
                if self._conn.in_transaction:
                    self._conn.execute("ROLLBACK")
                raise
            else:
                if self._conn.in_transaction:
                    self._conn.execute("COMMIT")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _next_corr_seq(self, prefix: str, cache: dict[str, int] | None = None) -> int:
        if cache is not None and prefix in cache:
            cache[prefix] += 1
            return cache[prefix]
        row = self._conn.execute(
            "SELECT corr_id FROM messages WHERE corr_id LIKE ? ORDER BY corr_id DESC LIMIT 1",
            (prefix + "%",),
        ).fetchone()
        last_num = 0
        if row is not None:
            suffix = str(row["corr_id"])[len(prefix):]
            if suffix.isdigit():
                last_num = int(suffix)
        next_num = last_num + 1
        if cache is not None:
            cache[prefix] = next_num
        return next_num

    def _last_conversation_hash(self, conversation: str) -> str:
        row = self._conn.execute(
            "SELECT sha256 FROM messages WHERE conversation = ? ORDER BY rowid DESC LIMIT 1",
            (conversation,),
        ).fetchone()
        return str(row["sha256"]) if row is not None else GENESIS_HASH

    def _append_jsonl_batch(self, rows_by_day: Mapping[str, list[dict[str, Any]]]) -> None:
        for day, rows in rows_by_day.items():
            if not rows:
                continue
            jsonl_path = self.botlog_dir / f"{day}.jsonl"
            with jsonl_path.open("a", encoding="utf-8", newline="\n") as fh:
                for row in rows:
                    fh.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
                fh.flush()

    def _prepare_message_row(
        self,
        *,
        source: str,
        conversation: str,
        author: str,
        role: str,
        text: str,
        id: str | None = None,
        parent_id: str | None = None,
        ts_utc: str | datetime | None = None,
        badge: str = "🟢",
        legal: bool = False,
        corr_id: str | None = None,
        prev_hash: str,
        corr_cache: dict[str, int] | None = None,
    ) -> tuple[dict[str, Any], str]:
        if badge not in VALID_BADGES:
            raise ValueError(f"invalid badge {badge!r}; must be one of {VALID_BADGES}")
        if not isinstance(text, str):
            raise TypeError("message text must be a str")

        ts_utc_iso, ts_van_iso, van_day = _parse_timestamps(ts_utc)

        clean_text, marks_text = sanitize_text(text)
        clean_source, marks_source = sanitize_text(str(source))
        clean_conv, marks_conv = sanitize_text(str(conversation))
        clean_author, marks_author = sanitize_text(str(author))
        clean_role, marks_role = sanitize_text(str(role))
        clean_parent, marks_parent = _clean_text_field(parent_id)

        if id is not None:
            clean_id, marks_id = sanitize_text(str(id))
        else:
            clean_id, marks_id = f"msg-{uuid.uuid4().hex[:16]}", 0

        if corr_id is not None:
            clean_corr_id, marks_corr = sanitize_text(str(corr_id))
        else:
            ymd = van_day.replace("-", "")
            source_code = _normalize_source_code(clean_source)
            prefix = f"CORR-{ymd}-{source_code}-"
            seq = self._next_corr_seq(prefix, cache=corr_cache)
            clean_corr_id, marks_corr = f"{prefix}{seq:04d}", 0

        secret_marks = (
            marks_text
            + marks_source
            + marks_conv
            + marks_author
            + marks_role
            + marks_parent
            + marks_id
            + marks_corr
        )
        legal_int = 1 if bool(legal) else 0

        row: dict[str, Any] = {
            "id": clean_id,
            "source": clean_source,
            "conversation": clean_conv,
            "parent_id": clean_parent,
            "author": clean_author,
            "role": clean_role,
            "ts_utc": ts_utc_iso,
            "ts_vancouver": ts_van_iso,
            "corr_id": clean_corr_id,
            "text": clean_text,
            "prev_hash": prev_hash,
            "badge": badge,
            "legal": legal_int,
            "secret_marks": secret_marks,
        }
        row["sha256"] = compute_row_hash(row, prev_hash)
        ordered_row = {col: row[col] for col in MESSAGE_COLUMNS}
        return ordered_row, van_day

    # ------------------------------------------------------------------
    # 0.1 Private git commit inside BOTLOG_DIR
    # ------------------------------------------------------------------

    def _ensure_private_git_exclude(self) -> None:
        exclude_path = self.botlog_dir / ".git" / "info" / "exclude"
        exclude_path.parent.mkdir(parents=True, exist_ok=True)
        existing = exclude_path.read_text(encoding="utf-8") if exclude_path.exists() else ""
        if LOCK_FILENAME not in existing.splitlines():
            sep = "" if (not existing or existing.endswith("\n")) else "\n"
            exclude_path.write_text(f"{existing}{sep}{LOCK_FILENAME}\n", encoding="utf-8")

    def commit_import_run(self, message: str | None = None) -> dict[str, Any]:
        """Commit current botlog state in ``botlog_dir``'s own private git repo."""
        root = str(self.botlog_dir)
        with self._write_lock():
            # Flush WAL into botlog.sqlite so the commit captures a consistent snapshot.
            self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")

            if not (self.botlog_dir / ".git").exists():
                subprocess.run(["git", "-C", root, "init", "-q"], check=True)
                subprocess.run(
                    ["git", "-C", root, "config", "user.name", "botlog"], check=True
                )
                subprocess.run(
                    ["git", "-C", root, "config", "user.email", "botlog@local"], check=True
                )
            self._ensure_private_git_exclude()

            subprocess.run(["git", "-C", root, "add", "-A"], check=True)
            status = subprocess.check_output(
                ["git", "-C", root, "status", "--porcelain"], text=True
            ).strip()

            changed = False
            if status:
                commit_msg = message or f"botlog import {datetime.now(timezone.utc).isoformat()}"
                subprocess.run(
                    ["git", "-C", root, "commit", "-q", "-m", commit_msg], check=True
                )
                changed = True

            head_check = subprocess.run(
                ["git", "-C", root, "rev-parse", "--verify", "HEAD"],
                capture_output=True,
                text=True,
            )
            if head_check.returncode != 0:
                return {"commit": None, "committed_at": None, "changed": False}

            out = subprocess.check_output(
                ["git", "-C", root, "log", "-1", "--format=%H%n%cI"], text=True
            ).splitlines()
            return {
                "commit": out[0] if len(out) > 0 else None,
                "committed_at": out[1] if len(out) > 1 else None,
                "changed": changed,
            }

    # ------------------------------------------------------------------
    # 0.2 Verbatim message capture & idempotent batch import
    # ------------------------------------------------------------------

    def add_message(
        self,
        *,
        source: str,
        conversation: str,
        author: str,
        role: str,
        text: str,
        id: str | None = None,
        parent_id: str | None = None,
        ts_utc: str | datetime | None = None,
        badge: str = "🟢",
        legal: bool = False,
        corr_id: str | None = None,
        commit_git: bool = False,
    ) -> dict[str, Any]:
        """Append one verbatim message atomically to SQLite and its daily JSONL mirror."""
        clean_conv, _ = sanitize_text(str(conversation))
        placeholders = ", ".join("?" for _ in MESSAGE_COLUMNS)
        cols = ", ".join(MESSAGE_COLUMNS)

        with self._write_transaction():
            prev_hash = self._last_conversation_hash(clean_conv)
            row, van_day = self._prepare_message_row(
                source=source,
                conversation=conversation,
                author=author,
                role=role,
                text=text,
                id=id,
                parent_id=parent_id,
                ts_utc=ts_utc,
                badge=badge,
                legal=legal,
                corr_id=corr_id,
                prev_hash=prev_hash,
            )
            self._conn.execute(
                f"INSERT INTO messages ({cols}) VALUES ({placeholders})",
                tuple(row[c] for c in MESSAGE_COLUMNS),
            )
            self._append_jsonl_batch({van_day: [row]})

        if commit_git:
            self.commit_import_run(f"botlog add {row['id']}")
        return row

    def import_messages(
        self,
        records: Iterable[Mapping[str, Any]],
        *,
        commit_git: bool | None = None,
        commit_message: str | None = None,
    ) -> dict[str, Any]:
        """Import a batch of messages idempotently without altering existing order.

        Records whose ``id`` is already stored are kept as originally stored and
        counted in ``skipped``; if the incoming text differs from the stored
        text, the ``id`` is also listed under ``conflicts``.
        When ``commit_git`` is enabled (default ``self.auto_git``), creates one
        commit in ``botlog_dir``'s private git repository for the import run.
        """
        records_list = list(records)
        inserted = 0
        skipped = 0
        conflicts: list[str] = []

        with self._write_transaction():
            existing_texts: dict[str, str] = {
                str(r[0]): str(r[1])
                for r in self._conn.execute("SELECT id, text FROM messages").fetchall()
            }
            last_hashes: dict[str, str] = {
                str(r["conversation"]): str(r["sha256"])
                for r in self._conn.execute(
                    """
                    SELECT m.conversation, m.sha256
                    FROM messages m
                    JOIN (
                        SELECT conversation, MAX(rowid) AS max_rowid
                        FROM messages
                        GROUP BY conversation
                    ) latest ON m.rowid = latest.max_rowid
                    """
                ).fetchall()
            }
            corr_cache: dict[str, int] = {}

            to_insert: list[tuple[Any, ...]] = []
            rows_by_day: dict[str, list[dict[str, Any]]] = {}

            for rec in records_list:
                raw_rec_id = rec.get("id")
                clean_rec_id = (
                    sanitize_text(str(raw_rec_id))[0] if raw_rec_id is not None else None
                )
                if clean_rec_id is not None and clean_rec_id in existing_texts:
                    incoming_text = rec["text"]
                    if not isinstance(incoming_text, str):
                        raise TypeError("message text must be a str")
                    clean_incoming_text, _ = sanitize_text(incoming_text)
                    if clean_incoming_text != existing_texts[clean_rec_id]:
                        if clean_rec_id not in conflicts:
                            conflicts.append(clean_rec_id)
                    skipped += 1
                    continue

                raw_conv = str(rec["conversation"])
                clean_conv, _ = sanitize_text(raw_conv)
                prev_hash = last_hashes.get(clean_conv, GENESIS_HASH)
                row, van_day = self._prepare_message_row(
                    source=str(rec["source"]),
                    conversation=raw_conv,
                    author=str(rec["author"]),
                    role=str(rec["role"]),
                    text=rec["text"],
                    id=str(raw_rec_id) if raw_rec_id is not None else None,
                    parent_id=rec.get("parent_id"),
                    ts_utc=rec.get("ts_utc"),
                    badge=str(rec.get("badge", "🟢")),
                    legal=bool(rec.get("legal", False)),
                    corr_id=rec.get("corr_id"),
                    prev_hash=prev_hash,
                    corr_cache=corr_cache,
                )
                existing_texts[row["id"]] = row["text"]
                last_hashes[clean_conv] = row["sha256"]
                to_insert.append(tuple(row[c] for c in MESSAGE_COLUMNS))
                rows_by_day.setdefault(van_day, []).append(row)
                inserted += 1

            if to_insert:
                placeholders = ", ".join("?" for _ in MESSAGE_COLUMNS)
                cols = ", ".join(MESSAGE_COLUMNS)
                self._conn.executemany(
                    f"INSERT INTO messages ({cols}) VALUES ({placeholders})",
                    to_insert,
                )
                self._append_jsonl_batch(rows_by_day)

        do_git = self.auto_git if commit_git is None else commit_git
        git_info: dict[str, Any] = {"commit": None, "committed_at": None, "changed": False}
        if do_git:
            msg = commit_message or f"botlog import: +{inserted} messages ({skipped} skipped)"
            git_info = self.commit_import_run(msg)

        return {
            "inserted": inserted,
            "skipped": skipped,
            "conflicts": conflicts,
            "total": inserted + skipped,
            "git_commit": git_info["commit"],
            "git_time": git_info["committed_at"],
        }

    def get_message(
        self,
        message_id: str,
        *,
        lane: str | None = None,
        public: bool = False,
    ) -> dict[str, Any] | None:
        """Fetch one message by ID, returning None if missing or blocked by legal rules."""
        row = self._conn.execute(
            "SELECT * FROM messages WHERE id = ?",
            (message_id,),
        ).fetchone()
        if row is None:
            return None
        if row["legal"] and is_legal_blocked(lane=lane, public=public):
            return None
        return _row_to_message(row)

    def list_messages(
        self,
        *,
        conversation: str | None = None,
        source: str | None = None,
        since: str | None = None,
        until: str | None = None,
        limit: int | None = None,
        lane: str | None = None,
        public: bool = False,
    ) -> list[dict[str, Any]]:
        """List messages in exact insertion/chain order, respecting legal isolation."""
        clauses: list[str] = []
        params: list[Any] = []
        if is_legal_blocked(lane=lane, public=public):
            clauses.append("legal = 0")
        if conversation is not None:
            clauses.append("conversation = ?")
            params.append(conversation)
        if source is not None:
            clauses.append("source = ?")
            params.append(source)
        if since is not None:
            clauses.append("ts_utc >= ?")
            params.append(since)
        if until is not None:
            clauses.append("ts_utc <= ?")
            params.append(until)

        sql = "SELECT * FROM messages"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY rowid ASC"
        if limit is not None:
            sql += " LIMIT ?"
            params.append(int(limit))

        return [_row_to_message(r) for r in self._conn.execute(sql, params).fetchall()]

    # ------------------------------------------------------------------
    # 0.3 Hash chain & JSONL mirror verification
    # ------------------------------------------------------------------

    def verify(self, *, check_jsonl: bool = True) -> ChainVerificationResult:
        """Walk every conversation hash chain and (optionally) verify daily JSONL mirrors."""
        with self._read_lock():
            return self._verify_unlocked(check_jsonl=check_jsonl)

    def _verify_unlocked(self, *, check_jsonl: bool = True) -> ChainVerificationResult:
        all_rows = [
            _row_to_message(r)
            for r in self._conn.execute("SELECT * FROM messages ORDER BY rowid ASC").fetchall()
        ]
        by_conv: dict[str, list[dict[str, Any]]] = {}
        for row in all_rows:
            by_conv.setdefault(row["conversation"], []).append(row)

        chain_res = verify_all_chains(by_conv)
        if not chain_res.ok or not check_jsonl:
            return chain_res

        # Verify daily JSONL mirrors match stored rows byte for byte (splitting strictly on \n).
        expected_by_day: dict[str, list[dict[str, Any]]] = {}
        for row in all_rows:
            day = str(row["ts_vancouver"])[:10]
            expected_by_day.setdefault(day, []).append(row)

        for day in sorted(expected_by_day):
            expected_rows = expected_by_day[day]
            jsonl_path = self.botlog_dir / f"{day}.jsonl"
            if not jsonl_path.is_file():
                first = expected_rows[0]
                fail = ChainFailure(
                    conversation=first["conversation"],
                    index=0,
                    message_id=first["id"],
                    reason=f"missing jsonl mirror {jsonl_path.name}",
                    expected_prev_hash=first["prev_hash"],
                    actual_prev_hash="",
                    expected_sha256=first["sha256"],
                    actual_sha256="",
                )
                return ChainVerificationResult(
                    ok=False,
                    checked_conversations=chain_res.checked_conversations,
                    checked_rows=chain_res.checked_rows,
                    first_failure=fail,
                    failures=[fail],
                )

            raw_lines = _split_lf_lines(jsonl_path.read_text(encoding="utf-8"))
            if len(raw_lines) != len(expected_rows):
                idx = min(len(raw_lines), len(expected_rows) - 1)
                ref = expected_rows[idx]
                fail = ChainFailure(
                    conversation=ref["conversation"],
                    index=idx,
                    message_id=ref["id"],
                    reason=f"jsonl line count mismatch in {jsonl_path.name}",
                    expected_prev_hash=ref["prev_hash"],
                    actual_prev_hash="",
                    expected_sha256=ref["sha256"],
                    actual_sha256="",
                )
                return ChainVerificationResult(
                    ok=False,
                    checked_conversations=chain_res.checked_conversations,
                    checked_rows=chain_res.checked_rows,
                    first_failure=fail,
                    failures=[fail],
                )

            for idx, (line, expected_row) in enumerate(zip(raw_lines, expected_rows)):
                try:
                    parsed = json.loads(line)
                except json.JSONDecodeError:
                    fail = ChainFailure(
                        conversation=expected_row["conversation"],
                        index=idx,
                        message_id=expected_row["id"],
                        reason=f"corrupt json in {jsonl_path.name}",
                        expected_prev_hash=expected_row["prev_hash"],
                        actual_prev_hash="",
                        expected_sha256=expected_row["sha256"],
                        actual_sha256="",
                    )
                    return ChainVerificationResult(
                        ok=False,
                        checked_conversations=chain_res.checked_conversations,
                        checked_rows=chain_res.checked_rows,
                        first_failure=fail,
                        failures=[fail],
                    )
                if parsed != expected_row:
                    actual_sha = (
                        compute_row_hash(parsed, str(parsed.get("prev_hash", "")))
                        if all(k in parsed for k in ("id", "text", "prev_hash"))
                        else ""
                    )
                    fail = ChainFailure(
                        conversation=expected_row["conversation"],
                        index=idx,
                        message_id=expected_row["id"],
                        reason=f"jsonl mirror byte mismatch in {jsonl_path.name}",
                        expected_prev_hash=expected_row["prev_hash"],
                        actual_prev_hash=str(parsed.get("prev_hash", "")),
                        expected_sha256=expected_row["sha256"],
                        actual_sha256=actual_sha,
                    )
                    return ChainVerificationResult(
                        ok=False,
                        checked_conversations=chain_res.checked_conversations,
                        checked_rows=chain_res.checked_rows,
                        first_failure=fail,
                        failures=[fail],
                    )

        return chain_res

    # ------------------------------------------------------------------
    # 0.4 Tree (nodes), pointers, tags, summaries, changes
    # ------------------------------------------------------------------

    def create_node(
        self,
        *,
        id: str,
        kind: str,
        title: str,
        parent_id: str | None = None,
        state: str = "pending",
        opened: str | None = None,
        closed: str | None = None,
    ) -> dict[str, Any]:
        """Create one tree node (project|decision|build|job|thread|helpthread)."""
        if kind not in VALID_NODE_KINDS:
            raise ValueError(f"invalid node kind {kind!r}; must be one of {VALID_NODE_KINDS}")
        if state not in VALID_NODE_STATES:
            raise ValueError(f"invalid node state {state!r}; must be one of {VALID_NODE_STATES}")

        clean_id, _ = sanitize_text(str(id))
        clean_parent, _ = _clean_text_field(parent_id)
        clean_title, _ = sanitize_text(str(title))
        opened_ts = opened if opened is not None else datetime.now(timezone.utc).isoformat()

        with self._write_transaction():
            self._conn.execute(
                """
                INSERT INTO nodes (id, kind, parent_id, title, state, opened, closed)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (clean_id, kind, clean_parent, clean_title, state, opened_ts, closed),
            )
        return {
            "id": clean_id,
            "kind": kind,
            "parent_id": clean_parent,
            "title": clean_title,
            "state": state,
            "opened": opened_ts,
            "closed": closed,
        }

    def get_node(self, node_id: str) -> dict[str, Any] | None:
        row = self._conn.execute("SELECT * FROM nodes WHERE id = ?", (node_id,)).fetchone()
        return dict(row) if row is not None else None

    def list_nodes(
        self,
        *,
        parent_id: str | None = None,
        kind: str | None = None,
        state: str | None = None,
        root_only: bool = False,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if root_only:
            clauses.append("parent_id IS NULL")
        elif parent_id is not None:
            clauses.append("parent_id = ?")
            params.append(parent_id)
        if kind is not None:
            clauses.append("kind = ?")
            params.append(kind)
        if state is not None:
            clauses.append("state = ?")
            params.append(state)
        sql = "SELECT * FROM nodes"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY opened ASC, id ASC"
        return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    def update_node_state(
        self,
        node_id: str,
        state: str,
        *,
        closed: str | None = None,
    ) -> dict[str, Any]:
        if state not in VALID_NODE_STATES:
            raise ValueError(f"invalid node state {state!r}; must be one of {VALID_NODE_STATES}")
        closed_ts = closed
        if closed_ts is None and state in ("done", "dead_end"):
            closed_ts = datetime.now(timezone.utc).isoformat()
        with self._write_transaction():
            cur = self._conn.execute(
                "UPDATE nodes SET state = ?, closed = COALESCE(?, closed) WHERE id = ?",
                (state, closed_ts, node_id),
            )
            if cur.rowcount == 0:
                raise KeyError(f"unknown node: {node_id}")
        node = self.get_node(node_id)
        assert node is not None
        return node

    def add_pointer(
        self,
        node_id: str,
        message_id: str,
        *,
        seq: int | None = None,
    ) -> dict[str, Any]:
        """Attach a message to a node at an explicit or auto-incremented sequence."""
        with self._write_transaction():
            if seq is None:
                row = self._conn.execute(
                    "SELECT COALESCE(MAX(seq), 0) AS max_seq FROM pointers WHERE node_id = ?",
                    (node_id,),
                ).fetchone()
                seq = int(row["max_seq"]) + 1
            self._conn.execute(
                "INSERT INTO pointers (node_id, message_id, seq) VALUES (?, ?, ?)",
                (node_id, message_id, int(seq)),
            )
        return {"node_id": node_id, "message_id": message_id, "seq": int(seq)}

    def node_messages(
        self,
        node_id: str,
        *,
        lane: str | None = None,
        public: bool = False,
    ) -> list[dict[str, Any]]:
        """Return messages attached to ``node_id`` in pointer ``seq`` order."""
        legal_sql = "AND m.legal = 0" if is_legal_blocked(lane=lane, public=public) else ""
        rows = self._conn.execute(
            f"""
            SELECT m.*
            FROM pointers p
            JOIN messages m ON m.id = p.message_id
            WHERE p.node_id = ? {legal_sql}
            ORDER BY p.seq ASC
            """,
            (node_id,),
        ).fetchall()
        return [_row_to_message(r) for r in rows]

    def _sibling_nodes(self, node_id: str) -> tuple[list[str], int]:
        node = self._conn.execute(
            "SELECT id, parent_id FROM nodes WHERE id = ?", (node_id,)
        ).fetchone()
        if node is None:
            return [], -1
        if node["parent_id"] is None:
            sibs = self._conn.execute(
                "SELECT id FROM nodes WHERE parent_id IS NULL ORDER BY opened ASC, id ASC"
            ).fetchall()
        else:
            sibs = self._conn.execute(
                "SELECT id FROM nodes WHERE parent_id = ? ORDER BY opened ASC, id ASC",
                (node["parent_id"],),
            ).fetchall()
        sib_ids = [str(r["id"]) for r in sibs]
        return sib_ids, sib_ids.index(node_id)

    def _step_message(
        self,
        message_id: str,
        *,
        direction: int,
        node_id: str | None = None,
        cross_siblings: bool = True,
        lane: str | None = None,
        public: bool = False,
    ) -> dict[str, Any] | None:
        block_legal = is_legal_blocked(lane=lane, public=public)
        legal_clause = "AND m.legal = 0" if block_legal else ""

        if node_id is not None:
            cur_ptr = self._conn.execute(
                "SELECT seq FROM pointers WHERE node_id = ? AND message_id = ?",
                (node_id, message_id),
            ).fetchone()
            if cur_ptr is None:
                return None
            cur_seq = int(cur_ptr["seq"])
            if direction > 0:
                row = self._conn.execute(
                    f"""
                    SELECT m.*
                    FROM pointers p
                    JOIN messages m ON m.id = p.message_id
                    WHERE p.node_id = ? AND p.seq > ? {legal_clause}
                    ORDER BY p.seq ASC
                    LIMIT 1
                    """,
                    (node_id, cur_seq),
                ).fetchone()
            else:
                row = self._conn.execute(
                    f"""
                    SELECT m.*
                    FROM pointers p
                    JOIN messages m ON m.id = p.message_id
                    WHERE p.node_id = ? AND p.seq < ? {legal_clause}
                    ORDER BY p.seq DESC
                    LIMIT 1
                    """,
                    (node_id, cur_seq),
                ).fetchone()
            if row is not None:
                return _row_to_message(row)

            if not cross_siblings:
                return None

            sib_ids, idx = self._sibling_nodes(node_id)
            if idx < 0:
                return None
            step_range = (
                range(idx + 1, len(sib_ids)) if direction > 0 else range(idx - 1, -1, -1)
            )
            order = "ASC" if direction > 0 else "DESC"
            for sib_idx in step_range:
                sib_row = self._conn.execute(
                    f"""
                    SELECT m.*
                    FROM pointers p
                    JOIN messages m ON m.id = p.message_id
                    WHERE p.node_id = ? {legal_clause}
                    ORDER BY p.seq {order}
                    LIMIT 1
                    """,
                    (sib_ids[sib_idx],),
                ).fetchone()
                if sib_row is not None:
                    return _row_to_message(sib_row)
            return None

        # Without node_id: step within the message's conversation in chain order.
        anchor = self._conn.execute(
            "SELECT rowid, conversation FROM messages WHERE id = ?",
            (message_id,),
        ).fetchone()
        if anchor is None:
            return None
        op = ">" if direction > 0 else "<"
        order = "ASC" if direction > 0 else "DESC"
        legal_msg_clause = "AND legal = 0" if block_legal else ""
        row = self._conn.execute(
            f"""
            SELECT *
            FROM messages
            WHERE conversation = ? AND rowid {op} ? {legal_msg_clause}
            ORDER BY rowid {order}
            LIMIT 1
            """,
            (anchor["conversation"], anchor["rowid"]),
        ).fetchone()
        return _row_to_message(row) if row is not None else None

    def next_message(
        self,
        message_id: str,
        *,
        node_id: str | None = None,
        cross_siblings: bool = True,
        lane: str | None = None,
        public: bool = False,
    ) -> dict[str, Any] | None:
        """Return the next message inside ``node_id`` (and across siblings) or conversation."""
        return self._step_message(
            message_id,
            direction=1,
            node_id=node_id,
            cross_siblings=cross_siblings,
            lane=lane,
            public=public,
        )

    def previous_message(
        self,
        message_id: str,
        *,
        node_id: str | None = None,
        cross_siblings: bool = True,
        lane: str | None = None,
        public: bool = False,
    ) -> dict[str, Any] | None:
        """Return the previous message inside ``node_id`` (and across siblings) or conversation."""
        return self._step_message(
            message_id,
            direction=-1,
            node_id=node_id,
            cross_siblings=cross_siblings,
            lane=lane,
            public=public,
        )

    def tag_message(
        self,
        message_id: str,
        tag: str,
        *,
        by: str = "system",
        at: str | None = None,
    ) -> dict[str, Any]:
        """Apply one tag (signal|noise|done|decision|howto) to a message without altering text."""
        if tag not in VALID_TAGS:
            raise ValueError(f"invalid tag {tag!r}; must be one of {VALID_TAGS}")
        clean_by, _ = sanitize_text(str(by))
        at_ts = at if at is not None else datetime.now(timezone.utc).isoformat()
        with self._write_transaction():
            self._conn.execute(
                """
                INSERT INTO tags (message_id, tag, by, at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(message_id, tag) DO UPDATE SET by = excluded.by, at = excluded.at
                """,
                (message_id, tag, clean_by, at_ts),
            )
        return {"message_id": message_id, "tag": tag, "by": clean_by, "at": at_ts}

    def get_tags(self, message_id: str) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT message_id, tag, by, at FROM tags WHERE message_id = ? ORDER BY tag ASC",
            (message_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def set_summary(
        self,
        node_id: str,
        *,
        decided: str,
        built: str,
        raw_count: int,
        made_by: str,
        made_at: str | None = None,
    ) -> dict[str, Any]:
        """Write or update the summary row for ``node_id`` (indexed in FTS5, secrets cleaned)."""
        clean_decided, _ = sanitize_text(str(decided))
        clean_built, _ = sanitize_text(str(built))
        clean_made_by, _ = sanitize_text(str(made_by))
        made_at_ts = made_at if made_at is not None else datetime.now(timezone.utc).isoformat()
        with self._write_transaction():
            self._conn.execute(
                """
                INSERT INTO summaries (node_id, decided, built, raw_count, made_by, made_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(node_id) DO UPDATE SET
                    decided = excluded.decided,
                    built = excluded.built,
                    raw_count = excluded.raw_count,
                    made_by = excluded.made_by,
                    made_at = excluded.made_at
                """,
                (node_id, clean_decided, clean_built, int(raw_count), clean_made_by, made_at_ts),
            )
        return {
            "node_id": node_id,
            "decided": clean_decided,
            "built": clean_built,
            "raw_count": int(raw_count),
            "made_by": clean_made_by,
            "made_at": made_at_ts,
        }

    def get_summary(
        self,
        node_id: str,
        *,
        lane: str | None = None,
        public: bool = False,
    ) -> dict[str, Any] | None:
        """Fetch a node summary, hiding summaries for nodes containing legal rows when restricted."""
        if is_legal_blocked(lane=lane, public=public):
            has_legal = self._conn.execute(
                """
                SELECT 1
                FROM pointers p
                JOIN messages m ON m.id = p.message_id
                WHERE p.node_id = ? AND m.legal = 1
                LIMIT 1
                """,
                (node_id,),
            ).fetchone()
            if has_legal is not None:
                return None
        row = self._conn.execute(
            "SELECT node_id, decided, built, raw_count, made_by, made_at FROM summaries WHERE node_id = ?",
            (node_id,),
        ).fetchone()
        return dict(row) if row is not None else None

    def add_change(
        self,
        *,
        change_id: str,
        message_id: str,
        what: str,
        files: Sequence[str] | str = (),
        status: str = "open",
    ) -> dict[str, Any]:
        """Record an entry in the change register (``change_id`` must start with ``CHG-``)."""
        clean_change_id, _ = sanitize_text(str(change_id))
        if not clean_change_id.startswith("CHG-"):
            raise ValueError(f"change_id must start with 'CHG-'; got {change_id!r}")
        clean_what, _ = sanitize_text(str(what))
        clean_status, _ = sanitize_text(str(status))
        if isinstance(files, str):
            files_json, _ = sanitize_text(files)
        else:
            cleaned_files = [sanitize_text(str(f))[0] for f in files]
            files_json = json.dumps(cleaned_files, ensure_ascii=False)
        with self._write_transaction():
            self._conn.execute(
                """
                INSERT INTO changes (change_id, message_id, what, files, status)
                VALUES (?, ?, ?, ?, ?)
                """,
                (clean_change_id, message_id, clean_what, files_json, clean_status),
            )
        return {
            "change_id": clean_change_id,
            "message_id": message_id,
            "what": clean_what,
            "files": files_json,
            "status": clean_status,
        }

    def list_changes(
        self,
        *,
        since: str | None = None,
        status: str | None = None,
        lane: str | None = None,
        public: bool = False,
    ) -> list[dict[str, Any]]:
        """List change register entries, dropping entries linked to legal rows when restricted."""
        clauses: list[str] = []
        params: list[Any] = []
        if is_legal_blocked(lane=lane, public=public):
            clauses.append("m.legal = 0")
        if since is not None:
            clauses.append("m.ts_utc >= ?")
            params.append(since)
        if status is not None:
            clauses.append("c.status = ?")
            params.append(status)

        sql = """
            SELECT c.change_id, c.message_id, c.what, c.files, c.status, m.ts_utc
            FROM changes c
            JOIN messages m ON m.id = c.message_id
        """
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY m.rowid ASC, c.change_id ASC"
        return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    # ------------------------------------------------------------------
    # 0.5 FTS5 search over messages.text and summaries
    # ------------------------------------------------------------------

    def _run_fts_query(self, sql: str, match_expr: str, params: list[Any]) -> list[sqlite3.Row]:
        try:
            return self._conn.execute(sql, [match_expr, *params]).fetchall()
        except sqlite3.OperationalError:
            safe_expr = _escape_fts_query(match_expr)
            return self._conn.execute(sql, [safe_expr, *params]).fetchall()

    def search(
        self,
        query: str,
        *,
        source: str | None = None,
        conversation: str | None = None,
        node_id: str | None = None,
        tag: str | None = None,
        since: str | None = None,
        until: str | None = None,
        include_summaries: bool = True,
        limit: int = 50,
        lane: str | None = None,
        public: bool = False,
    ) -> list[dict[str, Any]]:
        """Full-text FTS5 search across ``messages.text`` and ``summaries``.

        Strictly drops ``legal=1`` rows (and summaries of nodes linked to legal
        rows) whenever ``lane`` is DeepSeek or ``public=True``.
        """
        q = (query or "").strip()
        if not q:
            return []
        block_legal = is_legal_blocked(lane=lane, public=public)
        lim = max(1, int(limit))

        msg_clauses: list[str] = ["messages_fts MATCH ?"]
        msg_params: list[Any] = []
        if block_legal:
            msg_clauses.append("m.legal = 0")
        if source is not None:
            msg_clauses.append("m.source = ?")
            msg_params.append(source)
        if conversation is not None:
            msg_clauses.append("m.conversation = ?")
            msg_params.append(conversation)
        if since is not None:
            msg_clauses.append("m.ts_utc >= ?")
            msg_params.append(since)
        if until is not None:
            msg_clauses.append("m.ts_utc <= ?")
            msg_params.append(until)
        if node_id is not None:
            msg_clauses.append(
                "EXISTS (SELECT 1 FROM pointers p WHERE p.message_id = m.id AND p.node_id = ?)"
            )
            msg_params.append(node_id)
        if tag is not None:
            msg_clauses.append(
                "EXISTS (SELECT 1 FROM tags t WHERE t.message_id = m.id AND t.tag = ?)"
            )
            msg_params.append(tag)

        msg_sql = (
            "SELECT m.*, bm25(messages_fts) AS rank "
            "FROM messages_fts "
            "JOIN messages m ON m.rowid = messages_fts.rowid "
            "WHERE " + " AND ".join(msg_clauses) + " "
            "ORDER BY rank ASC, m.rowid ASC LIMIT ?"
        )
        msg_params.append(lim)

        hits: list[dict[str, Any]] = []
        for row in self._run_fts_query(msg_sql, q, msg_params):
            item = _row_to_message(row)
            item["kind"] = "message"
            item["rank"] = float(row["rank"])
            hits.append(item)

        if include_summaries and source is None and conversation is None and tag is None:
            sum_clauses: list[str] = ["summaries_fts MATCH ?"]
            sum_params: list[Any] = []
            if node_id is not None:
                sum_clauses.append("s.node_id = ?")
                sum_params.append(node_id)
            if since is not None:
                sum_clauses.append("s.made_at >= ?")
                sum_params.append(since)
            if until is not None:
                sum_clauses.append("s.made_at <= ?")
                sum_params.append(until)
            if block_legal:
                sum_clauses.append(
                    "NOT EXISTS ("
                    "SELECT 1 FROM pointers p JOIN messages m ON m.id = p.message_id "
                    "WHERE p.node_id = s.node_id AND m.legal = 1"
                    ")"
                )

            sum_sql = (
                "SELECT s.node_id, s.decided, s.built, s.raw_count, s.made_by, s.made_at, "
                "n.title AS node_title, n.kind AS node_kind, n.state AS node_state, "
                "bm25(summaries_fts) AS rank "
                "FROM summaries_fts "
                "JOIN summaries s ON s.rowid = summaries_fts.rowid "
                "JOIN nodes n ON n.id = s.node_id "
                "WHERE " + " AND ".join(sum_clauses) + " "
                "ORDER BY rank ASC LIMIT ?"
            )
            sum_params.append(lim)
            for row in self._run_fts_query(sum_sql, q, sum_params):
                item = dict(row)
                item["kind"] = "summary"
                item["rank"] = float(row["rank"])
                hits.append(item)

        hits.sort(key=lambda item: item["rank"])
        return hits[:lim]
