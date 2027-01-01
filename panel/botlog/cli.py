"""Command-line interface for ``python -m panel.botlog`` (issue #796).

Subcommands: add, import, search, next, previous, tag, verify.
Pure Python standard library only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from panel.botlog.schema import VALID_BADGES, VALID_TAGS
from panel.botlog.store import BotLogStore


def _load_import_records(source_path: str) -> list[dict[str, Any]]:
    if source_path == "-":
        raw = sys.stdin.read()
    else:
        raw = Path(source_path).read_text(encoding="utf-8")

    stripped = raw.strip()
    if not stripped:
        return []
    if stripped.startswith("["):
        data = json.loads(stripped)
        if not isinstance(data, list):
            raise ValueError("JSON import file must contain a list of message objects")
        return data
    lines = [
        line[:-1] if line.endswith("\r") else line
        for line in raw.split("\n")
        if line != ""
    ]
    return [json.loads(line) for line in lines if line.strip()]


def _emit(payload: Any, *, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    if isinstance(payload, list):
        if not payload:
            print("(no results)")
            return
        for item in payload:
            if item.get("kind") == "summary":
                print(
                    f"[summary] {item['node_id']} ({item.get('node_title', '')}): "
                    f"decided={item['decided']} | built={item['built']}"
                )
            else:
                preview = str(item.get("text", "")).replace("\n", "\\n")
                print(
                    f"{item.get('badge', '🟢')} {item.get('id')} "
                    f"({item.get('corr_id', '')}) [{item.get('author', '')}]: {preview}"
                )
        return
    if payload is None:
        print("(none)")
        return
    if isinstance(payload, dict):
        if "ok" in payload and "checked_rows" in payload:
            if payload["ok"]:
                print(
                    f"OK: verified {payload['checked_rows']} rows across "
                    f"{payload['checked_conversations']} conversations."
                )
            else:
                fail = payload.get("first_failure") or {}
                print(
                    f"FAIL: conversation={fail.get('conversation')} "
                    f"index={fail.get('index')} message_id={fail.get('message_id')} "
                    f"reason={fail.get('reason')}"
                )
            return
        if "inserted" in payload and "conflicts" in payload:
            conflicts = payload.get("conflicts") or []
            print(
                f"imported: inserted={payload['inserted']} "
                f"skipped={payload['skipped']} "
                f"conflicts={conflicts}"
            )
            return
        print(json.dumps(payload, ensure_ascii=False))
        return
    print(payload)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m panel.botlog",
        description="Master conversation log store CLI (Part 0 of #744).",
    )
    parser.add_argument(
        "--dir",
        dest="botlog_dir",
        default=None,
        help="Path to botlog directory (default: $BOTLOG_DIR or ~/botlog).",
    )
    parser.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="Output machine-readable JSON.",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    # add
    p_add = sub.add_parser("add", help="Append one verbatim message.")
    p_add.add_argument("--id", default=None, help="Optional explicit message ID.")
    p_add.add_argument("--source", required=True, help="Source name (e.g., panel, chatgpt, claude).")
    p_add.add_argument("--conversation", required=True, help="Conversation ID for the hash chain.")
    p_add.add_argument("--parent-id", default=None, help="Optional parent message ID.")
    p_add.add_argument("--author", required=True, help="Author name.")
    p_add.add_argument("--role", required=True, help="Speaker role (e.g., user, assistant).")
    p_add.add_argument("--text", required=True, help="Verbatim text, or '-' to read from stdin.")
    p_add.add_argument("--ts-utc", default=None, help="Optional ISO-8601 UTC timestamp.")
    p_add.add_argument("--badge", default="🟢", choices=VALID_BADGES, help="Badge icon.")
    p_add.add_argument("--legal", action="store_true", help="Mark message as legal content.")
    p_add.add_argument("--corr-id", default=None, help="Optional explicit correlation ID.")
    p_add.add_argument("--node", default=None, help="Optional node ID to attach a pointer to.")
    p_add.add_argument("--commit-git", action="store_true", help="Commit in botlog's private git.")

    # import
    p_imp = sub.add_parser("import", help="Idempotently import messages from a JSON or JSONL file.")
    p_imp.add_argument("path", help="Path to JSON/JSONL file, or '-' for stdin.")
    p_imp.add_argument("--no-git", action="store_true", help="Skip private git commit.")
    p_imp.add_argument("--commit-message", default=None, help="Custom private git commit message.")

    # search
    p_search = sub.add_parser("search", help="FTS5 search over messages.text and summaries.")
    p_search.add_argument("query", help="Search query string.")
    p_search.add_argument("--source", default=None)
    p_search.add_argument("--conversation", default=None)
    p_search.add_argument("--node", default=None)
    p_search.add_argument("--tag", default=None, choices=VALID_TAGS)
    p_search.add_argument("--since", default=None)
    p_search.add_argument("--until", default=None)
    p_search.add_argument("--limit", type=int, default=50)
    p_search.add_argument("--no-summaries", action="store_true")
    p_search.add_argument("--lane", default=None, help="Caller lane (DeepSeek drops legal rows).")
    p_search.add_argument("--public", action="store_true", help="Public output (drops legal rows).")

    # next
    p_next = sub.add_parser("next", help="Get the next message in a node (or siblings) or conversation.")
    p_next.add_argument("message_id", help="Anchor message ID.")
    p_next.add_argument("--node", default=None, help="Optional node ID for pointer navigation.")
    p_next.add_argument("--no-siblings", action="store_true", help="Do not cross to sibling nodes.")
    p_next.add_argument("--lane", default=None)
    p_next.add_argument("--public", action="store_true")

    # previous
    p_prev = sub.add_parser("previous", help="Get the previous message in a node (or siblings) or conversation.")
    p_prev.add_argument("message_id", help="Anchor message ID.")
    p_prev.add_argument("--node", default=None, help="Optional node ID for pointer navigation.")
    p_prev.add_argument("--no-siblings", action="store_true", help="Do not cross to sibling nodes.")
    p_prev.add_argument("--lane", default=None)
    p_prev.add_argument("--public", action="store_true")

    # tag
    p_tag = sub.add_parser("tag", help="Tag a message without altering its text.")
    p_tag.add_argument("message_id", help="Message ID to tag.")
    p_tag.add_argument("tag", choices=VALID_TAGS, help="Tag value.")
    p_tag.add_argument("--by", default="cli", help="Who applied the tag.")
    p_tag.add_argument("--at", default=None, help="Optional ISO-8601 timestamp.")

    # verify
    p_ver = sub.add_parser("verify", help="Walk every hash chain and name the first broken row.")
    p_ver.add_argument("--no-jsonl", action="store_true", help="Skip checking daily JSONL mirrors.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    with BotLogStore(args.botlog_dir) as store:
        if args.command == "add":
            text = sys.stdin.read() if args.text == "-" else args.text
            row = store.add_message(
                id=args.id,
                source=args.source,
                conversation=args.conversation,
                parent_id=args.parent_id,
                author=args.author,
                role=args.role,
                text=text,
                ts_utc=args.ts_utc,
                badge=args.badge,
                legal=args.legal,
                corr_id=args.corr_id,
                commit_git=args.commit_git,
            )
            if args.node is not None:
                store.add_pointer(args.node, row["id"])
            _emit(row, as_json=args.as_json)
            return 0

        if args.command == "import":
            records = _load_import_records(args.path)
            result = store.import_messages(
                records,
                commit_git=not args.no_git,
                commit_message=args.commit_message,
            )
            _emit(result, as_json=args.as_json)
            return 0

        if args.command == "search":
            hits = store.search(
                args.query,
                source=args.source,
                conversation=args.conversation,
                node_id=args.node,
                tag=args.tag,
                since=args.since,
                until=args.until,
                include_summaries=not args.no_summaries,
                limit=args.limit,
                lane=args.lane,
                public=args.public,
            )
            _emit(hits, as_json=args.as_json)
            return 0

        if args.command == "next":
            nxt = store.next_message(
                args.message_id,
                node_id=args.node,
                cross_siblings=not args.no_siblings,
                lane=args.lane,
                public=args.public,
            )
            _emit(nxt, as_json=args.as_json)
            return 0

        if args.command == "previous":
            prv = store.previous_message(
                args.message_id,
                node_id=args.node,
                cross_siblings=not args.no_siblings,
                lane=args.lane,
                public=args.public,
            )
            _emit(prv, as_json=args.as_json)
            return 0

        if args.command == "tag":
            tagged = store.tag_message(
                args.message_id,
                args.tag,
                by=args.by,
                at=args.at,
            )
            _emit(tagged, as_json=args.as_json)
            return 0

        if args.command == "verify":
            res = store.verify(check_jsonl=not args.no_jsonl)
            _emit(res.to_dict(), as_json=args.as_json)
            return 0 if res.ok else 1

    return 2
