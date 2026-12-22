"""Durable storage primitives, the job ledger, and failure fingerprints."""

import contextlib
import hashlib
import json
import math
import os
import sqlite3
import threading
import time
import uuid


def _json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError("invalid JSON constant")


def _decode(data):
    return json.loads(data, object_pairs_hook=_json_object, parse_constant=_invalid_constant)


def _private_open(path, flags, mode=0o600):
    flags |= getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, mode)
    try:
        if os.name != "nt":
            os.fchmod(fd, mode)
        return fd
    except BaseException:
        os.close(fd)
        raise


def _parent(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), mode=0o700, exist_ok=True)


def _sync_directory(path):
    if os.name != "nt":
        fd = os.open(os.path.dirname(os.path.abspath(path)), os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


class FileLock:
    """A stable, process-shared lock file; never lock the replaceable data file."""

    def __init__(self, path):
        self.path = str(path)
        self._thread_lock = threading.RLock()

    @contextlib.contextmanager
    def hold(self):
        _parent(self.path)
        with self._thread_lock:
            fd = _private_open(self.path, os.O_CREAT | os.O_RDWR)
            try:
                if os.name == "nt":
                    import msvcrt

                    if os.fstat(fd).st_size == 0:
                        os.write(fd, b"\0")
                    while True:
                        try:
                            os.lseek(fd, 0, os.SEEK_SET)
                            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                            break
                        except OSError as exc:
                            if exc.errno not in (13, 36):
                                raise
                            time.sleep(0.01)
                else:
                    import fcntl

                    fcntl.flock(fd, fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    if os.name == "nt":
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                    else:
                        fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)


def _replace_json(path, value):
    data = json.dumps(value, sort_keys=True, allow_nan=False).encode("utf-8")
    new_path = str(path) + "." + uuid.uuid4().hex + ".new"
    fd = _private_open(new_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(new_path, path)
        _sync_directory(path)
    finally:
        if os.path.exists(new_path):
            os.unlink(new_path)


class StateStore:
    """One transactional JSON document, backed by an atomic file or SQLite."""

    def __init__(self, path, backend="file"):
        if backend not in ("file", "sqlite"):
            raise ValueError("backend must be 'file' or 'sqlite'")
        self.path = str(path)
        self.backend = backend
        self.lock = FileLock(self.path + ".lock")
        _parent(self.path)
        with self.lock.hold():
            with open(self.lock.path, "rb") as handle:
                marker = handle.read()
            if marker not in (b"", b"\0", b"\0initialized\n"):
                raise ValueError("invalid storage marker")
            initialized = marker == b"\0initialized\n"
            exists = os.path.exists(self.path)
            if initialized and not exists:
                raise FileNotFoundError("initialized queue storage is missing")
            if backend == "file":
                if not exists:
                    _replace_json(self.path, {"version": 1, "jobs": [], "events": []})
                fd = _private_open(self.path, os.O_RDONLY)
                os.close(fd)
                with open(self.path, encoding="utf-8") as handle:
                    self._validate(_decode(handle.read()))
            else:
                fd = _private_open(self.path, os.O_CREAT | os.O_RDWR)
                os.close(fd)
                db = self._connect()
                try:
                    if not initialized and not exists:
                        db.execute("CREATE TABLE queue_state "
                                   "(id INTEGER PRIMARY KEY CHECK(id = 1), data TEXT NOT NULL)")
                        db.execute("INSERT INTO queue_state VALUES (1, ?)",
                                   (json.dumps({"version": 1, "jobs": [], "events": []}),))
                    row = db.execute("SELECT data FROM queue_state WHERE id = 1").fetchone()
                    if row is None:
                        raise ValueError("missing queue state")
                    self._validate(_decode(row[0]))
                finally:
                    db.close()
            if not initialized:
                fd = _private_open(self.lock.path, os.O_RDWR)
                try:
                    os.lseek(fd, 1, os.SEEK_SET)
                    os.write(fd, b"initialized\n")
                    os.fsync(fd)
                finally:
                    os.close(fd)

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        db.execute("PRAGMA synchronous=FULL")
        return db

    @contextlib.contextmanager
    def transaction(self):
        # The same lock also serializes distinct instances in one process on Windows.
        with self.lock.hold():
            if self.backend == "file":
                with open(self.path, encoding="utf-8") as handle:
                    state = _decode(handle.read())
                self._validate(state)
                original = json.dumps(state, sort_keys=True, allow_nan=False)
                yield state
                self._validate(state)
                updated = json.dumps(state, sort_keys=True, allow_nan=False)
                if updated != original:
                    _replace_json(self.path, state)
            else:
                db = self._connect()
                try:
                    db.execute("BEGIN IMMEDIATE")
                    row = db.execute("SELECT data FROM queue_state WHERE id = 1").fetchone()
                    if row is None:
                        raise ValueError("missing queue state")
                    state = _decode(row[0])
                    self._validate(state)
                    original = json.dumps(state, sort_keys=True, allow_nan=False)
                    yield state
                    self._validate(state)
                    data = json.dumps(state, sort_keys=True, allow_nan=False)
                    if data != original:
                        db.execute("UPDATE queue_state SET data = ? WHERE id = 1", (data,))
                    db.commit()
                except BaseException:
                    db.rollback()
                    raise
                finally:
                    db.close()

    @staticmethod
    def _validate(state):
        if (not isinstance(state, dict) or state.get("version") != 1
                or not isinstance(state.get("jobs"), list)
                or not isinstance(state.get("events"), list)):
            raise ValueError("invalid queue state")
        caps = state.get("lane_caps", {})
        if (not isinstance(caps, dict) or
                any(not isinstance(lane, str) or not lane or
                    type(cap) is not int or cap <= 0 for lane, cap in caps.items())):
            raise ValueError("invalid lane caps")
        if "lane_caps_bound" in state and not isinstance(state["lane_caps_bound"], bool):
            raise ValueError("invalid lane cap binding")
        ids = set()
        for row in state["jobs"]:
            if (not isinstance(row, dict) or not isinstance(row.get("job"), dict)
                    or not isinstance(row["job"].get("id"), str)
                    or not row["job"]["id"] or row["job"]["id"] in ids
                    or row.get("state") not in ("queued", "leased", "completed")
                    or not all(key in row for key in
                               ("queued_at", "lease_token", "lease_until",
                                "completion_token", "result"))
                    or ("original_job" in row and
                        (not isinstance(row["original_job"], dict) or
                         row["original_job"].get("id") != row["job"]["id"]))
                    or not isinstance(row["queued_at"], (int, float))
                    or not math.isfinite(row["queued_at"])
                    or (row["state"] == "leased" and
                        (not isinstance(row["lease_token"], str)
                         or not isinstance(row["lease_until"], (int, float))
                         or not math.isfinite(row["lease_until"])))
                    or (row["state"] != "leased" and
                        (row["lease_token"] is not None or row["lease_until"] is not None))
                    or (row["state"] == "completed" and
                        not isinstance(row["completion_token"], str))
                    or (row["state"] != "completed" and row["completion_token"] is not None)
                    or (state.get("lane_caps_bound") is False
                        and row["state"] != "queued")
                    or (caps and (not isinstance(row.get("lane"), str)
                                  or row["lane"] not in caps))):
                raise ValueError("invalid queue job")
            ids.add(row["job"]["id"])
        for event in state["events"]:
            if (not isinstance(event, dict) or not isinstance(event.get("job"), str)
                    or not isinstance(event.get("state"), str)
                    or not isinstance(event.get("at"), (int, float))
                    or not math.isfinite(event["at"])):
                raise ValueError("invalid queue event")


class Ledger:
    """Append-only ledger, serialized across processes.

    ``Ledger(path, backend="file")`` selects JSON-lines file storage by
    default or SQLite with ``backend="sqlite"``. ``record(job_id, state,
    detail="")`` appends an entry and returns None. ``entries(job_id)``
    returns matching dicts with at (UTC timestamp string), job, state and
    detail in append order; ``states(job_id)`` returns their state strings.

    Use a separate path from the queue for file storage. Ledger writes are
    independent of queue transactions: ``JobQueue.complete`` atomically
    stores its own result and event, not an entry in this Ledger.
    """

    def __init__(self, path: str, backend="file"):
        self._path = str(path)
        self._backend = backend
        if backend not in ("file", "sqlite"):
            raise ValueError("backend must be 'file' or 'sqlite'")
        self._lock = FileLock(self._path + ".lock")
        _parent(self._path)
        if backend == "sqlite":
            with self._lock.hold():
                fd = _private_open(self._path, os.O_CREAT | os.O_RDWR)
                os.close(fd)
                with contextlib.closing(sqlite3.connect(self._path)) as db:
                    with db:
                        db.execute("CREATE TABLE IF NOT EXISTS ledger "
                                   "(seq INTEGER PRIMARY KEY, entry TEXT NOT NULL)")

    def record(self, job_id: str, state: str, detail: str = "") -> None:
        entry = {
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "job": job_id,
            "state": state,
            "detail": detail,
        }
        data = json.dumps(entry, sort_keys=True, allow_nan=False)
        with self._lock.hold():
            if self._backend == "sqlite":
                with contextlib.closing(sqlite3.connect(self._path, timeout=30)) as db:
                    with db:
                        db.execute("PRAGMA synchronous=FULL")
                        db.execute("INSERT INTO ledger(entry) VALUES (?)", (data,))
            else:
                if os.path.exists(self._path) and os.path.getsize(self._path):
                    with open(self._path, "rb") as existing:
                        existing.seek(-1, os.SEEK_END)
                        if existing.read(1) != b"\n":
                            raise ValueError("incomplete ledger record")
                fd = _private_open(self._path, os.O_CREAT | os.O_APPEND | os.O_WRONLY)
                with os.fdopen(fd, "a", encoding="utf-8") as handle:
                    handle.write(data + "\n")
                    handle.flush()
                    os.fsync(handle.fileno())
                _sync_directory(self._path)

    def entries(self, job_id: str) -> list:
        with self._lock.hold():
            if self._backend == "sqlite":
                with contextlib.closing(sqlite3.connect(self._path, timeout=30)) as db:
                    entries = [_decode(row[0]) for row in
                               db.execute("SELECT entry FROM ledger ORDER BY seq")]
            elif os.path.exists(self._path):
                with open(self._path, "rb") as handle:
                    data = handle.read()
                if data and not data.endswith(b"\n"):
                    raise ValueError("incomplete ledger record")
                entries = [_decode(line) for line in data.splitlines() if line.strip()]
            else:
                entries = []
            return [entry for entry in entries if entry["job"] == job_id]

    def states(self, job_id: str) -> list:
        return [entry["state"] for entry in self.entries(job_id)]


class Fingerprints:
    """Failure fingerprints, updated atomically across processes."""

    def __init__(self, path: str):
        self._path = str(path)
        self._lock = FileLock(self._path + ".lock")
        _parent(self._path)

    @staticmethod
    def key(error_text: str, context: str = "") -> str:
        first = error_text.strip().splitlines()[0] if error_text.strip() else ""
        return hashlib.sha256((first + "|" + context).encode()).hexdigest()[:16]

    def _load(self):
        if not os.path.exists(self._path):
            return {}
        with open(self._path, encoding="utf-8") as handle:
            data = _decode(handle.read())
        if not isinstance(data, dict):
            raise ValueError("invalid fingerprints")
        return data

    def seen(self, fingerprint: str) -> dict:
        with self._lock.hold():
            return self._load().get(fingerprint, {})

    def snapshot(self) -> dict:
        with self._lock.hold():
            return self._load()

    def record(self, fingerprint: str, error_text: str, fix_attempt: str) -> None:
        with self._lock.hold():
            data = self._load()
            data[fingerprint] = {
                "error": error_text.strip().splitlines()[0] if error_text.strip() else "",
                "fix": fix_attempt,
                "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
            _replace_json(self._path, data)
