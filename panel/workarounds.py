"""Track lane version changes and retain owner-review flags in the routing log."""

import json
import os
import tempfile
from pathlib import Path


class WorkaroundMonitor:
    def __init__(self, state_path, ledger):
        self.state_path = Path(state_path)
        self.ledger = ledger

    def refresh(self, lanes, check):
        if not callable(check):
            raise ValueError("a workaround check callback is required")
        self.state_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.ledger.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            previous = json.loads(self.state_path.read_text(encoding="utf-8"))
            if not isinstance(previous, dict):
                previous = {}
        except (OSError, ValueError):
            previous = {}

        current = {}
        flagged = []
        for lane in lanes:
            name = lane["name"]
            identity = {
                "model": lane.get("model", "unknown"),
                "version": lane.get("version", "unknown"),
            }
            prior = previous.get(name)
            current[name] = identity
            if prior == identity:
                continue
            workarounds = lane.get("workarounds")
            if workarounds is None:
                workaround = lane.get("workaround", "unknown")
                workarounds = ([{"id": "known-workaround", "description": workaround}]
                               if workaround != "unknown" else [])
            for item in workarounds:
                needed = check(lane, item)
                if needed is not None and type(needed) is not bool:
                    raise ValueError("workaround check must return true, false or unknown")
                if needed is False:
                    flag = {"lane": name, "workaround": item.get("id", "known-workaround")}
                    self.ledger.append(
                        event="workaround_no_longer_needed", lane=name, kind="code",
                        privacy="public", error=None, next_action="owner_review",
                    )
                    flagged.append(flag)

        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=self.state_path.parent,
            prefix=".workarounds-", delete=False,
        ) as temporary:
            temporary.write(json.dumps(current, sort_keys=True) + "\n")
            temporary_path = Path(temporary.name)
        os.chmod(temporary_path, 0o600)
        temporary_path.replace(self.state_path)
        return flagged
