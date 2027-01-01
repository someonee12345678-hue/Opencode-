# Master Conversation Log Store (`panel.botlog`)

Part 0 of `#744` (issue `#796`). Pure Python standard library only (`sqlite3` with FTS5, `hashlib`, `json`, `zoneinfo`, `subprocess`). No network, no third-party packages.

## 1. Where the data lives (and what stays out of `Opencode-`)

- **Code:** lives in `panel/botlog/` inside this public repository.
- **Data:** lives **outside every repository**, in `~/botlog/` on the phone by default.
- **Configuration:** the panel and CLI resolve the directory in order:
  1. explicit `botlog_dir` argument / `--dir` flag;
  2. `BOTLOG_DIR` environment variable;
  3. default `~/botlog`.
- **Single store (no second SQLite file):** everything — verbatim messages, tree nodes, ordered pointers, tags, summaries, change register, and FTS5 indexes — lives in one file: `<BOTLOG_DIR>/botlog.sqlite`.
- **Daily mirror:** every stored message is mirrored as one JSON line in `<BOTLOG_DIR>/YYYY-MM-DD.jsonl` using the message's **America/Vancouver** calendar date.
- **Private git history:** `<BOTLOG_DIR>` keeps its own private git repository (`git init` inside `BOTLOG_DIR`). Each `import_messages()` run checkpoints WAL and creates one commit with a hash and timestamp. Synced only across Micah's own devices via Syncthing.
- **Public repo guard:** no `*.jsonl`, `*.sqlite*`, or `botlog/` data path ever goes in `Opencode-`. `.gitignore` blocks them and `panel/botlog/tests/test_botlog_core.py` fails if any is staged.

## 2. Database schema (`botlog.sqlite`)

### `messages`
Verbatim capture table. `text` is stored byte for byte as received, except recognized secret/key/token patterns (API keys including Google `AQ.`, Telegram bot tokens, URL logins `scheme://user:pass@host`, `PASSWORD=<value>`, `password is: <value>`, JWTs, Bearer tokens, PEM keys) are replaced in place with `[secret removed sha256:<first 12>]` and counted in `secret_marks`. Ordinary sentences containing the word "password" are left untouched. Secrets appearing in message metadata (`id`, `source`, `conversation`, `parent_id`, `author`, `role`, `corr_id`) as well as `nodes.title`, `summaries`, `tags.by`, and `changes` are also cleaned before storage so raw secrets never land in SQLite or JSONL. Nothing else is ever changed. Daily JSONL mirrors are split strictly on `\n` so Unicode line separators (`U+2028`, `U+2029`, `U+0085`), `\r\n`, and NUL bytes round-trip and verify cleanly.

| Column | Type / Constraint | Purpose |
| --- | --- | --- |
| `id` | `TEXT PRIMARY KEY` | Stable message ID (preserved on re-import so order never changes) |
| `source` | `TEXT NOT NULL` | Originating system (`chatgpt`, `claude`, `panel`, `hermes`, etc.) |
| `conversation` | `TEXT NOT NULL` | Conversation identifier; hash chains are linked per `conversation` |
| `parent_id` | `TEXT` | Optional parent message ID (supports branched conversations) |
| `author` | `TEXT NOT NULL` | Speaker name |
| `role` | `TEXT NOT NULL` | Speaker role (`user`, `assistant`, `system`, `tool`) |
| `ts_utc` | `TEXT NOT NULL` | ISO-8601 UTC timestamp |
| `ts_vancouver` | `TEXT NOT NULL` | ISO-8601 `America/Vancouver` timestamp |
| `corr_id` | `TEXT NOT NULL UNIQUE` | `CORR-YYYYMMDD-<SOURCECODE>-NNNN` using the Vancouver calendar date |
| `text` | `TEXT NOT NULL` | Exact UTF-8 message text (with in-place secret markers only) |
| `sha256` | `TEXT NOT NULL` | Chain hash over `prev_hash` and all stored row fields (`panel/botlog/chain.py`) |
| `prev_hash` | `TEXT NOT NULL` | Prior row's `sha256` in the same `conversation`, or `0`×64 (`GENESIS_HASH`) |
| `badge` | `TEXT NOT NULL` (`🟢`, `🔴`, `🩶`) | Visual status badge |
| `legal` | `INTEGER NOT NULL DEFAULT 0` (`0` or `1`) | Legal-content flag; never returned to DeepSeek lanes or public outputs |
| `secret_marks` | `INTEGER NOT NULL DEFAULT 0` | Count of secret tokens replaced in `text` |

### `nodes`
Project/work tree structure.

| Column | Type / Constraint | Purpose |
| --- | --- | --- |
| `id` | `TEXT PRIMARY KEY` | Node identifier |
| `kind` | `project\|decision\|build\|job\|thread\|helpthread` | Node kind |
| `parent_id` | `TEXT REFERENCES nodes(id)` | Parent node (`NULL` for roots) |
| `title` | `TEXT NOT NULL` | Human-readable title |
| `state` | `pending\|proposal\|approved\|done\|dead_end` | Lifecycle state |
| `opened` | `TEXT NOT NULL` | ISO-8601 opened timestamp |
| `closed` | `TEXT` | Optional ISO-8601 closed timestamp |

