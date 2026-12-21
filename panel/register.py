"""Load the evidence-backed lane register."""

import json
from pathlib import Path

from panel.envelope import KINDS


def load_register(path=None):
    path = Path(path) if path is not None else Path(__file__).with_name("register.json")
    with path.open(encoding="utf-8") as source:
        lanes = json.load(source)["lanes"]
    names = set()
    for lane in lanes:
        name = lane["name"]
        if not isinstance(name, str) or not name or name in names:
            raise ValueError("lane names must be unique nonempty strings")
        names.add(name)
        if any(not isinstance(lane.get(field), str) or not lane[field]
               for field in ("model", "version", "problems", "workaround")):
            raise ValueError("lane model, version, problems and workaround must be recorded")
        if not isinstance(lane["on"], bool) or not isinstance(lane["kid_safe"], bool):
            raise ValueError("lane switches must be boolean")
        if not isinstance(lane["automatic"], bool):
            raise ValueError("automatic must be boolean")
        if not isinstance(lane.get("owner_only", False), bool):
            raise ValueError("owner_only must be boolean")
        if set(lane["capabilities"]) != KINDS or any(
            value not in {"strong", "ok", "weak", "unknown"}
            for value in lane["capabilities"].values()
        ):
            raise ValueError("invalid capability cells")
    return lanes
