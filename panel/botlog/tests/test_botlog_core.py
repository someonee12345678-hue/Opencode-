"""Core tests for the master conversation log store (issue #796, Part 0 of #744).

Pure Python standard library only. No network. Made-up test data only.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import sqlite3
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from panel.botlog import (
    GENESIS_HASH,
    BotLogStore,
    check_repo_staged_log_data,
    find_forbidden_staged_paths,
    resolve_botlog_dir,
    sanitize_text,
)
from panel.botlog.chain import compute_row_hash, verify_chain


REPO_ROOT = Path(__file__).resolve().parents[3]


class BotLogConfigAndGitTest(unittest.TestCase):
    def test_resolve_botlog_dir_uses_env_and_default(self):
        old = os.environ.get("BOTLOG_DIR")
        try:
            os.environ.pop("BOTLOG_DIR", None)
            self.assertEqual(resolve_botlog_dir(), Path.home() / "botlog")
            os.environ["BOTLOG_DIR"] = "/tmp/custom-botlog-test"
            self.assertEqual(resolve_botlog_dir(), Path("/tmp/custom-botlog-test"))
            self.assertEqual(
                resolve_botlog_dir("/tmp/explicit-botlog-test"),
                Path("/tmp/explicit-botlog-test"),
            )
        finally:
            if old is None:
                os.environ.pop("BOTLOG_DIR", None)
            else:
                os.environ["BOTLOG_DIR"] = old

    def test_single_sqlite_file_and_private_git_commit_per_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = BotLogStore(tmp)
            try:
                res1 = store.import_messages(
                    [
                        {
                            "id": "m-1",
                            "source": "chatgpt",
                            "conversation": "conv-a",
                            "author": "micah",
                            "role": "user",
                            "ts_utc": "2026-12-31T18:00:00+00:00",
                            "text": "First synthetic message.",
                        }
                    ]
                )
                self.assertEqual(res1["inserted"], 1)
                self.assertEqual(res1["skipped"], 0)
                self.assertTrue(res1["git_commit"])
                self.assertTrue(res1["git_time"])

                # Only one SQLite file exists in BOTLOG_DIR.
                sqlite_files = list(Path(tmp).glob("*.sqlite*"))
                db_main_files = [
                    p for p in sqlite_files
                    if not p.name.endswith(("-wal", "-shm", "-journal"))
                ]
                self.assertEqual(len(db_main_files), 1)
                self.assertEqual(db_main_files[0].name, "botlog.sqlite")

                # Private git repo lives inside BOTLOG_DIR and recorded 1 commit.
                self.assertTrue((Path(tmp) / ".git").is_dir())
                log_out = subprocess.check_output(
                    ["git", "-C", tmp, "rev-list", "--count", "HEAD"],
                    text=True,
                ).strip()
                self.assertEqual(log_out, "1")

                # Second import with new message creates a second commit.
                res2 = store.import_messages(
                    [
                        {
                            "id": "m-2",
                            "source": "chatgpt",
                            "conversation": "conv-a",
                            "author": "assistant",
                            "role": "assistant",
                            "ts_utc": "2026-12-31T18:01:00+00:00",
                            "text": "Second synthetic message.",
                        }
                    ]
                )
                self.assertEqual(res2["inserted"], 1)
                self.assertNotEqual(res2["git_commit"], res1["git_commit"])
                log_out2 = subprocess.check_output(
                    ["git", "-C", tmp, "rev-list", "--count", "HEAD"],
                    text=True,
                ).strip()
                self.assertEqual(log_out2, "2")
            finally:
                store.close()


class VerbatimCaptureAndRoundTripTest(unittest.TestCase):
    def test_1000_made_up_messages_byte_for_byte_round_trip(self):
        rng = random.Random(796)
        special_chunks = [
            "plain ascii words",
            "line one\nline two\r\nline three",
            "  leading and trailing spaces\t ",
            "unicode: café naïve résumé — π ≈ 3.14159 🟢 🔴 🩶",
            'quotes "double" and \'single\' and backslashes \\n \\t',
            "code: def add(a, b): return a + b  # ok",
            "",
            "   \n\t\n   ",
            "{\"k\": [1, 2, 3], \"nested\": true}",
            "numbers 0123456789 and symbols !@#$%^&*()_+-=[]{}|;:,./<>?",
        ]
        sources = ["chatgpt", "claude", "panel", "hermes"]
        expected: dict[str, bytes] = {}
        batch = []
        for i in range(1000):
            base = special_chunks[i % len(special_chunks)]
            suffix = f" [msg#{i:04d} r={rng.randint(1000, 9999)}]" if base else ""
            text = base + suffix
            msg_id = f"rt-{i:04d}"
            expected[msg_id] = text.encode("utf-8")
            batch.append(
                {
                    "id": msg_id,
                    "source": sources[i % len(sources)],
                    "conversation": f"conv-{i % 10}",
                    "parent_id": f"rt-{i - 10:04d}" if i >= 10 else None,
                    "author": "user-test" if i % 2 == 0 else "bot-test",
                    "role": "user" if i % 2 == 0 else "assistant",
                    "ts_utc": f"2026-12-30T{12 + (i // 3600):02d}:{(i // 60) % 60:02d}:{i % 60:02d}+00:00",
                    "badge": ["🟢", "🔴", "🩶"][i % 3],
                    "text": text,
                }
            )

        with tempfile.TemporaryDirectory() as tmp:
            store = BotLogStore(tmp, auto_git=False)
            try:
                result = store.import_messages(batch, commit_git=False)
                self.assertEqual(result["inserted"], 1000)

                stored = store.list_messages()
                self.assertEqual(len(stored), 1000)
                for row in stored:
                    self.assertEqual(
                        row["text"].encode("utf-8"),
                        expected[row["id"]],
                        f"byte mismatch in SQLite for {row['id']}",
                    )

                # Verify daily JSONL mirror also preserves every message byte for byte.
                jsonl_rows = {}
                for jsonl_file in sorted(Path(tmp).glob("????-??-??.jsonl")):
                    with jsonl_file.open("r", encoding="utf-8") as fh:
                        for line in fh:
                            obj = json.loads(line)
                            jsonl_rows[obj["id"]] = obj["text"].encode("utf-8")
                self.assertEqual(len(jsonl_rows), 1000)
                self.assertEqual(jsonl_rows, expected)

                self.assertTrue(store.verify().ok)
            finally:
                store.close()

    def test_order_never_changes_on_reimport(self):
        records = [
            {
                "id": f"ord-{i:03d}",
                "source": "panel",
                "conversation": f"c-{i % 3}",
                "author": "micah",
                "role": "user",
                "ts_utc": f"2026-12-31T18:{i:02d}:00+00:00",
                "text": f"Ordered synthetic message {i}",
            }
            for i in range(30)
        ]

        with tempfile.TemporaryDirectory() as tmp:
            store = BotLogStore(tmp, auto_git=False)
            try:
                first = store.import_messages(records, commit_git=False)
                self.assertEqual(first["inserted"], 30)
                snap1 = [
                    (r["id"], r["corr_id"], r["prev_hash"], r["sha256"])
                    for r in store.list_messages()
                ]
                jsonl_before = {
                    p.name: p.read_bytes()
                    for p in sorted(Path(tmp).glob("????-??-??.jsonl"))
                }

                # Re-import exact same batch and also a reversed/shuffled copy.
                second = store.import_messages(list(reversed(records)), commit_git=False)
                self.assertEqual(second["inserted"], 0)
                self.assertEqual(second["skipped"], 30)

                snap2 = [
                    (r["id"], r["corr_id"], r["prev_hash"], r["sha256"])
                    for r in store.list_messages()
                ]
                self.assertEqual(snap1, snap2)

                jsonl_after = {
                    p.name: p.read_bytes()
                    for p in sorted(Path(tmp).glob("????-??-??.jsonl"))
                }
                self.assertEqual(jsonl_before, jsonl_after)
                self.assertTrue(store.verify().ok)
            finally:
                store.close()

    def test_corr_id_uses_vancouver_date_and_badges_validated(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = BotLogStore(tmp, auto_git=False)
            try:
                # 2026-12-31 03:30 UTC is still 2026-12-30 in America/Vancouver.
                from datetime import datetime
                from zoneinfo import ZoneInfo

                expected_van = (
                    datetime.fromisoformat("2026-12-31T03:30:00+00:00")
                    .astimezone(ZoneInfo("America/Vancouver"))
                    .isoformat()
                )
                m1 = store.add_message(
                    source="chatgpt",
                    conversation="tz-conv",
                    author="micah",
                    role="user",
                    ts_utc="2026-12-31T03:30:00+00:00",
                    badge="🟢",
                    text="Evening in Vancouver, next day in UTC.",
                )
                self.assertEqual(m1["ts_vancouver"], expected_van)
                self.assertTrue(m1["ts_vancouver"].startswith("2026-12-30T"))
                self.assertEqual(m1["corr_id"], "CORR-20261230-CHATGPT-0001")
                self.assertTrue((Path(tmp) / "2026-12-30.jsonl").is_file())

                m2 = store.add_message(
                    source="chatgpt",
                    conversation="tz-conv",
                    author="bot",
                    role="assistant",
                    ts_utc="2026-12-31T03:31:00+00:00",
                    badge="🔴",
                    text="Second message same Vancouver day.",
                )
                self.assertEqual(m2["corr_id"], "CORR-20261230-CHATGPT-0002")

                m3 = store.add_message(
                    source="chatgpt",
                    conversation="tz-conv",
                    author="bot",
                    role="assistant",
                    ts_utc="2026-12-31T08:05:00+00:00",
                    badge="🩶",
                    text="After midnight PST.",
                )
                self.assertEqual(m3["corr_id"], "CORR-20261231-CHATGPT-0001")

                with self.assertRaises(ValueError):
                    store.add_message(
                        source="chatgpt",
                        conversation="tz-conv",
                        author="micah",
                        role="user",
                        badge="🔵",
                        text="Invalid badge must fail.",
                    )
            finally:
                store.close()


class SecretRedactionTest(unittest.TestCase):
    def test_secret_patterns_replaced_in_place_and_nothing_else_changes(self):
        fake_gh = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
        fake_sk = "sk-" + "Z9y8X7w6V5u4T3s2R1q0P9o8N7m6L5k4"
        fake_bearer = "Bearer " + "TokEnValue_1234567890_ABCDEFGHIJ"
        raw = (
            f"Keep prefix!\n  token1={fake_gh}  \n"
            f"middle text with café & 🟢 and {fake_sk}.\n"
            f"Header: {fake_bearer}\nKeep suffix!"
        )
        expected_gh_hash = hashlib.sha256(fake_gh.encode("utf-8")).hexdigest()[:12]
        expected_sk_hash = hashlib.sha256(fake_sk.encode("utf-8")).hexdigest()[:12]
        bearer_secret = fake_bearer.split(" ", 1)[1]
        expected_bearer_hash = hashlib.sha256(
            bearer_secret.encode("utf-8")
        ).hexdigest()[:12]

        expected_clean = (
            f"Keep prefix!\n  token1=[secret removed sha256:{expected_gh_hash}]  \n"
            f"middle text with café & 🟢 and [secret removed sha256:{expected_sk_hash}].\n"
            f"Header: Bearer [secret removed sha256:{expected_bearer_hash}]\nKeep suffix!"
        )

        cleaned, marks = sanitize_text(raw)
        self.assertEqual(marks, 3)
        self.assertEqual(cleaned, expected_clean)
        self.assertNotIn(fake_gh, cleaned)
        self.assertNotIn(fake_sk, cleaned)
        self.assertNotIn(bearer_secret, cleaned)

        with tempfile.TemporaryDirectory() as tmp:
            store = BotLogStore(tmp, auto_git=False)
            try:
                saved = store.add_message(
                    source="panel",
                    conversation="sec-conv",
                    author="micah",
                    role="user",
                    ts_utc="2026-12-31T19:00:00+00:00",
                    text=raw,
                )
                self.assertEqual(saved["secret_marks"], 3)
                self.assertEqual(saved["text"], expected_clean)

                # Confirm raw secrets never appear anywhere on disk (SQLite or JSONL).
                db_bytes = (Path(tmp) / "botlog.sqlite").read_bytes()
                jsonl_text = (Path(tmp) / "2026-12-31.jsonl").read_text(encoding="utf-8")
                for secret in (fake_gh, fake_sk, bearer_secret):
                    self.assertNotIn(secret.encode("utf-8"), db_bytes)
                    self.assertNotIn(secret, jsonl_text)
            finally:
                store.close()


class HashChainVerifyTest(unittest.TestCase):
    def test_editing_any_stored_byte_makes_verify_fail_at_that_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = BotLogStore(tmp, auto_git=False)
            try:
                ids = []
                for i in range(5):
                    row = store.add_message(
                        id=f"ch-{i}",
                        source="claude",
                        conversation="chain-1",
                        author="micah",
                        role="user",
                        ts_utc=f"2026-12-31T19:0{i}:00+00:00",
                        text=f"Message number {i} intact.",
                    )
                    ids.append(row["id"])
                self.assertTrue(store.verify().ok)

                # Tamper with a single byte in row ch-2 inside SQLite.
                conn = sqlite3.connect(store.db_path)
                conn.execute(
                    "UPDATE messages SET text = ? WHERE id = ?",
                    ("Message number 2 intact!", "ch-2"),
                )
                conn.commit()
                conn.close()

                res = store.verify()
                self.assertFalse(res.ok)
                self.assertIsNotNone(res.first_failure)
                self.assertEqual(res.first_failure.conversation, "chain-1")
                self.assertEqual(res.first_failure.message_id, "ch-2")
                self.assertEqual(res.first_failure.index, 2)
            finally:
                store.close()

    def test_editing_non_text_column_or_jsonl_byte_fails_verify_at_that_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = BotLogStore(tmp, auto_git=False)
            try:
                for i in range(3):
                    store.add_message(
                        id=f"m-{i}",
                        source="claude",
                        conversation="chain-2",
                        author="micah",
                        role="user",
                        ts_utc=f"2026-12-31T20:0{i}:00+00:00",
                        text=f"Body {i}",
                    )
                self.assertTrue(store.verify().ok)

                # Tamper with a byte in the daily JSONL mirror only (row m-1).
                jsonl_path = Path(tmp) / "2026-12-31.jsonl"
                raw = jsonl_path.read_text(encoding="utf-8")
                jsonl_path.write_text(raw.replace("Body 1", "Body X", 1), encoding="utf-8")

                res = store.verify(check_jsonl=True)
                self.assertFalse(res.ok)
                self.assertIsNotNone(res.first_failure)
                self.assertEqual(res.first_failure.message_id, "m-1")
            finally:
                store.close()

    def test_chain_module_standalone_verify(self):
        r0 = {
            "id": "a",
            "source": "panel",
            "conversation": "c",
            "parent_id": None,
            "author": "u",
            "role": "user",
            "ts_utc": "2026-12-31T00:00:00+00:00",
            "ts_vancouver": "2026-12-30T16:00:00-08:00",
            "corr_id": "CORR-20261230-PANEL-0001",
            "text": "hello",
            "badge": "🟢",
            "legal": 0,
            "secret_marks": 0,
            "prev_hash": GENESIS_HASH,
        }
        r0["sha256"] = compute_row_hash(r0, GENESIS_HASH)
        r1 = dict(r0, id="b", corr_id="CORR-20261230-PANEL-0002", text="world", prev_hash=r0["sha256"])
        r1["sha256"] = compute_row_hash(r1, r0["sha256"])

        self.assertTrue(verify_chain([r0, r1], conversation="c").ok)
        r1_bad = dict(r1, author="tampered")
        bad = verify_chain([r0, r1_bad], conversation="c")
        self.assertFalse(bad.ok)
        self.assertEqual(bad.first_failure.message_id, "b")


class TreePointersTagsSummariesChangesTest(unittest.TestCase):
    def test_nodes_pointers_siblings_multi_node_tags_summaries_and_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = BotLogStore(tmp, auto_git=False)
            try:
                # Create project -> two sibling job nodes.
                store.create_node(
                    id="proj-1",
                    kind="project",
                    title="Master Log",
                    state="approved",
                    opened="2026-12-31T18:00:00+00:00",
                )
                store.create_node(
                    id="job-1",
                    kind="job",
                    parent_id="proj-1",
                    title="Part 0 Store",
                    state="pending",
                    opened="2026-12-31T18:05:00+00:00",
                )
                store.create_node(
                    id="job-2",
                    kind="job",
                    parent_id="proj-1",
                    title="Part 1 Importers",
                    state="proposal",
                    opened="2026-12-31T18:10:00+00:00",
                )
                store.create_node(
                    id="help-1",
                    kind="helpthread",
                    parent_id="job-1",
                    title="SQLite FTS5 help",
                    state="done",
                    opened="2026-12-31T18:12:00+00:00",
                    closed="2026-12-31T18:20:00+00:00",
                )

                m1 = store.add_message(
                    id="m1", source="panel", conversation="c1", author="micah",
                    role="user", ts_utc="2026-12-31T18:06:00+00:00", text="Start job 1",
                )
                m2 = store.add_message(
                    id="m2", source="panel", conversation="c1", author="bot",
                    role="assistant", ts_utc="2026-12-31T18:07:00+00:00", text="Finish job 1",
                )
                m3 = store.add_message(
                    id="m3", source="panel", conversation="c2", author="micah",
                    role="user", ts_utc="2026-12-31T18:11:00+00:00", text="Start job 2",
                )

                # Attach pointers: m2 sits under BOTH job-1 and help-1 (multi-node!).
                store.add_pointer("job-1", m1["id"], seq=1)
                store.add_pointer("job-1", m2["id"], seq=2)
                store.add_pointer("help-1", m2["id"], seq=1)
                store.add_pointer("job-2", m3["id"], seq=1)

                self.assertEqual([m["id"] for m in store.node_messages("job-1")], ["m1", "m2"])
                self.assertEqual([m["id"] for m in store.node_messages("help-1")], ["m2"])

                # Next/previous inside a node AND across sibling nodes.
                self.assertEqual(store.next_message("m1", node_id="job-1")["id"], "m2")
                self.assertEqual(store.next_message("m2", node_id="job-1")["id"], "m3")
                self.assertIsNone(store.next_message("m3", node_id="job-2"))
                self.assertEqual(store.previous_message("m3", node_id="job-2")["id"], "m2")
                self.assertEqual(store.previous_message("m2", node_id="job-1")["id"], "m1")
                self.assertIsNone(store.previous_message("m1", node_id="job-1"))

                # Tags.
                store.tag_message("m1", "signal", by="micah")
                store.tag_message("m1", "decision", by="rule")
                tags = {t["tag"] for t in store.get_tags("m1")}
                self.assertEqual(tags, {"signal", "decision"})
                with self.assertRaises(ValueError):
                    store.tag_message("m1", "invalid-tag", by="rule")

                # Summaries + FTS5 search over summaries.
                store.set_summary(
                    "job-1",
                    decided="Use one SQLite file with FTS5.",
                    built="Implemented BotLogStore and chain verifier.",
                    raw_count=2,
                    made_by="bot",
                )
                summary_hits = store.search("verifier")
                self.assertTrue(
                    any(h["kind"] == "summary" and h["node_id"] == "job-1" for h in summary_hits)
                )

                # Changes register.
                chg = store.add_change(
                    change_id="CHG-20261231-0001",
                    message_id="m2",
                    what="Created master conversation log store",
                    files=["panel/botlog/store.py", "docs/BOTLOG.md"],
                    status="done",
                )
                self.assertEqual(chg["change_id"], "CHG-20261231-0001")
                self.assertEqual(len(store.list_changes()), 1)
                with self.assertRaises(ValueError):
                    store.add_change(
                        change_id="BAD-0001",
                        message_id="m2",
                        what="Must start with CHG-",
                    )
            finally:
                store.close()


class LegalIsolationAndSearchSpeedTest(unittest.TestCase):
    def test_legal_row_never_returned_for_deepseek_or_public_caller(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = BotLogStore(tmp, auto_git=False)
            try:
                store.create_node(
                    id="node-leg", kind="thread", title="Synthetic Legal Thread", state="pending"
                )
                store.create_node(
                    id="node-gen", kind="thread", title="General Thread", state="pending"
                )

                m_norm = store.add_message(
                    id="m-norm",
                    source="panel",
                    conversation="mix",
                    author="micah",
                    role="user",
                    ts_utc="2026-12-31T19:00:00+00:00",
                    legal=False,
                    text="Synthetic zebra nonlegal alpha note.",
                )
                m_legal = store.add_message(
                    id="m-legal",
                    source="panel",
                    conversation="mix",
                    author="micah",
                    role="user",
                    ts_utc="2026-12-31T19:01:00+00:00",
                    legal=True,
                    text="Synthetic zebra confidential legal-flagged item.",
                )
                m_norm2 = store.add_message(
                    id="m-norm2",
                    source="panel",
                    conversation="mix",
                    author="micah",
                    role="user",
                    ts_utc="2026-12-31T19:02:00+00:00",
                    legal=False,
                    text="Synthetic zebra follow-up note.",
                )

                store.add_pointer("node-leg", m_legal["id"], seq=1)
                store.add_pointer("node-gen", m_norm["id"], seq=1)
                store.set_summary(
                    "node-leg",
                    decided="Synthetic zebra legal summary.",
                    built="Nothing public.",
                    raw_count=1,
                    made_by="local",
                )
                store.add_change(
                    change_id="CHG-20261231-0099",
                    message_id=m_legal["id"],
                    what="Legal-flagged change",
                )

                # Private non-DeepSeek caller CAN see legal rows.
                self.assertIsNotNone(store.get_message("m-legal", lane="claude", public=False))
                priv_hits = store.search("zebra", lane="claude", public=False)
                self.assertTrue(any(h.get("id") == "m-legal" for h in priv_hits))

                # DeepSeek lanes and public callers MUST NEVER see legal rows or their summaries/changes.
                blocked_contexts = [
                    {"lane": "deepseek", "public": False},
                    {"lane": "DeepSeek-API", "public": False},
                    {"lane": "opencode/deepseek-v4-flash-free", "public": False},
                    {"lane": "claude", "public": True},
                    {"lane": None, "public": True},
                ]
                for ctx in blocked_contexts:
                    self.assertIsNone(store.get_message("m-legal", **ctx), f"leaked get for {ctx}")
                    listed_ids = [r["id"] for r in store.list_messages(**ctx)]
                    self.assertNotIn("m-legal", listed_ids, f"leaked list for {ctx}")
                    self.assertIn("m-norm", listed_ids)

                    hits = store.search("zebra", **ctx)
                    for h in hits:
                        self.assertNotEqual(h.get("id"), "m-legal", f"leaked search msg for {ctx}")
                        self.assertNotEqual(h.get("node_id"), "node-leg", f"leaked legal summary for {ctx}")

                    # next/previous must skip over m-legal to m-norm2 / m-norm!
                    nxt = store.next_message("m-norm", **ctx)
                    self.assertIsNotNone(nxt)
                    self.assertEqual(nxt["id"], "m-norm2")
                    prv = store.previous_message("m-norm2", **ctx)
                    self.assertIsNotNone(prv)
                    self.assertEqual(prv["id"], "m-norm")

                    self.assertEqual(store.node_messages("node-leg", **ctx), [])
                    self.assertIsNone(store.get_summary("node-leg", **ctx))
                    self.assertEqual(store.list_changes(**ctx), [])
            finally:
                store.close()

    def test_search_on_10000_messages_answers_under_200ms(self):
        words_pool = [
            "alpha", "bravo", "charlie", "delta", "echo", "foxtrot",
            "golf", "hotel", "india", "juliet", "kilo", "lima",
        ]
        batch = []
        for i in range(10_000):
            w1 = words_pool[i % len(words_pool)]
            w2 = words_pool[(i * 7 + 1) % len(words_pool)]
            needle = " quantumneedle" if i in (1234, 5678, 9876) else ""
            batch.append(
                {
                    "id": f"perf-{i:05d}",
                    "source": "panel",
                    "conversation": f"perf-conv-{i % 20}",
                    "author": "user-sim",
                    "role": "user",
                    "ts_utc": f"2026-12-30T{(i // 3600) % 24:02d}:{(i // 60) % 60:02d}:{i % 60:02d}+00:00",
                    "text": f"Synthetic benchmark line {i} with {w1} and {w2}{needle}.",
                }
            )

        with tempfile.TemporaryDirectory() as tmp:
            store = BotLogStore(tmp, auto_git=False)
            try:
                res = store.import_messages(batch, commit_git=False)
                self.assertEqual(res["inserted"], 10_000)

                t0 = time.perf_counter()
                hits = store.search("quantumneedle", limit=20)
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                self.assertEqual(len(hits), 3)
                self.assertLess(
                    elapsed_ms,
                    200.0,
                    f"FTS5 search on 10,000 messages took {elapsed_ms:.1f} ms (>= 200 ms)",
                )

                t1 = time.perf_counter()
                common_hits = store.search("alpha AND bravo", limit=50)
                elapsed2_ms = (time.perf_counter() - t1) * 1000.0
                self.assertGreater(len(common_hits), 0)
                self.assertLess(
                    elapsed2_ms,
                    200.0,
                    f"FTS5 multi-term search took {elapsed2_ms:.1f} ms (>= 200 ms)",
                )
            finally:
                store.close()


class RepoStagedGuardTest(unittest.TestCase):
    def test_no_jsonl_sqlite_or_botlog_data_staged_in_repo(self):
        offending = check_repo_staged_log_data(REPO_ROOT)
        self.assertEqual(
            offending,
            [],
            f"Forbidden log/index data staged or tracked in repo: {offending}",
        )

    def test_forbidden_path_matcher_catches_data_and_allows_code(self):
        sample = [
            "panel/botlog/store.py",
            "panel/botlog/tests/test_botlog_core.py",
            "docs/BOTLOG.md",
            "2026-12-31.jsonl",
            "data/export.jsonl",
            "panel/botlog/botlog.sqlite",
            "panel/botlog/2026-12-31.jsonl",
            "botlog/2026-12-31.jsonl",
            "botlog/notes.txt",
            "tmp/index.sqlite3",
        ]
        found = find_forbidden_staged_paths(sample)
        self.assertEqual(
            found,
            [
                "2026-12-31.jsonl",
                "data/export.jsonl",
                "panel/botlog/botlog.sqlite",
                "panel/botlog/2026-12-31.jsonl",
                "botlog/2026-12-31.jsonl",
                "botlog/notes.txt",
                "tmp/index.sqlite3",
            ],
        )


if __name__ == "__main__":
    unittest.main()
