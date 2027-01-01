"""Tests for the five PR #797 review fixes (written first before fixes).

Pure Python standard library only. No network. Made-up test data only.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from panel.botlog import BotLogStore, sanitize_text

REPO_ROOT = Path(__file__).resolve().parents[3]


class ReviewPoint1ConcurrentWritersTest(unittest.TestCase):
    def test_two_processes_writing_60_messages_each_lose_zero_and_verify_passes(self):
        worker_code = (
            "import sys, time\n"
            "from pathlib import Path\n"
            "from panel.botlog import BotLogStore\n"
            "botlog_dir, worker_id, go_file = sys.argv[1], sys.argv[2], Path(sys.argv[3])\n"
            "while not go_file.exists():\n"
            "    time.sleep(0.005)\n"
            "with BotLogStore(botlog_dir, auto_git=False) as store:\n"
            "    for i in range(60):\n"
            "        store.add_message(\n"
            "            id=f'{worker_id}-{i:03d}',\n"
            "            source='panel',\n"
            "            conversation='shared-conv',\n"
            "            author=worker_id,\n"
            "            role='user',\n"
            "            ts_utc='2026-12-31T19:00:00+00:00',\n"
            "            text=f'concurrent message {worker_id} #{i}',\n"
            "        )\n"
        )

        with tempfile.TemporaryDirectory() as tmp:
            go_file = Path(tmp) / "go.flag"
            data_dir = Path(tmp) / "data"
            p1 = subprocess.Popen(
                [sys.executable, "-c", worker_code, str(data_dir), "w1", str(go_file)],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            p2 = subprocess.Popen(
                [sys.executable, "-c", worker_code, str(data_dir), "w2", str(go_file)],
                cwd=str(REPO_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            go_file.write_text("go", encoding="utf-8")
            out1, err1 = p1.communicate(timeout=60)
            out2, err2 = p2.communicate(timeout=60)

            self.assertEqual(p1.returncode, 0, f"worker 1 failed:\n{out1}\n{err1}")
            self.assertEqual(p2.returncode, 0, f"worker 2 failed:\n{out2}\n{err2}")

            with BotLogStore(data_dir, auto_git=False) as store:
                msgs = store.list_messages(conversation="shared-conv")
                self.assertEqual(len(msgs), 120)
                corr_ids = {m["corr_id"] for m in msgs}
                self.assertEqual(len(corr_ids), 120)
                ver = store.verify(check_jsonl=True)
                self.assertTrue(ver.ok, f"verify failed: {ver.first_failure}")


class ReviewPoint2UnicodeLineSeparatorsTest(unittest.TestCase):
    def test_crlf_nul_and_unicode_line_separators_verify_ok(self):
        tricky = "a\r\nb\x00c\u2028d\u2029e\u0085f"
        with tempfile.TemporaryDirectory() as tmp:
            with BotLogStore(tmp, auto_git=False) as store:
                m1 = store.add_message(
                    id="u-1",
                    source="panel",
                    conversation="uni-conv",
                    author="micah",
                    role="user",
                    ts_utc="2026-12-31T19:10:00+00:00",
                    text=tricky,
                )
                m2 = store.add_message(
                    id="u-2",
                    source="panel",
                    conversation="uni-conv",
                    author="bot",
                    role="assistant",
                    ts_utc="2026-12-31T19:11:00+00:00",
                    text="second line intact",
                )
                self.assertEqual(m1["text"].encode("utf-8"), tricky.encode("utf-8"))
                self.assertEqual(store.get_message("u-1")["text"], tricky)
                self.assertEqual(m2["id"], "u-2")

                ver = store.verify(check_jsonl=True)
                self.assertTrue(ver.ok, f"healthy log flagged broken: {ver.first_failure}")

            # Also verify CLI import handles JSONL containing U+2028/U+2029/U+0085.
            with tempfile.TemporaryDirectory() as tmp2:
                jsonl_in = Path(tmp2) / "incoming.jsonl"
                rec = {
                    "id": "u-imp-1",
                    "source": "panel",
                    "conversation": "uni-imp",
                    "author": "micah",
                    "role": "user",
                    "ts_utc": "2026-12-31T19:12:00+00:00",
                    "text": tricky,
                }
                jsonl_in.write_text(
                    json.dumps(rec, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
                env = dict(os.environ)
                env["BOTLOG_DIR"] = str(Path(tmp2) / "store")
                proc = subprocess.run(
                    [sys.executable, "-m", "panel.botlog", "--json", "import", str(jsonl_in), "--no-git"],
                    cwd=str(REPO_ROOT),
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                with BotLogStore(Path(tmp2) / "store", auto_git=False) as store2:
                    self.assertEqual(store2.get_message("u-imp-1")["text"], tricky)
                    self.assertTrue(store2.verify(check_jsonl=True).ok)


class ReviewPoint3ExpandedSecretsTest(unittest.TestCase):
    def test_passwords_google_aq_telegram_and_url_login_redacted(self):
        fake_pw_eq = "FakePwEq_9911!"
        fake_pw_is = "FakePwIs_8822!"
        fake_aq = "AQ." + "Ab8RN6FakeGoogleKey_0123456789abcdef"
        fake_tg = "987654321:" + "AA" + "FakeTelegramToken_0123456789abcdefXYZ"
        fake_url_cred = "fakeuser:FakeUrlPass99"

        raw = (
            f"env: PASSWORD={fake_pw_eq}\n"
            f"note: password is: {fake_pw_is}\n"
            f"google: {fake_aq}\n"
            f"telegram: {fake_tg}\n"
            f"endpoint: https://{fake_url_cred}@example.invalid/v1/items\n"
        )
        cleaned, marks = sanitize_text(raw)
        self.assertEqual(marks, 5)

        for secret in (fake_pw_eq, fake_pw_is, fake_aq, fake_tg, "fakeuser", "FakeUrlPass99"):
            self.assertNotIn(secret, cleaned)

        for secret in (fake_pw_eq, fake_pw_is, fake_aq, fake_tg, fake_url_cred):
            h12 = hashlib.sha256(secret.encode("utf-8")).hexdigest()[:12]
            self.assertIn(f"[secret removed sha256:{h12}]", cleaned)

        self.assertIn("https://[secret removed sha256:", cleaned)
        self.assertIn("@example.invalid/v1/items", cleaned)

    def test_ordinary_sentences_with_word_password_stay_untouched(self):
        sentences = [
            "Never share your password in public chat.",
            "The password is stored in a local vault on the phone.",
            "Please ask Micah if you need a password reset.",
            "Our password policy requires at least twelve characters.",
            "Remember to rotate every password after testing.",
        ]
        for sentence in sentences:
            cleaned, marks = sanitize_text(sentence)
            self.assertEqual(marks, 0, f"false positive redaction on: {sentence!r} -> {cleaned!r}")
            self.assertEqual(cleaned, sentence)


class ReviewPoint4SecretsOutsideTextTest(unittest.TestCase):
    def test_secrets_in_metadata_nodes_summaries_and_changes_never_stored_raw(self):
        s_id = "ghp_" + "IdSecretValue0123456789abcdefghij"
        s_src = "sk-" + "SrcSecretValue0123456789abcdefghij"
        s_conv = "AQ." + "ConvSecretValue0123456789abcdefghij"
        s_auth = "987654321:" + "AA" + "AuthSecretTelegramToken0123456789abc"
        s_node = "https://nodeuser:NodePass77@example.invalid/repo"
        s_sum_d = "gsk_" + "DecidedSecret0123456789abcdefghij"
        s_sum_b = "nvapi-" + "BuiltSecret0123456789abcdefghij"
        s_chg = "PASSWORD=ChangeNoteSecret99!"

        with tempfile.TemporaryDirectory() as tmp:
            with BotLogStore(tmp, auto_git=False) as store:
                msg = store.add_message(
                    id=f"m-{s_id}",
                    source=f"src-{s_src}",
                    conversation=f"conv-{s_conv}",
                    author=f"auth-{s_auth}",
                    role="user",
                    ts_utc="2026-12-31T19:20:00+00:00",
                    text="Clean body text.",
                )
                self.assertGreaterEqual(msg["secret_marks"], 4)

                node = store.create_node(
                    id="node-sec-1",
                    kind="job",
                    title=f"Deploy to {s_node}",
                    state="pending",
                )
                store.add_pointer(node["id"], msg["id"], seq=1)

                summary = store.set_summary(
                    node["id"],
                    decided=f"Use {s_sum_d}",
                    built=f"Wired {s_sum_b}",
                    raw_count=1,
                    made_by="bot",
                )
                change = store.add_change(
                    change_id="CHG-20261231-0055",
                    message_id=msg["id"],
                    what=f"Updated config with {s_chg}",
                    files=[f"cfg/{s_sum_b}.txt"],
                    status="done",
                )

                self.assertTrue(store.verify(check_jsonl=True).ok)

                returned_blob = json.dumps(
                    {"msg": msg, "node": node, "summary": summary, "change": change}
                )
                db_bytes = (Path(tmp) / "botlog.sqlite").read_bytes()
                jsonl_text = (Path(tmp) / "2026-12-31.jsonl").read_text(encoding="utf-8")

                raw_secrets = (
                    s_id,
                    s_src,
                    s_conv,
                    s_auth,
                    "NodePass77",
                    s_sum_d,
                    s_sum_b,
                    "ChangeNoteSecret99!",
                )
                for secret in raw_secrets:
                    self.assertNotIn(secret, returned_blob, f"raw secret leaked in return value: {secret}")
                    self.assertNotIn(secret.encode("utf-8"), db_bytes, f"raw secret leaked in SQLite: {secret}")
                    self.assertNotIn(secret, jsonl_text, f"raw secret leaked in JSONL: {secret}")


class ReviewPoint5ImportConflictsTest(unittest.TestCase):
    def test_reimporting_existing_id_with_different_text_keeps_first_and_lists_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            with BotLogStore(tmp, auto_git=False) as store:
                first = store.import_messages(
                    [
                        {
                            "id": "dup-1",
                            "source": "panel",
                            "conversation": "c-dup",
                            "author": "micah",
                            "role": "user",
                            "ts_utc": "2026-12-31T19:30:00+00:00",
                            "text": "Original version of dup-1.",
                        },
                        {
                            "id": "dup-2",
                            "source": "panel",
                            "conversation": "c-dup",
                            "author": "bot",
                            "role": "assistant",
                            "ts_utc": "2026-12-31T19:31:00+00:00",
                            "text": "Unchanged version of dup-2.",
                        },
                    ],
                    commit_git=False,
                )
                self.assertEqual(first["inserted"], 2)
                self.assertEqual(first["conflicts"], [])

                second = store.import_messages(
                    [
                        {
                            "id": "dup-1",
                            "source": "panel",
                            "conversation": "c-dup",
                            "author": "micah",
                            "role": "user",
                            "ts_utc": "2026-12-31T19:30:00+00:00",
                            "text": "MODIFIED version of dup-1!",
                        },
                        {
                            "id": "dup-2",
                            "source": "panel",
                            "conversation": "c-dup",
                            "author": "bot",
                            "role": "assistant",
                            "ts_utc": "2026-12-31T19:31:00+00:00",
                            "text": "Unchanged version of dup-2.",
                        },
                        {
                            "id": "dup-3",
                            "source": "panel",
                            "conversation": "c-dup",
                            "author": "micah",
                            "role": "user",
                            "ts_utc": "2026-12-31T19:32:00+00:00",
                            "text": "Brand new dup-3.",
                        },
                    ],
                    commit_git=False,
                )
                self.assertEqual(second["inserted"], 1)
                self.assertEqual(second["skipped"], 2)
                self.assertEqual(second["conflicts"], ["dup-1"])

                # First stored copy must stay untouched.
                self.assertEqual(
                    store.get_message("dup-1")["text"],
                    "Original version of dup-1.",
                )
                self.assertTrue(store.verify(check_jsonl=True).ok)

            # Check CLI output lists conflicts in both --json and plain text modes.
            with tempfile.TemporaryDirectory() as src_tmp:
                batch_file = Path(src_tmp) / "reimport.json"
                batch_file.write_text(
                    json.dumps(
                        [
                            {
                                "id": "dup-2",
                                "source": "panel",
                                "conversation": "c-dup",
                                "author": "bot",
                                "role": "assistant",
                                "ts_utc": "2026-12-31T19:31:00+00:00",
                                "text": "CHANGED version of dup-2!",
                            }
                        ]
                    ),
                    encoding="utf-8",
                )
                env = dict(os.environ)
                env["BOTLOG_DIR"] = tmp

                p_json = subprocess.run(
                    [sys.executable, "-m", "panel.botlog", "--json", "import", str(batch_file), "--no-git"],
                    cwd=str(REPO_ROOT),
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(p_json.returncode, 0, p_json.stderr)
                parsed = json.loads(p_json.stdout)
                self.assertEqual(parsed["conflicts"], ["dup-2"])

                p_plain = subprocess.run(
                    [sys.executable, "-m", "panel.botlog", "import", str(batch_file), "--no-git"],
                    cwd=str(REPO_ROOT),
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(p_plain.returncode, 0, p_plain.stderr)
                self.assertIn("conflicts", p_plain.stdout)
                self.assertIn("dup-2", p_plain.stdout)


if __name__ == "__main__":
    unittest.main()