### `pointers`
Ordered links attaching messages to nodes. A single message can sit under more than one node (`PRIMARY KEY (node_id, message_id)`, `UNIQUE (node_id, seq)`).

| Column | Type | Purpose |
| --- | --- | --- |
| `node_id` | `TEXT NOT NULL REFERENCES nodes(id)` | Target node |
| `message_id` | `TEXT NOT NULL REFERENCES messages(id)` | Target message |
| `seq` | `INTEGER NOT NULL` | Ascending order within `node_id` (enables `next`/`previous` inside a node and across sibling nodes) |

### `tags`
Non-destructive classification tags (`PRIMARY KEY (message_id, tag)`). Tagging never modifies `messages.text`.

| Column | Type / Constraint | Purpose |
| --- | --- | --- |
| `message_id` | `TEXT NOT NULL REFERENCES messages(id)` | Tagged message |
| `tag` | `signal\|noise\|done\|decision\|howto` | Tag value |
| `by` | `TEXT NOT NULL` | Tagger identity (`micah`, `rule`, `cli`, model name) |
| `at` | `TEXT NOT NULL` | ISO-8601 timestamp |

### `summaries`
Compact node summaries indexed alongside raw messages in FTS5 (`PRIMARY KEY (node_id)`). Raw messages are never deleted or altered.

| Column | Type | Purpose |
| --- | --- | --- |
| `node_id` | `TEXT PRIMARY KEY REFERENCES nodes(id)` | Summarized node |
| `decided` | `TEXT NOT NULL` | What was decided |
| `built` | `TEXT NOT NULL` | What was built |
| `raw_count` | `INTEGER NOT NULL` | Count of raw messages covered |
| `made_by` | `TEXT NOT NULL` | Author/model that produced the summary |
| `made_at` | `TEXT NOT NULL` | ISO-8601 timestamp |

### `changes`
Change register linked back to source messages.

| Column | Type / Constraint | Purpose |
| --- | --- | --- |
| `change_id` | `TEXT PRIMARY KEY CHECK (change_id LIKE 'CHG-%')` | Change register ID (`CHG-…`) |
| `message_id` | `TEXT NOT NULL REFERENCES messages(id)` | Source message |
| `what` | `TEXT NOT NULL` | Plain description of the change |
| `files` | `TEXT NOT NULL DEFAULT '[]'` | JSON list (or string) of affected files |
| `status` | `TEXT NOT NULL DEFAULT 'open'` | Current status |

### FTS5 virtual tables
- `messages_fts(text)` — external-content FTS5 index synced to `messages` via `AFTER INSERT / DELETE / UPDATE` triggers (`unicode61` tokenizer).
- `summaries_fts(decided, built)` — external-content FTS5 index synced to `summaries` via triggers.

## 3. Hash chain (`panel/botlog/chain.py`)

One small reusable chain module owns all hashing and verification:
- `GENESIS_HASH = "0" * 64`
- `compute_row_hash(row, prev_hash)` hashes canonical UTF-8 JSON (`sort_keys=True`, `ensure_ascii=False`) covering `prev_hash` and all 13 non-hash message columns (`id`, `source`, `conversation`, `parent_id`, `author`, `role`, `ts_utc`, `ts_vancouver`, `corr_id`, `text`, `badge`, `legal`, `secret_marks`).
- `verify_chain(rows, conversation=None)` and `verify_all_chains(rows_by_conversation)` walk every conversation in insertion order and return a `ChainVerificationResult` naming the exact first broken row (`conversation`, `index`, `message_id`, `reason`).
- `BotLogStore.verify(check_jsonl=True)` verifies every SQLite chain and checks every daily `YYYY-MM-DD.jsonl` mirror file byte for byte against SQLite.

## 4. Python API (`BotLogStore`)

All storage sits behind one plain Python class, `panel.botlog.BotLogStore`, for jobs `#760`–`#764` to build on directly:

```python
from panel.botlog import BotLogStore

with BotLogStore() as store:  # uses $BOTLOG_DIR or ~/botlog
    msg = store.add_message(
        source="panel",
        conversation="conv-1",
        author="micah",
        role="user",
        text="Build the master log store.",
        badge="🟢",
        legal=False,
    )
    hits = store.search("master log", lane="claude", public=False)
    ver = store.verify()
    assert ver.ok
```

### Key methods on `BotLogStore`

