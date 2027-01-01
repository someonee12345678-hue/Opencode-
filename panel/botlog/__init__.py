"""Master conversation log store (Part 0 of #744, issue #796).

Pure Python standard library only. Storage lives outside every git repository
(default ``$BOTLOG_DIR`` or ``~/botlog``) behind :class:`BotLogStore`.
"""
from panel.botlog.chain import (
    GENESIS_HASH,
    ChainFailure,
    ChainVerificationResult,
    canonical_payload,
    compute_row_hash,
    verify_all_chains,
    verify_chain,
)
from panel.botlog.guard import (
    check_repo_staged_log_data,
    find_forbidden_staged_paths,
    is_forbidden_staged_path,
)
from panel.botlog.redact import make_secret_marker, sanitize_text
from panel.botlog.schema import (
    MESSAGE_COLUMNS,
    VALID_BADGES,
    VALID_NODE_KINDS,
    VALID_NODE_STATES,
    VALID_TAGS,
)
from panel.botlog.store import (
    DEFAULT_DB_FILENAME,
    BotLogStore,
    is_legal_blocked,
    resolve_botlog_dir,
)

__all__ = [
    "BotLogStore",
    "ChainFailure",
    "ChainVerificationResult",
    "DEFAULT_DB_FILENAME",
    "GENESIS_HASH",
    "MESSAGE_COLUMNS",
    "VALID_BADGES",
    "VALID_NODE_KINDS",
    "VALID_NODE_STATES",
    "VALID_TAGS",
    "canonical_payload",
    "check_repo_staged_log_data",
    "compute_row_hash",
    "find_forbidden_staged_paths",
    "is_forbidden_staged_path",
    "is_legal_blocked",
    "make_secret_marker",
    "resolve_botlog_dir",
    "sanitize_text",
    "verify_all_chains",
    "verify_chain",
]
