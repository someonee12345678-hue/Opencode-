"""Single hash-chain module for the master conversation log (issue #796, 0.3).

Every row in a conversation links to the row before it via ``prev_hash`` and
commits to all stored row fields via ``sha256``. Modifying any stored byte
invalidates the hash at that exact row and every row that follows it.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

GENESIS_HASH = "0" * 64

CHAIN_FIELDS: tuple[str, ...] = (
    "id",
    "source",
    "conversation",
    "parent_id",
    "author",
    "role",
    "ts_utc",
    "ts_vancouver",
    "corr_id",
    "text",
    "badge",
    "legal",
    "secret_marks",
)


@dataclass(frozen=True)
class ChainFailure:
    """Details of the first broken row detected in a hash chain."""

    conversation: str
    index: int
    message_id: str
    reason: str
    expected_prev_hash: str
    actual_prev_hash: str
    expected_sha256: str
    actual_sha256: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "conversation": self.conversation,
            "index": self.index,
            "message_id": self.message_id,
            "reason": self.reason,
            "expected_prev_hash": self.expected_prev_hash,
            "actual_prev_hash": self.actual_prev_hash,
            "expected_sha256": self.expected_sha256,
            "actual_sha256": self.actual_sha256,
        }


@dataclass(frozen=True)
class ChainVerificationResult:
    """Result of walking one or all conversation hash chains."""

    ok: bool
    checked_conversations: int
    checked_rows: int
    first_failure: ChainFailure | None = None
    failures: list[ChainFailure] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "checked_conversations": self.checked_conversations,
            "checked_rows": self.checked_rows,
            "first_failure": self.first_failure.to_dict() if self.first_failure else None,
            "failures": [f.to_dict() for f in self.failures],
        }


def canonical_payload(row: Mapping[str, Any], prev_hash: str) -> bytes:
    """Build deterministic UTF-8 bytes covering ``prev_hash`` and all stored row fields."""
    payload: dict[str, Any] = {"prev_hash": prev_hash}
    for name in CHAIN_FIELDS:
        val = row[name]
        if name == "legal":
            val = 1 if bool(val) else 0
        elif name == "secret_marks":
            val = int(val)
        payload[name] = val
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def compute_row_hash(row: Mapping[str, Any], prev_hash: str) -> str:
    """Compute the SHA-256 chain hash for a stored message row."""
    return hashlib.sha256(canonical_payload(row, prev_hash)).hexdigest()


def verify_chain(
    rows: Iterable[Mapping[str, Any]],
    conversation: str | None = None,
) -> ChainVerificationResult:
    """Walk one conversation's rows in order and identify the first broken row."""
    expected_prev = GENESIS_HASH
    checked = 0
    for idx, row in enumerate(rows):
        checked += 1
        conv = conversation if conversation is not None else str(row.get("conversation", ""))
        msg_id = str(row.get("id", ""))
        actual_prev = str(row.get("prev_hash", ""))
        actual_sha = str(row.get("sha256", ""))
        expected_sha = compute_row_hash(row, expected_prev)

        if actual_prev != expected_prev:
            failure = ChainFailure(
                conversation=conv,
                index=idx,
                message_id=msg_id,
                reason="prev_hash mismatch",
                expected_prev_hash=expected_prev,
                actual_prev_hash=actual_prev,
                expected_sha256=expected_sha,
                actual_sha256=actual_sha,
            )
            return ChainVerificationResult(
                ok=False,
                checked_conversations=1,
                checked_rows=checked,
                first_failure=failure,
                failures=[failure],
            )

        if actual_sha != expected_sha:
            failure = ChainFailure(
                conversation=conv,
                index=idx,
                message_id=msg_id,
                reason="sha256 mismatch (stored byte modified)",
                expected_prev_hash=expected_prev,
                actual_prev_hash=actual_prev,
                expected_sha256=expected_sha,
                actual_sha256=actual_sha,
            )
            return ChainVerificationResult(
                ok=False,
                checked_conversations=1,
                checked_rows=checked,
                first_failure=failure,
                failures=[failure],
            )

        expected_prev = actual_sha

    return ChainVerificationResult(
        ok=True,
        checked_conversations=1,
        checked_rows=checked,
        first_failure=None,
        failures=[],
    )


def verify_all_chains(
    rows_by_conversation: Mapping[str, Iterable[Mapping[str, Any]]],
) -> ChainVerificationResult:
    """Walk every conversation chain and report the first broken row (and all broken chains)."""
    checked_conversations = 0
    checked_rows = 0
    failures: list[ChainFailure] = []
    for conv in sorted(rows_by_conversation):
        res = verify_chain(rows_by_conversation[conv], conversation=conv)
        checked_conversations += 1
        checked_rows += res.checked_rows
        if res.first_failure is not None:
            failures.append(res.first_failure)

    return ChainVerificationResult(
        ok=len(failures) == 0,
        checked_conversations=checked_conversations,
        checked_rows=checked_rows,
        first_failure=failures[0] if failures else None,
        failures=failures,
    )
