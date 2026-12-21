"""Versioned SQLite state with audited, role-checked writes."""

import argparse
import json
import os
import re
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path


_WRITE = re.compile(r"^\s*(INSERT|UPDATE|DELETE|REPLACE)\b", re.IGNORECASE)
_WRITE_PRAGMAS = {
    "analysis_limit", "application_id", "busy_timeout", "cache_size",
    "case_sensitive_like", "defer_foreign_keys", "foreign_keys",
    "ignore_check_constraints", "journal_mode", "locking_mode", "mmap_size",
    "query_only", "recursive_triggers", "secure_delete", "synchronous",
    "temp_store", "trusted_schema", "user_version", "wal_checkpoint",
    "writable_schema",
}
_MIGRATIONS = (
    (
        "CREATE TABLE IF NOT EXISTS jobs ("
        "id TEXT PRIMARY KEY, idempotency_key TEXT UNIQUE NOT NULL,"
        "envelope TEXT NOT NULL, state TEXT NOT NULL, lane TEXT,"
        "created TEXT NOT NULL, progress TEXT NOT NULL,"
        "approved INTEGER NOT NULL DEFAULT 0, result TEXT);"
        "CREATE TABLE IF NOT EXISTS nodes ("
        "id TEXT PRIMARY KEY, heartbeat TEXT NOT NULL, seen TEXT NOT NULL,"
        "progress TEXT NOT NULL, progress_version INTEGER NOT NULL,"
        "sequence INTEGER NOT NULL);"
        "CREATE TABLE IF NOT EXISTS expected_nodes ("
        "id TEXT PRIMARY KEY, registered TEXT NOT NULL);",
        "DROP TABLE IF EXISTS expected_nodes;"
        "DROP TABLE IF EXISTS nodes;"
        "DROP TABLE IF EXISTS jobs;",
    ),
    (
        "CREATE TABLE IF NOT EXISTS change_log ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL,"
        "actor TEXT NOT NULL, action TEXT NOT NULL, entity TEXT NOT NULL);"
        "CREATE TABLE IF NOT EXISTS lane_state ("
        "lane TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL,"
        "PRIMARY KEY (lane, key));",
        "DROP TABLE IF EXISTS lane_state;",
    ),
)


def _timestamp():
    return datetime.now(timezone.utc).isoformat()