| Group | Method | Notes |
| --- | --- | --- |
| Lifecycle | `BotLogStore(botlog_dir=None, *, auto_git=True)`, `.close()`, context manager | Creates `botlog.sqlite` and schema on open |
| Capture | `add_message(*, source, conversation, author, role, text, id=None, parent_id=None, ts_utc=None, badge='🟢', legal=False, corr_id=None, commit_git=False)` | Serialized across processes (`flock` + `BEGIN IMMEDIATE` + `busy_timeout`), redacts secrets across text & metadata, hashes chain, writes SQLite + daily JSONL |
| Batch import | `import_messages(records, *, commit_git=None, commit_message=None)` | Idempotent by `id` (never reorders or duplicates; existing IDs with changed text keep the first copy and are listed in `conflicts`), single `BEGIN IMMEDIATE` transaction, one private git commit per run |
| Private git | `commit_import_run(message=None)` | Checkpoints WAL, initializes `.git` inside `BOTLOG_DIR` if needed, commits changes, returns commit hash + timestamp |
| Read | `get_message(message_id, *, lane=None, public=False)` | Returns `None` for `legal=1` when caller is DeepSeek or public |
| Read | `list_messages(*, conversation=None, source=None, since=None, until=None, limit=None, lane=None, public=False)` | Insertion/chain order (`rowid ASC`), legal-filtered |
| Verify | `verify(*, check_jsonl=True)` | Walks every conversation chain + daily JSONL mirrors; returns `ChainVerificationResult` |
| Tree | `create_node(...)`, `get_node(node_id)`, `list_nodes(...)`, `update_node_state(node_id, state, closed=None)` | Manages `nodes` hierarchy |
| Pointers | `add_pointer(node_id, message_id, *, seq=None)`, `node_messages(node_id, *, lane=None, public=False)` | Ordered pointers; a message may belong to multiple nodes |
| Navigation | `next_message(message_id, *, node_id=None, cross_siblings=True, lane=None, public=False)` / `previous_message(...)` | Walks inside a node and across sibling nodes (ordered by `opened, id`), or within a conversation when `node_id` is omitted; skips `legal=1` rows for DeepSeek/public |
| Tags | `tag_message(message_id, tag, *, by='system', at=None)`, `get_tags(message_id)` | Non-destructive tagging (`signal\|noise\|done\|decision\|howto`) |
| Summaries | `set_summary(node_id, *, decided, built, raw_count, made_by, made_at=None)`, `get_summary(node_id, *, lane=None, public=False)` | Indexed in `summaries_fts`; hidden for DeepSeek/public if node links to any `legal=1` message |
| Changes | `add_change(*, change_id, message_id, what, files=(), status='open')`, `list_changes(*, since=None, status=None, lane=None, public=False)` | Enforces `CHG-` prefix; legal-filtered |
| Search | `search(query, *, source=None, conversation=None, node_id=None, tag=None, since=None, until=None, include_summaries=True, limit=50, lane=None, public=False)` | FTS5 over `messages.text` and `summaries`, < 200 ms on 10,000 messages, strict DeepSeek/public `legal` exclusion |

### Legal isolation rule (AGENTS.md rule 8)
Every read/search/navigation/summary/change method accepts `lane` and `public`. Whenever `public=True` or `"deepseek"` appears anywhere in `lane` (case-insensitive), SQL queries exclude every `legal = 1` message and any summary or change record linked to a `legal = 1` message.

## 5. Command-line interface (`python -m panel.botlog`)

Global flags: `--dir <path>` (overrides `BOTLOG_DIR`) and `--json` (machine-readable output).

```bash
# Append one message
python -m panel.botlog add --source panel --conversation c1 --author micah --role user --text "Hello world"

# Idempotent batch import from a JSON or JSONL file (creates one private git commit in BOTLOG_DIR)
python -m panel.botlog import /path/to/export.jsonl

# FTS5 search (with optional DeepSeek/public legal filtering)
python -m panel.botlog search "master log" --limit 20
python -m panel.botlog search "master log" --lane deepseek
python -m panel.botlog search "master log" --public

# Step forward/backward in a conversation or inside a node (crossing siblings by default)
python -m panel.botlog next msg-1 --node job-1
python -m panel.botlog previous msg-2 --node job-1

# Tag a message
python -m panel.botlog tag msg-1 decision --by micah

# Verify every conversation hash chain and daily JSONL mirror (exits non-zero on tamper)
python -m panel.botlog verify
```

## 6. Notes for downstream jobs (`#760`–`#764`)

- **#760 (importers):** feed normalized dicts into `BotLogStore.import_messages()` with stable source-derived `id`s; re-runs are idempotent and preserve order and hashes automatically.
- **#761 (log commands across 4 doors):** call `BotLogStore.search`, `get_message`, `node_messages`, `next_message`, `previous_message`, `list_nodes`, `get_summary`, and `list_changes`, always forwarding caller `lane` and `public`.
- **#762 (panel UI):** read tree nodes, summaries, and paged pointers from `BotLogStore`; raw text stays folded until tapped.
- **#763 (auto-shrink & tagger):** write tags via `tag_message`, create `helpthread` nodes + `add_pointer` links (never copying raw rows), and write node summaries via `set_summary`.
- **#764 (retire legacy stores):** point legacy writers to this document and reuse `panel/botlog/chain.py` as the single chain implementation.
