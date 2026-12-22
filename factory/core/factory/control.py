"""Cooperative controls shared by the panel and running factory jobs."""

import hashlib
import os
import sqlite3
import stat
import threading
import time
from contextlib import contextmanager
from pathlib import Path

try:
    import fcntl
except ImportError:
    fcntl = None


class JobControls:
    def __init__(self):
        self._condition = threading.Condition()
        self._jobs = {}

    def start(self, job_id):
        with self._condition:
            if job_id in self._jobs:
                raise ValueError("job already running")
            self._jobs[job_id] = {"paused": False, "notes": []}

    def finish(self, job_id):
        with self._condition:
            self._jobs.pop(job_id, None)
            self._condition.notify_all()

    def status(self, job_id):
        with self._condition:
            job = self._jobs.get(job_id)
            return {"paused": job["paused"]} if job is not None else None

    def control(self, job_id, action, note=None):
        if not isinstance(action, str) or action not in {"pause", "resume", "steer"}:
            return None, "invalid_request"
        if action == "steer":
            if not isinstance(note, str) or not note.strip() or len(note) > 500:
                return None, "invalid_request"
        elif note is not None:
            return None, "invalid_request"
        with self._condition:
            job = self._jobs.get(job_id)
            if job is None:
                return None, "not_found"
            if action == "pause":
                if job["paused"]:
                    return None, "conflict"
                job["paused"] = True
            elif action == "resume":
                if not job["paused"]:
                    return None, "conflict"
                job["paused"] = False
                self._condition.notify_all()
            else:
                if len(job["notes"]) >= 20:
                    return None, "conflict"
                job["notes"].append(note)
            return {"job_id": job_id, "paused": job["paused"]}, None

    def checkpoint(self, job_id, remaining_seconds):
        deadline = time.monotonic() + max(0, remaining_seconds)
        with self._condition:
            job = self._jobs.get(job_id)
            if job is None:
                raise RuntimeError("job is not running")
            while True:
                if self._jobs.get(job_id) is not job:
                    raise RuntimeError("job is not running")
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("job time budget exceeded")
                if not job["paused"]:
                    notes = "\n".join(job["notes"])
                    job["notes"].clear()
                    return notes
                self._condition.wait(remaining)


class SQLiteJobControls:
    """Local cross-process controls; filesystem permissions protect the state."""

    def __init__(self, path):
        if fcntl is None:
            raise RuntimeError("SQLite job controls require POSIX file locking")
        path = Path(path)
        if not path.is_absolute():
            raise ValueError("control database path must be absolute")
        parent = path.parent.stat()
        if (not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid()
                or parent.st_mode & 0o077):
            raise ValueError("control database directory must be private")
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        try:
            fd = os.open(path, flags, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
                or info.st_mode & 0o077):
            raise ValueError("control database must be a private regular file")
        self._path = str(path.resolve())
        self._owners = {}
        self._owners_lock = threading.Lock()
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, paused INTEGER NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS notes (job_id TEXT NOT NULL, note TEXT NOT NULL)")

    @contextmanager
    def _connect(self, timeout=5):
        db = sqlite3.connect(self._path, timeout=timeout)
        try:
            db.execute("PRAGMA secure_delete=ON")
            with db:
                yield db
        finally:
            db.close()

    def start(self, job_id):
        if not isinstance(job_id, str) or not job_id:
            raise ValueError("job id must be a non-empty string")
        key = hashlib.sha256((self._path + "\0" + job_id).encode()).hexdigest()
        lock_path = Path(self._path).parent / (".control-" + key + ".lock")
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        with self._owners_lock:
            if job_id in self._owners:
                raise ValueError("job already running")
            fd = os.open(lock_path, flags, 0o600)
            try:
                info = os.fstat(fd)
                if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
                        or info.st_mode & 0o077):
                    raise ValueError("control ownership lock must be private")
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise ValueError("job already running") from None
                with self._connect() as db:
                    db.execute("INSERT OR IGNORE INTO jobs VALUES (?, 0)", (job_id,))
                self._owners[job_id] = fd
            except BaseException:
                os.close(fd)
                raise

    def finish(self, job_id):
        with self._owners_lock:
            fd = self._owners.pop(job_id, None)
            if fd is None:
                return
            try:
                with self._connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute("DELETE FROM notes WHERE job_id=?", (job_id,))
                    db.execute("DELETE FROM jobs WHERE id=?", (job_id,))
            finally:
                os.close(fd)

    def status(self, job_id):
        with self._connect() as db:
            row = db.execute("SELECT paused FROM jobs WHERE id=?", (job_id,)).fetchone()
        return {"paused": bool(row[0])} if row is not None else None

    def control(self, job_id, action, note=None):
        if not isinstance(action, str) or action not in {"pause", "resume", "steer"}:
            return None, "invalid_request"
        if action == "steer":
            if not isinstance(note, str) or not note.strip() or len(note) > 500:
                return None, "invalid_request"
        elif note is not None:
            return None, "invalid_request"
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT paused FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                return None, "not_found"
            paused = bool(row[0])
            if action in {"pause", "resume"}:
                desired = action == "pause"
                if paused == desired:
                    return None, "conflict"
                db.execute("UPDATE jobs SET paused=? WHERE id=?", (desired, job_id))
                paused = desired
            else:
                count = db.execute("SELECT count(*) FROM notes WHERE job_id=?", (job_id,)).fetchone()[0]
                if count >= 20:
                    return None, "conflict"
                db.execute("INSERT INTO notes VALUES (?, ?)", (job_id, note))
            return {"job_id": job_id, "paused": paused}, None

    def checkpoint(self, job_id, remaining_seconds):
        deadline = time.monotonic() + max(0, remaining_seconds)
        while True:
            if time.monotonic() >= deadline:
                raise TimeoutError("job time budget exceeded")
            try:
                with self._connect(timeout=min(5, max(0, deadline - time.monotonic()))) as db:
                    db.execute("BEGIN IMMEDIATE")
                    if time.monotonic() >= deadline:
                        raise TimeoutError("job time budget exceeded")
                    row = db.execute("SELECT paused FROM jobs WHERE id=?", (job_id,)).fetchone()
                    if row is None:
                        raise RuntimeError("job is not running")
                    if not row[0]:
                        notes = db.execute(
                            "SELECT note FROM notes WHERE job_id=? ORDER BY rowid", (job_id,)
                        ).fetchall()
                        db.execute("DELETE FROM notes WHERE job_id=?", (job_id,))
                        return "\n".join(note[0] for note in notes)
            except sqlite3.OperationalError:
                if time.monotonic() >= deadline:
                    raise TimeoutError("job time budget exceeded") from None
                raise
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))


def controls_from_environment():
    path = os.environ.get("FACTORY_CONTROL_DB")
    return SQLiteJobControls(path) if path else None
