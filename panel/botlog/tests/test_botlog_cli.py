"""CLI tests for `python -m panel.botlog` (standard library only, no network)."""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]


def _run_cli(botlog_dir: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["BOTLOG_DIR"] = botlog_dir
    return subprocess.run(
        [sys.executable, "-m", "panel.botlog", *args],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
    )


class BotLogCliTest(unittest.TestCase):
    def test_cli_add_import_search_next_previous_tag_and_verify(self):
        with tempfile.TemporaryDirectory() as tmp:
            # 1. add
            p_add = _run_cli(
                tmp,
                "--json",
                "add",
                "--id", "cli-1",
                "--source", "panel",
                "--conversation", "cli-conv",
                "--author", "micah",
                "--role", "user",
                "--ts-utc", "2026-12-31T18:00:00+00:00",
                "--badge", "🟢",
                "--text", "First CLI message about lantern.",
            )
            self.assertEqual(p_add.returncode, 0, p_add.stderr)
            added = json.loads(p_add.stdout)
            self.assertEqual(added["id"], "cli-1")
            self.assertEqual(added["corr_id"], "CORR-20261231-PANEL-0001")

            # 2. import from a temp JSONL file outside the repo
            import_file = Path(tmp) / "incoming_batch.json"
            import_file.write_text(
                json.dumps(
                    [
                        {
                            "id": "cli-2",
                            "source": "panel",
                            "conversation": "cli-conv",
                            "author": "bot",
                            "role": "assistant",
                            "ts_utc": "2026-12-31T18:01:00+00:00",
                            "text": "Second CLI message about lantern.",
                        },
                        {
                            "id": "cli-3",
                            "source": "panel",
                            "conversation": "cli-conv",
                            "author": "micah",
                            "role": "user",
                            "ts_utc": "2026-12-31T18:02:00+00:00",
                            "legal": True,
                            "text": "Third CLI legal lantern note.",
                        },
                    ]
                ),
                encoding="utf-8",
            )
            p_imp = _run_cli(tmp, "--json", "import", str(import_file), "--no-git")
            self.assertEqual(p_imp.returncode, 0, p_imp.stderr)
            imp_out = json.loads(p_imp.stdout)
            self.assertEqual(imp_out["inserted"], 2)

            # 3. search (private vs DeepSeek / public)
            p_search = _run_cli(tmp, "--json", "search", "lantern")
            self.assertEqual(p_search.returncode, 0, p_search.stderr)
            hits = json.loads(p_search.stdout)
            self.assertEqual(len(hits), 3)

            p_search_ds = _run_cli(tmp, "--json", "search", "lantern", "--lane", "deepseek")
            self.assertEqual(p_search_ds.returncode, 0, p_search_ds.stderr)
            ds_hits = json.loads(p_search_ds.stdout)
            self.assertEqual({h["id"] for h in ds_hits}, {"cli-1", "cli-2"})

            p_search_pub = _run_cli(tmp, "--json", "search", "lantern", "--public")
            self.assertEqual(p_search_pub.returncode, 0, p_search_pub.stderr)
            pub_hits = json.loads(p_search_pub.stdout)
            self.assertEqual({h["id"] for h in pub_hits}, {"cli-1", "cli-2"})

            # 4. next & previous
            p_next = _run_cli(tmp, "--json", "next", "cli-1")
            self.assertEqual(p_next.returncode, 0, p_next.stderr)
            self.assertEqual(json.loads(p_next.stdout)["id"], "cli-2")

            p_prev = _run_cli(tmp, "--json", "previous", "cli-2")
            self.assertEqual(p_prev.returncode, 0, p_prev.stderr)
            self.assertEqual(json.loads(p_prev.stdout)["id"], "cli-1")

            # 5. tag
            p_tag = _run_cli(tmp, "--json", "tag", "cli-1", "signal", "--by", "micah")
            self.assertEqual(p_tag.returncode, 0, p_tag.stderr)
            self.assertEqual(json.loads(p_tag.stdout)["tag"], "signal")

            # 6. verify passes cleanly
            p_ver = _run_cli(tmp, "--json", "verify")
            self.assertEqual(p_ver.returncode, 0, p_ver.stderr)
            self.assertTrue(json.loads(p_ver.stdout)["ok"])

            # 7. tamper one byte and verify fails naming cli-2
            conn = sqlite3.connect(Path(tmp) / "botlog.sqlite")
            conn.execute(
                "UPDATE messages SET text = ? WHERE id = ?",
                ("Second CLI message about lantern?", "cli-2"),
            )
            conn.commit()
            conn.close()

            p_ver_fail = _run_cli(tmp, "verify")
            self.assertNotEqual(p_ver_fail.returncode, 0)
            combined = p_ver_fail.stdout + p_ver_fail.stderr
            self.assertIn("cli-2", combined)

    def test_cli_jsonl_import_with_git_and_node_navigation(self):
        from panel.botlog import BotLogStore

        with tempfile.TemporaryDirectory() as tmp:
            # Prepare a JSONL file in a separate temp directory (outside repo & outside botlog_dir).
            with tempfile.TemporaryDirectory() as src_tmp:
                jsonl_in = Path(src_tmp) / "batch.jsonl"
                rows = [
                    {
                        "id": "j-1",
                        "source": "claude",
                        "conversation": "conv-j",
                        "author": "micah",
                        "role": "user",
                        "ts_utc": "2026-12-31T18:10:00+00:00",
                        "text": "First follow-up check for CHG-20261231-0007.",
                    },
                    {
                        "id": "j-2",
                        "source": "claude",
                        "conversation": "conv-j",
                        "author": "bot",
                        "role": "assistant",
                        "ts_utc": "2026-12-31T18:11:00+00:00",
                        "text": "Second follow-up check done.",
                    },
                ]
                jsonl_in.write_text(
                    "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8"
                )

                p_imp = _run_cli(tmp, "--json", "import", str(jsonl_in))
                self.assertEqual(p_imp.returncode, 0, p_imp.stderr)
                imp = json.loads(p_imp.stdout)
                self.assertEqual(imp["inserted"], 2)
                self.assertTrue(imp["git_commit"])

            # Attach nodes & pointers to test --node navigation across siblings via CLI.
            with BotLogStore(tmp, auto_git=False) as store:
                store.create_node(
                    id="p-root", kind="project", title="Root", opened="2026-12-31T18:00:00+00:00"
                )
                store.create_node(
                    id="s-1", kind="thread", parent_id="p-root", title="S1", opened="2026-12-31T18:01:00+00:00"
                )
                store.create_node(
                    id="s-2", kind="thread", parent_id="p-root", title="S2", opened="2026-12-31T18:02:00+00:00"
                )
                store.add_pointer("s-1", "j-1", seq=1)
                store.add_pointer("s-2", "j-2", seq=1)

            p_next = _run_cli(tmp, "--json", "next", "j-1", "--node", "s-1")
            self.assertEqual(p_next.returncode, 0, p_next.stderr)
            self.assertEqual(json.loads(p_next.stdout)["id"], "j-2")

            p_prev = _run_cli(tmp, "--json", "previous", "j-2", "--node", "s-2")
            self.assertEqual(p_prev.returncode, 0, p_prev.stderr)
            self.assertEqual(json.loads(p_prev.stdout)["id"], "j-1")

            # Hyphenated FTS5 query falls back safely without syntax error.
            p_search = _run_cli(tmp, "--json", "search", "CHG-20261231-0007")
            self.assertEqual(p_search.returncode, 0, p_search.stderr)
            hits = json.loads(p_search.stdout)
            self.assertEqual([h["id"] for h in hits], ["j-1"])


if __name__ == "__main__":
    unittest.main()
