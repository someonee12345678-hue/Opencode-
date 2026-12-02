#!/usr/bin/env python3
"""Build the research library full-text index at research/library/library.db.

The index contains every card in research/library/cards/ and every abstract in
research/arxiv/2026/index.csv. SQLite FTS5 is used when available; otherwise a
plain table with simple word scoring is written and searched.

Standard library only.
"""

import os
import re
import sqlite3
import sys
import tempfile
import textwrap
from pathlib import Path

import common

STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "with", "is",
    "are", "was", "were", "be", "been", "being", "by", "as", "at", "from",
    "that", "this", "these", "those", "it", "its", "how", "what", "which",
    "who", "why", "when", "where", "does", "do", "did", "not", "no", "but",
    "can", "could", "should", "would", "about", "into", "over", "under",
    "than", "then", "so", "if", "we", "our", "you", "your", "they", "their",
    "he", "she", "his", "her", "i", "me", "my", "us", "them", "also", "may",
    "might", "more", "most", "such", "any", "all", "each", "other", "only",
    "own", "same", "very", "just", "up", "out", "off", "down", "again",
    "further", "once", "here", "there", "both", "few", "many", "some", "will",
    "shall", "must", "has", "have", "had", "use", "used", "using", "one",
}

WORD_RE = re.compile(r"[a-z0-9]+")
WS_RE = re.compile(r"\s+")


def fts5_available():
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE VIRTUAL TABLE fts_probe USING fts5(x)")
        return True
    except sqlite3.OperationalError:
        return False
    finally:
        conn.close()


def tokens(text):
    return [word for word in WORD_RE.findall((text or "").lower())]


def query_terms(question):
    words = tokens(question)
    useful = [word for word in words if word not in STOPWORDS and len(word) > 1]
    return useful or words


def _card_id(path):
    return Path(path).stem


def _card_path_label(path):
    path = Path(path).resolve()
    try:
        return os.path.relpath(str(path), str(common.REPO_ROOT))
    except ValueError:
        return str(path)


def _documents(index_csv, cards_dir):
    docs = []
    index_rows = common.load_index(index_csv)
    cards_dir = Path(cards_dir)
    card_files = sorted(cards_dir.glob("*.md")) if cards_dir.exists() else []
    card_map = {_card_id(card): card for card in card_files}

    for row in index_rows:
        arxiv_id = row.get("arxiv_id", "")
        card = card_map.get(arxiv_id)
        docs.append({
            "arxiv_id": arxiv_id,
            "kind": "abstract",
            "title": row.get("title", ""),
            "link": row.get("link", ""),
            "card_path": _card_path_label(card) if card else "",
            "body": row.get("abstract", ""),
        })

    by_id = {row.get("arxiv_id", ""): row for row in index_rows}
    for card in card_files:
        try:
            body = card.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        arxiv_id = _card_id(card)
        row = by_id.get(arxiv_id, {})
        docs.append({
            "arxiv_id": arxiv_id,
            "kind": "card",
            "title": row.get("title", "") or arxiv_id,
            "link": row.get("link", "https://arxiv.org/abs/" + arxiv_id),
            "card_path": _card_path_label(card),
            "body": body,
        })
    return docs


def _create_schema(conn, mode):
    conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    conn.execute("INSERT INTO meta (key, value) VALUES ('mode', ?)", (mode,))
    if mode == "fts5":
        conn.execute(
            "CREATE VIRTUAL TABLE docs USING fts5("
            "arxiv_id UNINDEXED, kind UNINDEXED, title, link UNINDEXED, "
            "card_path UNINDEXED, body)"
        )
    else:
        conn.execute(
            "CREATE TABLE docs (id INTEGER PRIMARY KEY, arxiv_id TEXT, "
            "kind TEXT, title TEXT, link TEXT, card_path TEXT, body TEXT)"
        )


def _insert_docs(conn, docs, mode):
    if mode == "fts5":
        conn.executemany(
            "INSERT INTO docs (arxiv_id, kind, title, link, card_path, body) "
            "VALUES (:arxiv_id, :kind, :title, :link, :card_path, :body)",
            docs,
        )
    else:
        conn.executemany(
            "INSERT INTO docs (arxiv_id, kind, title, link, card_path, body) "
            "VALUES (:arxiv_id, :kind, :title, :link, :card_path, :body)",
            docs,
        )


