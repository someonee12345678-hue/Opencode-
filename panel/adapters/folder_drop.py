"""Create a copy-paste handoff without overwriting an earlier request."""

import os
import stat
import tempfile
from pathlib import Path

from panel.adapters.base import Adapter, result


def _publish(temporary, path, content):
    """Publish a fully-written temporary file without replacing another job.

    Linux uses a hard link. Android/Termux Python has no os.link, so an
    exclusive create gives the same no-overwrite and idempotency behavior.
    """
    try:
        if hasattr(os, "link"):
            os.link(temporary, path)
        else:
            # The full UTF-8 payload is written before fsync. Any failure
            # removes only the file this attempt created, never a previous
            # handoff. No existing destination is ever overwritten.
            destination = os.open(
                path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(destination, "wb") as output:
                    output.write(content)
                    output.flush()
                    os.fsync(output.fileno())
            except Exception:
                path.unlink(missing_ok=True)
                raise
    except FileExistsError:
        if not stat.S_ISREG(path.lstat().st_mode) or path.read_bytes() != content:
            raise ValueError("idempotency key reused")


class FolderDropAdapter(Adapter):
    def __init__(self, lane, ledger, *, folder, character_limit):
        super().__init__(lane, ledger)
        self.folder = Path(folder)
        if not isinstance(character_limit, int) or isinstance(character_limit, bool) or character_limit < 1:
            raise ValueError("character_limit must be a positive integer")
        self.character_limit = character_limit

    def _run(self, job):
        if job["payload_ref"] is not None:
            raise ValueError("references must be resolved by the caller")
        text = job["payload"]["request"]
        if not isinstance(text, str) or not text.strip() or len(text) > self.character_limit:
            raise ValueError("invalid handoff request")
        content = text.encode("utf-8")
        path = self.folder / (job["idempotency_key"] + ".txt")
        fd, temporary = tempfile.mkstemp(prefix=".handoff-", dir=self.folder)
        try:
            with os.fdopen(fd, "wb") as output:
                output.write(content)
                output.flush()
                os.fsync(output.fileno())
            _publish(temporary, path, content)
        finally:
            os.unlink(temporary)
        return result(job, "queued", output={"file": str(path)})