class StateStore:
    """SQLite connection facade that checks every write and records its actor."""

    def __init__(self, path, *, auto_migrate=True):
        self.path = Path(path)
        if self.path.is_symlink():
            raise ValueError("state database must not be a symlink")
        self._connection = sqlite3.connect(self.path)
        os.chmod(self.path, 0o600)
        self._connection.execute("PRAGMA secure_delete=ON")
        self._connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations "
            "(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
        )
        if not self._connection.execute(
            "SELECT 1 FROM schema_migrations LIMIT 1"
        ).fetchone():
            tables = {
                row[0] for row in self._connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            if {"jobs", "nodes", "expected_nodes"} <= tables:
                self._connection.execute(
                    "INSERT INTO schema_migrations VALUES(1,?)", (_timestamp(),)
                )
        self._connection.commit()
        if auto_migrate:
            self.up()
        self._active_role = "read-only"
        self._write_seen = False
        self._lock = threading.RLock()
        self._connection.set_authorizer(self._authorize_sqlite)

    def _authorize_sqlite(self, action, first, _second, _database, _source):
        writes = {
            getattr(sqlite3, name) for name in (
                "SQLITE_INSERT", "SQLITE_UPDATE", "SQLITE_DELETE", "SQLITE_ALTER_TABLE",
                "SQLITE_CREATE_INDEX", "SQLITE_CREATE_TABLE", "SQLITE_CREATE_TRIGGER",
                "SQLITE_CREATE_VIEW", "SQLITE_CREATE_TEMP_INDEX", "SQLITE_CREATE_TEMP_TABLE",
                "SQLITE_CREATE_TEMP_TRIGGER", "SQLITE_CREATE_TEMP_VIEW", "SQLITE_CREATE_VTABLE",
                "SQLITE_DROP_INDEX", "SQLITE_DROP_TABLE", "SQLITE_DROP_TRIGGER",
                "SQLITE_DROP_VIEW", "SQLITE_DROP_TEMP_INDEX", "SQLITE_DROP_TEMP_TABLE",
                "SQLITE_DROP_TEMP_TRIGGER", "SQLITE_DROP_TEMP_VIEW", "SQLITE_DROP_VTABLE",
                "SQLITE_REINDEX", "SQLITE_ATTACH", "SQLITE_DETACH",
            ) if hasattr(sqlite3, name)
        }
        pragma_write = (
            action == sqlite3.SQLITE_PRAGMA
            and isinstance(first, str)
            and first.lower() in _WRITE_PRAGMAS
            and _second is not None
        )
        if action not in writes and not pragma_write:
            return sqlite3.SQLITE_OK
        if self._active_role != "owner":
            return sqlite3.SQLITE_DENY
        self._write_seen = True
        return sqlite3.SQLITE_OK

    @staticmethod
    def _run_script(connection, script):
        for statement in script.split(";"):
            if statement.strip():
                connection.execute(statement)

    @property
    def version(self):
        row = self._connection.execute("SELECT MAX(version) FROM schema_migrations").fetchone()
        return row[0] or 0

    def up(self, target=None):
        target = len(_MIGRATIONS) if target is None else target
        if type(target) is not int or not 0 <= target <= len(_MIGRATIONS):
            raise ValueError("invalid migration target")
        if target < self.version:
            raise ValueError("use down() to reverse migrations")
        self._active_role = "owner"
        try:
            while self.version < target:
                version = self.version + 1
                with self._connection:
                    self._run_script(self._connection, _MIGRATIONS[version - 1][0])
                    self._connection.execute(
                        "INSERT INTO schema_migrations VALUES(?,?)",
                        (version, _timestamp()),
                    )
        finally:
            self._active_role = "read-only"

    def down(self, target=None):
        target = max(0, self.version - 1) if target is None else target
        if type(target) is not int or not 0 <= target <= self.version:
            raise ValueError("invalid migration target")
        self._active_role = "owner"
        try:
            while self.version > target:
                version = self.version
                with self._connection:
                    self._run_script(self._connection, _MIGRATIONS[version - 1][1])
                    self._connection.execute("DELETE FROM schema_migrations WHERE version=?", (version,))
                    if self._connection.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='change_log'"
                    ).fetchone():
                        self._connection.execute(
                            "INSERT INTO change_log(at,actor,action,entity) VALUES(?,?,?,?)",
                            (_timestamp(), "owner", "migration_down", str(version)),
                        )
        finally:
            self._active_role = "read-only"

    def _authorize(self, role, sql):
        if role not in {"owner", "lane", "read-only"}:
            raise PermissionError("unknown state-store role")
        return bool(_WRITE.match(sql))

    def execute(self, sql, parameters=(), *, role="owner"):
        self._authorize(role, sql)
        with self._lock:
            self._active_role = role
            self._write_seen = False
            try:
                cursor = self._connection.execute(sql, parameters)
                is_write = self._write_seen
                if is_write:
                    action = _WRITE.match(sql)
                    table = re.search(
                        r"\b(?:INTO|UPDATE|FROM)\s+([A-Za-z_][A-Za-z0-9_]*)",
                        sql, re.IGNORECASE,
                    )
                    self._connection.execute(
                        "INSERT INTO change_log(at,actor,action,entity) VALUES(?,?,?,?)",
                        (_timestamp(), role, action.group(1).lower() if action else "write",
                         table.group(1) if table else "state"),
                    )
                return cursor
            finally:
                self._active_role = "read-only"
                self._write_seen = False

    def set_lane_state(self, lane, key, value, *, role, lane_id=None):
        if role == "read-only":
            raise PermissionError("read-only role cannot write")
        if role == "lane" and (not isinstance(lane_id, str) or lane != lane_id):
            raise PermissionError("lane role can only update its own lane state")
        if role not in {"owner", "lane"}:
            raise PermissionError("unknown state-store role")
        if not all(isinstance(item, str) and item for item in (lane, key)):
            raise ValueError("lane and key must be non-empty strings")
        encoded = json.dumps(value, ensure_ascii=True, allow_nan=False)
        with self._lock:
            self._active_role = "owner"
            try:
                with self._connection:
                    self._connection.execute(
                        "INSERT INTO lane_state(lane,key,value) VALUES(?,?,?) "
                        "ON CONFLICT(lane,key) DO UPDATE SET value=excluded.value",
                        (lane, key, encoded),
                    )
                    self._connection.execute(
                        "INSERT INTO change_log(at,actor,action,entity) VALUES(?,?,?,?)",
                        (_timestamp(), f"lane:{lane}" if role == "lane" else "owner",
                         "upsert", f"{lane}:{key}"),
                    )
            finally:
                self._active_role = "read-only"

    def changes(self):
        return [dict(zip(("id", "at", "actor", "action", "entity"), row))
                for row in self._connection.execute(
                    "SELECT id,at,actor,action,entity FROM change_log ORDER BY id"
                )]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if exc_type is None:
            self._connection.commit()
        else:
            self._connection.rollback()
        return False

    def close(self):
        self._connection.close()


def main():
    parser = argparse.ArgumentParser(description="Manage panel state migrations")
    parser.add_argument("--database", required=True)
    parser.add_argument("action", choices=("up", "down"))
    parser.add_argument("--target", type=int)
    args = parser.parse_args()
    store = StateStore(args.database, auto_migrate=False)
    try:
        if args.action == "up":
            store.up(args.target)
        else:
            store.down(args.target)
        print(store.version)
    finally:
        store.close()


if __name__ == "__main__":
    main()