def build(db_path, index_csv=None, cards_dir=None, force_plain=False):
    """(Re)build the database. Returns the mode used: 'fts5' or 'plain'."""
    db_path = Path(db_path)
    index_csv = Path(index_csv or common.INDEX_CSV)
    cards_dir = Path(cards_dir or common.CARDS_DIR)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    docs = _documents(index_csv, cards_dir)
    mode = "fts5"
    if force_plain or not fts5_available():
        mode = "plain"

    fd, tmp = tempfile.mkstemp(prefix=db_path.name + ".", suffix=".tmp",
                               dir=str(db_path.parent))
    os.close(fd)
    conn = None
    try:
        conn = sqlite3.connect(tmp)
        try:
            _create_schema(conn, mode)
            _insert_docs(conn, docs, mode)
            conn.commit()
        except sqlite3.OperationalError:
            if mode != "fts5":
                raise
            conn.close()
            conn = sqlite3.connect(tmp)
            conn.execute("DROP TABLE IF EXISTS docs")
            conn.execute("DELETE FROM meta")
            mode = "plain"
            _create_schema(conn, mode)
            _insert_docs(conn, docs, mode)
            conn.commit()
    finally:
        if conn is not None:
            conn.close()

    os.replace(tmp, db_path)
    for suffix in ("-journal", "-wal", "-shm"):
        leftover = Path(str(db_path) + suffix)
        if leftover.exists():
            try:
                leftover.unlink()
            except OSError:
                pass
    return mode


def sources(index_csv=None, cards_dir=None):
    index_csv = Path(index_csv or common.INDEX_CSV)
    cards_dir = Path(cards_dir or common.CARDS_DIR)
    found = []
    if index_csv.exists():
        found.append(index_csv)
    if cards_dir.exists():
        found.extend(sorted(cards_dir.glob("*.md")))
    return found


def ensure_index(db_path=None, index_csv=None, cards_dir=None,
                 force_plain=False):
    """Rebuild only when library.db is missing or older than its sources."""
    db_path = Path(db_path or common.DB_PATH)
    source_files = sources(index_csv, cards_dir)
    if not db_path.exists():
        build(db_path, index_csv, cards_dir, force_plain=force_plain)
        return True
    newest = max((p.stat().st_mtime for p in source_files), default=0)
    if newest > db_path.stat().st_mtime:
        build(db_path, index_csv, cards_dir, force_plain=force_plain)
        return True
    return False


def _db_mode(conn):
    try:
        row = conn.execute(
            "SELECT value FROM meta WHERE key = 'mode'").fetchone()
        if row:
            return row[0]
    except sqlite3.OperationalError:
        pass
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'docs'"
    ).fetchone()
    if row and "fts5" in (row[0] or "").lower():
        return "fts5"
    return "plain"


def make_snippet(text, terms, width=100, lines=2):
    text = WS_RE.sub(" ", text or "").strip()
    if not text:
        return ""
    lower = text.lower()
    positions = [lower.find(term) for term in terms if term]
    positions = [pos for pos in positions if pos >= 0]
    start = max(0, (min(positions) if positions else 0) - 40)
    chunk = text[start:start + width * lines + 80]
    wrapped = textwrap.wrap(chunk, width=width) or [chunk]
    snippet = "\n".join(wrapped[:lines])
    if start > 0:
        snippet = "..." + snippet
    if start + len(chunk) < len(text):
        snippet = snippet + "..."
    return snippet


def _row_result(row, terms):
    return {
        "arxiv_id": row["arxiv_id"],
        "kind": row["kind"],
        "title": row["title"],
        "link": row["link"],
        "card_path": row["card_path"],
        "snippet": make_snippet(row["body"], terms),
    }


def _search_fts5(conn, terms, k):
    match = " OR ".join('"%s"' % term.replace('"', '""') for term in terms)
    rows = conn.execute(
        "SELECT arxiv_id, kind, title, link, card_path, body "
        "FROM docs WHERE docs MATCH ? ORDER BY bm25(docs) LIMIT ?",
        (match, k),
    ).fetchall()
    return [_row_result(dict(zip(
        ("arxiv_id", "kind", "title", "link", "card_path", "body"), row)),
        terms) for row in rows]


def _search_plain(conn, terms, k):
    scored = []
    for row in conn.execute(
            "SELECT arxiv_id, kind, title, link, card_path, body FROM docs"):
        data = dict(zip(
            ("arxiv_id", "kind", "title", "link", "card_path", "body"), row))
        title_tokens = tokens(data["title"])
        body_tokens = tokens(data["body"])
        score = 0
        for term in terms:
            score += 3 * title_tokens.count(term) + body_tokens.count(term)
        if score > 0:
            scored.append((score, data))
    scored.sort(key=lambda item: (-item[0], item[1]["arxiv_id"],
                                  item[1]["kind"]))
    return [_row_result(data, terms) for _, data in scored[:k]]


def search(db_path, question, k=8):
    """Return up to k matching documents for a question."""
    terms = query_terms(question)
    if not terms:
        return []
    conn = sqlite3.connect(str(db_path))
    try:
        mode = _db_mode(conn)
        if mode == "fts5":
            return _search_fts5(conn, terms, k)
        return _search_plain(conn, terms, k)
    finally:
        conn.close()


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    force_plain = "--plain" in argv
    if force_plain:
        argv.remove("--plain")
    if argv:
        sys.stderr.write("usage: build_index.py [--plain]\n")
        return 2
    mode = build(common.DB_PATH, common.INDEX_CSV, common.CARDS_DIR,
                 force_plain=force_plain)
    print("Built %s using %s" % (common.DB_PATH, mode))
    return 0


if __name__ == "__main__":
    sys.exit(main())
