"""The switchboard: local token-saving protocol layer between AIs and everything.

Modules:
- compression: compact key encoding (yaml_mini style) + gzip over a threshold
- diffsnap:    diff-only updates against stored local snapshots
- hashcache:   seen-hash cache so a file is never re-read by an AI
- savings:     tokens-per-job estimates from payload sizes, for /v1/savings
"""

from .compression import (
    DEFAULT_THRESHOLD,
    pack,
    pack_handoff,
    pack_message,
    unpack,
    unpack_handoff,
    unpack_message,
)
from .diffsnap import SnapshotStore
from .hashcache import SeenHashCache, send_once
from .savings import savings_from_ledger

__all__ = [
    "DEFAULT_THRESHOLD",
    "SnapshotStore",
    "SeenHashCache",
    "pack",
    "pack_handoff",
    "pack_message",
    "savings_from_ledger",
    "send_once",
    "unpack",
    "unpack_handoff",
    "unpack_message",
]
