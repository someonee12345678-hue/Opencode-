"""Private, versioned storage for flow definitions."""

import json
import hashlib
import os
import sqlite3
import stat
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4


MAX_FLOW_BYTES = 512 * 1024
MAX_FLOWS = 1000
MAX_HISTORY = 1000
MAX_RUN_KEYS = 50000
RUN_KEY_RETENTION = timedelta(days=30)


class FlowStoreError(Exception):
    """Base error for flow persistence failures."""


class FlowNotFound(FlowStoreError):
    """The requested flow or version does not exist."""


class FlowConflict(FlowStoreError):
    """A flow with that ID already exists."""


class FlowStore:
    """Store complete flow definitions in a private SQLite database."""

    def __init__(self, state_dir=None):
        configured = state_dir or os.environ.get("PANEL_FLOW_STATE_DIR")
        if configured is None:
            state_home = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
            configured = state_home / "opencode-panel" / "flows"
        supplied_dir = Path(configured).expanduser()
        if supplied_dir.is_symlink():
            raise ValueError("flow state directory must not be a symlink")
        self.state_dir = supplied_dir.resolve()
        repository = Path(__file__).resolve().parents[1]
        if self.state_dir == repository or repository in self.state_dir.parents:
            raise ValueError("flow state directory must be outside the repository")
        created = False
        try:
            self.state_dir.mkdir(parents=True, exist_ok=False, mode=0o700)
            created = True
        except FileExistsError:
            pass
        if not self.state_dir.is_dir():
            raise ValueError("flow state path must be a directory")
        directory_stat = self.state_dir.stat()
        if hasattr(os, "getuid") and directory_stat.st_uid != os.getuid():
            raise ValueError("flow state directory must be owned by this user")
        if created:
            os.chmod(self.state_dir, 0o700)
        elif stat.S_IMODE(directory_stat.st_mode) & 0o077:
            raise ValueError("flow state directory must have private permissions")
        self.database = self.state_dir / "flows.sqlite3"
        if self.database.is_symlink():
            raise ValueError("flow database must not be a symlink")
        self._prepare_database()
        self._initialize()

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).isoformat()

    def _connect(self):
        db = sqlite3.connect(self.database, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA journal_mode = DELETE")
        db.execute("PRAGMA synchronous = FULL")
        return db

    @contextmanager
    def _db(self):
        db = self._connect()
        try:
            yield db
        finally:
            db.close()

    def _secure_files(self):
        try:
            mode = self.database.stat().st_mode
        except FileNotFoundError:
            return
        if not stat.S_ISREG(mode) or stat.S_IMODE(mode) & 0o077:
            raise ValueError("flow database must have private permissions")

    def _prepare_database(self):
        try:
            fd = os.open(self.database, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            info = self.database.stat()
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("flow database must be a regular file")
            if hasattr(os, "getuid") and info.st_uid != os.getuid():
                raise ValueError("flow database must be owned by this user")
            if stat.S_IMODE(info.st_mode) & 0o077:
                raise ValueError("flow database must have private permissions")
        else:
            os.close(fd)

    def _initialize(self):
        with self._db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS flows (
                    flow_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    document TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS flow_versions (
                    flow_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    document TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (flow_id, version),
                    FOREIGN KEY (flow_id) REFERENCES flows(flow_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS flow_run_keys (
                    flow_id TEXT NOT NULL,
                    request_key TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    flow_digest TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (flow_id, request_key),
                    FOREIGN KEY (flow_id) REFERENCES flows(flow_id) ON DELETE CASCADE
                );
            """)
        self._secure_files()

    @staticmethod
    def _copy_and_encode(flow):
        if not isinstance(flow, dict):
            raise ValueError("flow must be an object")
        if flow.get("version") != "flow/1":
            raise ValueError("unsupported flow version")
        try:
            encoded = json.dumps(flow, ensure_ascii=True, allow_nan=False,
                                 separators=(",", ":"))
        except (TypeError, ValueError) as exc:
            raise ValueError("flow is not valid JSON") from exc
        if len(encoded.encode("utf-8")) > MAX_FLOW_BYTES:
            raise ValueError("flow is too large")
        return encoded, json.loads(encoded)

    @staticmethod
    def _flow_id(flow):
        value = flow.get("id")
        if (not isinstance(value, str) or not value or len(value) > 64
                or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for char in value)):
            raise ValueError("invalid flow id")
        return value

    @staticmethod
    def _name(flow):
        name = flow.get("name")
        if not isinstance(name, str) or not name.strip() or len(name) > 120:
            raise ValueError("invalid flow name")
        return name

    def list_flows(self):
        with self._db() as db:
            rows = db.execute(
                "SELECT flow_id, name, updated_at FROM flows ORDER BY name, flow_id"
            ).fetchall()
        return [{"id": row["flow_id"], "name": row["name"],
                 "version": "flow/1", "updated_at": row["updated_at"]} for row in rows]

    def get_flow(self, flow_id):
        with self._db() as db:
            row = db.execute(
                "SELECT document FROM flows WHERE flow_id = ?", (flow_id,)
            ).fetchone()
        if row is None:
            raise FlowNotFound
        return json.loads(row["document"])

    def create(self, flow):
        encoded, clean = self._copy_and_encode(flow)
        flow_id, name = self._flow_id(clean), self._name(clean)
        now = self._now()
        try:
            with self._db() as db:
                db.execute("BEGIN IMMEDIATE")
                count = db.execute("SELECT COUNT(*) FROM flows").fetchone()[0]
                if count >= MAX_FLOWS:
                    raise ValueError("flow limit reached")
                db.execute(
                    "INSERT INTO flows(flow_id, name, version, document, updated_at) "
                    "VALUES (?, ?, 1, ?, ?)", (flow_id, name, encoded, now)
                )
                db.execute(
                    "INSERT INTO flow_versions(flow_id, version, document, created_at) "
                    "VALUES (?, 1, ?, ?)", (flow_id, encoded, now)
                )
                db.commit()
        except sqlite3.IntegrityError as exc:
            raise FlowConflict from exc
        finally:
            self._secure_files()
        return clean

    def update(self, flow_id, flow):
        encoded, clean = self._copy_and_encode(flow)
        if self._flow_id(clean) != flow_id:
            raise ValueError("flow id does not match path")
        name, now = self._name(clean), self._now()
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT version FROM flows WHERE flow_id = ?", (flow_id,)
            ).fetchone()
            if row is None:
                db.rollback()
                raise FlowNotFound
            version = row["version"] + 1
            db.execute(
                "UPDATE flows SET name = ?, version = ?, document = ?, updated_at = ? "
                "WHERE flow_id = ?", (name, version, encoded, now, flow_id)
            )
            db.execute(
                "INSERT INTO flow_versions(flow_id, version, document, created_at) "
                "VALUES (?, ?, ?, ?)", (flow_id, version, encoded, now)
            )
            if version > MAX_HISTORY:
                db.execute("DELETE FROM flow_versions WHERE flow_id = ? AND version <= ?",
                           (flow_id, version - MAX_HISTORY))
            db.commit()
        self._secure_files()
        return clean

    def history(self, flow_id):
        with self._db() as db:
            exists = db.execute(
                "SELECT 1 FROM flows WHERE flow_id = ?", (flow_id,)
            ).fetchone()
            if exists is None:
                raise FlowNotFound
            rows = db.execute(
                "SELECT version, created_at FROM flow_versions "
                "WHERE flow_id = ? ORDER BY version DESC", (flow_id,)
            ).fetchall()
        return [{"version": row["version"], "created_at": row["created_at"]} for row in rows]

    def reserve_run(self, flow_id, request_key, flow):
        supplied, _ = self._copy_and_encode(flow)
        digest = hashlib.sha256(
            json.dumps(json.loads(supplied), sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False).encode("utf-8")
        ).hexdigest()
        now = self._now()
        cutoff = (datetime.now(timezone.utc) - RUN_KEY_RETENTION).isoformat()
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute(
                "SELECT document FROM flows WHERE flow_id = ?", (flow_id,)
            ).fetchone()
            if current is None:
                db.rollback()
                raise FlowNotFound
            current_digest = hashlib.sha256(
                json.dumps(json.loads(current["document"]), sort_keys=True, ensure_ascii=True,
                           separators=(",", ":"), allow_nan=False).encode("utf-8")
            ).hexdigest()
            if current_digest != digest:
                db.rollback()
                raise FlowConflict
            existing = db.execute(
                "SELECT run_id, flow_digest FROM flow_run_keys "
                "WHERE flow_id = ? AND request_key = ?", (flow_id, request_key)
            ).fetchone()
            if existing is not None:
                if existing["flow_digest"] != digest:
                    db.rollback()
                    raise FlowConflict
                db.commit()
                return existing["run_id"], True
            db.execute("DELETE FROM flow_run_keys WHERE created_at < ?", (cutoff,))
            count = db.execute("SELECT COUNT(*) FROM flow_run_keys").fetchone()[0]
            if count >= MAX_RUN_KEYS:
                db.rollback()
                raise FlowStoreError("run idempotency capacity reached")
            run_id = str(uuid4())
            db.execute(
                "INSERT INTO flow_run_keys "
                "(flow_id, request_key, run_id, flow_digest, created_at) VALUES (?, ?, ?, ?, ?)",
                (flow_id, request_key, run_id, digest, now),
            )
            db.commit()
        self._secure_files()
        return run_id, False

    def reserved_runs(self):
        """Return run reservations and their current flow document for recovery."""
        with self._db() as db:
            rows = db.execute(
                "SELECT keys.flow_id,keys.run_id,keys.flow_digest,flows.document "
                "FROM flow_run_keys AS keys JOIN flows ON flows.flow_id=keys.flow_id "
                "ORDER BY keys.created_at,keys.run_id"
            ).fetchall()
        return [
            {
                "flow_id": row["flow_id"],
                "run_id": row["run_id"],
                "flow_digest": row["flow_digest"],
                "flow": json.loads(row["document"]),
            }
            for row in rows
        ]

    def get_version(self, flow_id, version):
        with self._db() as db:
            row = db.execute(
                "SELECT document FROM flow_versions WHERE flow_id = ? AND version = ?",
                (flow_id, version),
            ).fetchone()
        if row is None:
            raise FlowNotFound
        return json.loads(row["document"])

    def restore(self, flow_id, version):
        now = self._now()
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute(
                "SELECT version FROM flows WHERE flow_id = ?", (flow_id,)
            ).fetchone()
            previous = db.execute(
                "SELECT document FROM flow_versions WHERE flow_id = ? AND version = ?",
                (flow_id, version),
            ).fetchone()
            if current is None or previous is None:
                db.rollback()
                raise FlowNotFound
            next_version = current["version"] + 1
            document = json.loads(previous["document"])
            document["id"] = flow_id
            encoded, clean = self._copy_and_encode(document)
            db.execute(
                "UPDATE flows SET name = ?, version = ?, document = ?, updated_at = ? "
                "WHERE flow_id = ?", (self._name(clean), next_version, encoded, now, flow_id)
            )
            db.execute(
                "INSERT INTO flow_versions(flow_id, version, document, created_at) "
                "VALUES (?, ?, ?, ?)", (flow_id, next_version, encoded, now)
            )
            if next_version > MAX_HISTORY:
                db.execute("DELETE FROM flow_versions WHERE flow_id = ? AND version <= ?",
                           (flow_id, next_version - MAX_HISTORY))
            db.commit()
        self._secure_files()
        return clean

    def delete(self, flow_id):
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            cursor = db.execute("DELETE FROM flows WHERE flow_id = ?", (flow_id,))
            if cursor.rowcount == 0:
                db.rollback()
                raise FlowNotFound
            db.commit()
        self._secure_files()
