"""SQLite schema and domain constants for the master conversation log store."""
from __future__ import annotations

VALID_BADGES: tuple[str, ...] = ("🟢", "🔴", "🩶")
VALID_NODE_KINDS: tuple[str, ...] = (
    "project",
    "decision",
    "build",
    "job",
    "thread",
    "helpthread",
)
VALID_NODE_STATES: tuple[str, ...] = (
    "pending",
    "proposal",
    "approved",
    "done",
    "dead_end",
)
VALID_TAGS: tuple[str, ...] = (
    "signal",
    "noise",
    "done",
    "decision",
    "howto",
)

MESSAGE_COLUMNS: tuple[str, ...] = (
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
    "sha256",
    "prev_hash",
    "badge",
    "legal",
    "secret_marks",
)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    conversation TEXT NOT NULL,
    parent_id TEXT,
    author TEXT NOT NULL,
    role TEXT NOT NULL,
    ts_utc TEXT NOT NULL,
    ts_vancouver TEXT NOT NULL,
    corr_id TEXT NOT NULL UNIQUE,
    text TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    prev_hash TEXT NOT NULL,
    badge TEXT NOT NULL CHECK (badge IN ('🟢', '🔴', '🩶')),
    legal INTEGER NOT NULL DEFAULT 0 CHECK (legal IN (0, 1)),
    secret_marks INTEGER NOT NULL DEFAULT 0 CHECK (secret_marks >= 0)
);

CREATE TABLE IF NOT EXISTS nodes (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('project', 'decision', 'build', 'job', 'thread', 'helpthread')),
    parent_id TEXT REFERENCES nodes(id),
    title TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'proposal', 'approved', 'done', 'dead_end')),
    opened TEXT NOT NULL,
    closed TEXT
);

CREATE TABLE IF NOT EXISTS pointers (
    node_id TEXT NOT NULL REFERENCES nodes(id),
    message_id TEXT NOT NULL REFERENCES messages(id),
    seq INTEGER NOT NULL,
    PRIMARY KEY (node_id, message_id),
    UNIQUE (node_id, seq)
);

CREATE TABLE IF NOT EXISTS tags (
    message_id TEXT NOT NULL REFERENCES messages(id),
    tag TEXT NOT NULL CHECK (tag IN ('signal', 'noise', 'done', 'decision', 'howto')),
    by TEXT NOT NULL,
    at TEXT NOT NULL,
    PRIMARY KEY (message_id, tag)
);

CREATE TABLE IF NOT EXISTS summaries (
    node_id TEXT PRIMARY KEY REFERENCES nodes(id),
    decided TEXT NOT NULL DEFAULT '',
    built TEXT NOT NULL DEFAULT '',
    raw_count INTEGER NOT NULL DEFAULT 0 CHECK (raw_count >= 0),
    made_by TEXT NOT NULL,
    made_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS changes (
    change_id TEXT PRIMARY KEY CHECK (change_id LIKE 'CHG-%'),
    message_id TEXT NOT NULL REFERENCES messages(id),
    what TEXT NOT NULL,
    files TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'open'
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation);
CREATE INDEX IF NOT EXISTS idx_messages_source ON messages(source);
CREATE INDEX IF NOT EXISTS idx_messages_ts_utc ON messages(ts_utc);
CREATE INDEX IF NOT EXISTS idx_messages_ts_vancouver ON messages(ts_vancouver);
CREATE INDEX IF NOT EXISTS idx_messages_legal ON messages(legal);
CREATE INDEX IF NOT EXISTS idx_nodes_parent_opened ON nodes(parent_id, opened, id);
CREATE INDEX IF NOT EXISTS idx_pointers_node_seq ON pointers(node_id, seq);
CREATE INDEX IF NOT EXISTS idx_pointers_message ON pointers(message_id);
CREATE INDEX IF NOT EXISTS idx_tags_tag_message ON tags(tag, message_id);
CREATE INDEX IF NOT EXISTS idx_changes_message ON changes(message_id);

CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
    text,
    content='messages',
    content_rowid='rowid',
    tokenize='unicode61'
);

CREATE TRIGGER IF NOT EXISTS messages_fts_ai AFTER INSERT ON messages BEGIN
    INSERT INTO messages_fts(rowid, text) VALUES (new.rowid, new.text);
END;

CREATE TRIGGER IF NOT EXISTS messages_fts_ad AFTER DELETE ON messages BEGIN
    INSERT INTO messages_fts(messages_fts, rowid, text) VALUES ('delete', old.rowid, old.text);
END;

CREATE TRIGGER IF NOT EXISTS messages_fts_au AFTER UPDATE ON messages BEGIN
    INSERT INTO messages_fts(messages_fts, rowid, text) VALUES ('delete', old.rowid, old.text);
    INSERT INTO messages_fts(rowid, text) VALUES (new.rowid, new.text);
END;

CREATE VIRTUAL TABLE IF NOT EXISTS summaries_fts USING fts5(
    decided,
    built,
    content='summaries',
    content_rowid='rowid',
    tokenize='unicode61'
);

CREATE TRIGGER IF NOT EXISTS summaries_fts_ai AFTER INSERT ON summaries BEGIN
    INSERT INTO summaries_fts(rowid, decided, built) VALUES (new.rowid, new.decided, new.built);
END;

CREATE TRIGGER IF NOT EXISTS summaries_fts_ad AFTER DELETE ON summaries BEGIN
    INSERT INTO summaries_fts(summaries_fts, rowid, decided, built)
    VALUES ('delete', old.rowid, old.decided, old.built);
END;

CREATE TRIGGER IF NOT EXISTS summaries_fts_au AFTER UPDATE ON summaries BEGIN
    INSERT INTO summaries_fts(summaries_fts, rowid, decided, built)
    VALUES ('delete', old.rowid, old.decided, old.built);
    INSERT INTO summaries_fts(rowid, decided, built) VALUES (new.rowid, new.decided, new.built);
END;
"""
