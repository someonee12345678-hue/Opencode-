import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from panel.api import PanelData
from panel.ledger import Ledger
from panel.mastercopy import MASTER_FILES, export_mastercopy, restore_mastercopy, verify
from panel.state_store import StateStore


class PanelFeatureTests(unittest.TestCase):
    def test_workaround_checks_run_only_after_model_or_version_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger_path = root / "routing.jsonl"
            lane = {
                "name": "example",
                "model": "model-a",
                "version": "1",
                "workarounds": [{"id": "workaround-a", "description": "fictional workaround"}],
            }
            checks = []

            def check(current_lane, workaround):
                checks.append((current_lane["model"], current_lane["version"], workaround["id"]))
                return False

            data = PanelData(
                lanes=[lane], ledger_path=ledger_path, workaround_check=check,
                workaround_state_path=root / "workarounds.json",
            )
            self.assertEqual(len(checks), 1)
            self.assertEqual(data.logs(10)["logs"][0]["event"], "workaround_no_longer_needed")
            data.set_lanes([dict(lane)])
            self.assertEqual(len(checks), 1)
            data.set_lanes([{**lane, "version": "2"}])
            self.assertEqual(len(checks), 2)
            self.assertEqual(len(data.logs(10)["logs"]), 2)

    def test_mastercopy_exports_diff_verifies_restores_and_fakes_drive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, phone, destination = root / "source", root / "phone", root / "restore"
            for name in MASTER_FILES:
                path = source / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(f"fixture content for {name}\n", encoding="utf-8")

            first = export_mastercopy(source, phone)
            self.assertEqual(first["drive_status"], "waiting for token")
            (source / "panel/register.json").write_text("updated fixture\n", encoding="utf-8")
            calls = []

            def upload(token, folder, archive):
                calls.append((token, folder, archive[:2]))
                return "uploaded"

            second = export_mastercopy(
                source, phone, drive_token="fixture", drive_folder="fixture-folder",
                drive_upload=upload,
            )
            snapshot = Path(second["phone_copy"])
            self.assertEqual(second["drive_status"], "uploaded")
            self.assertEqual(calls, [("fixture", "fixture-folder", b"PK")])
            self.assertIn("Changed: panel/register.json", (snapshot / "CHANGELOG.txt").read_text())
            verify(snapshot)
            restored = restore_mastercopy(snapshot, destination)
            self.assertIn("panel/register.json", restored)
            self.assertEqual((destination / "panel/register.json").read_text(), "updated fixture\n")
            with (snapshot / "files/panel/register.json").open("a", encoding="utf-8") as output:
                output.write("tampered\n")
            with self.assertRaises(ValueError):
                verify(snapshot)

    def test_state_store_migrates_existing_database_and_authorizes_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.sqlite3"
            legacy = sqlite3.connect(path)
            legacy.execute(
                "CREATE TABLE jobs (id TEXT PRIMARY KEY, idempotency_key TEXT UNIQUE NOT NULL,"
                "envelope TEXT NOT NULL, state TEXT NOT NULL, lane TEXT, created TEXT NOT NULL,"
                "progress TEXT NOT NULL, approved INTEGER NOT NULL DEFAULT 0, result TEXT)"
            )
            legacy.execute(
                "INSERT INTO jobs(id,idempotency_key,envelope,state,created,progress) "
                "VALUES('legacy','legacy-key','{}','queued','now','now')"
            )
            legacy.commit()
            legacy.close()

            store = StateStore(path)
            self.addCleanup(store.close)
            self.assertEqual(store.version, 2)
            self.assertEqual(store.execute("SELECT id FROM jobs").fetchone()[0], "legacy")
            self.assertTrue(store.execute("PRAGMA table_info(jobs)", role="read-only").fetchall())
            with self.assertRaises(sqlite3.DatabaseError):
                store.execute("PRAGMA user_version=1", role="read-only")
            with self.assertRaises(sqlite3.DatabaseError):
                store.execute("UPDATE jobs SET state='done'", role="read-only")
            with self.assertRaises(sqlite3.DatabaseError):
                store.execute("WITH selected AS (SELECT 1) DELETE FROM jobs", role="lane")
            store.execute("UPDATE jobs SET state='queued' WHERE id='legacy'", role="owner")
            store.set_lane_state("lane-a", "status", {"ok": True},
                                 role="lane", lane_id="lane-a")
            with self.assertRaises(PermissionError):
                store.set_lane_state("lane-a", "status", {}, role="lane", lane_id="lane-b")
            with self.assertRaises(PermissionError):
                store.set_lane_state("lane-a", "status", {}, role="read-only")
            self.assertEqual(store.execute("SELECT value FROM lane_state").fetchone()[0],
                             json.dumps({"ok": True}))
            self.assertEqual(len(store.changes()), 2)
            self.assertEqual(store.changes()[0]["actor"], "owner")
            self.assertEqual(store.changes()[1]["actor"], "lane:lane-a")
            store.down(1)
            self.assertEqual(store.version, 1)
            self.assertEqual(store.execute("SELECT id FROM jobs").fetchone()[0], "legacy")
            store.up()
            self.assertEqual(store.version, 2)
            self.assertEqual(store.changes()[-1]["action"], "migration_down")

    def test_state_store_supports_explicit_numbered_migration_targets(self):
        with tempfile.TemporaryDirectory() as directory:
            store = StateStore(Path(directory) / "state.sqlite3", auto_migrate=False)
            self.addCleanup(store.close)
            self.assertEqual(store.version, 0)
            store.up(1)
            self.assertEqual(store.version, 1)
            store.up()
            self.assertEqual(store.version, 2)
            store.down(1)
            self.assertEqual(store.version, 1)


if __name__ == "__main__":
    unittest.main()
