"""Create a copy-paste handoff without overwriting an earlier request."""

import os
import stat
import tempfile
from pathlib import Path

from panel.adapters.base import Adapter, result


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
            try:
                os.link(temporary, path)
            except FileExistsError:
                if not stat.S_ISREG(path.lstat().st_mode) or path.read_bytes() != content:
                    raise ValueError("idempotency key reused")
        finally:
            os.unlink(temporary)
        return result(job, "queued", output={"file": str(path)})
