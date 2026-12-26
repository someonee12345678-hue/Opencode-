"""Tests for phone/side_chat/install.sh (no network, no Drive, no Hermes). Run: python3 phone/side_chat/test_install.py"""
import os, subprocess, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAKE_RCLONE = """#!/usr/bin/env bash
# fake rclone: copyto SRC DST, where 'remote:' paths map to $FAKE_DRIVE
[ "$1" = copyto ] || exit 2
map() { case "$1" in *:*) echo "$FAKE_DRIVE/${1#*:}";; *) echo "$1";; esac; }
s="$(map "$2")"; d="$(map "$3")"; mkdir -p "$(dirname "$d")"; [ -f "$s" ] || exit 3; cp "$s" "$d"
"""

class InstallTest(unittest.TestCase):
    def run_install(self, home, drive, *args):
        bindir = Path(home) / "bin"; bindir.mkdir(exist_ok=True)
        (bindir / "rclone").write_text(FAKE_RCLONE); (bindir / "rclone").chmod(0o755)
        env = dict(os.environ, HOME=home, SIDE_CHAT_LOCAL=str(HERE), FAKE_DRIVE=drive,
                   SIDE_CHAT_REMOTE="gdrive:folder", PATH=f"{bindir}:{os.environ['PATH']}")
        return subprocess.run(["bash", str(HERE / "install.sh"), *args], env=env, capture_output=True, text=True)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.home = self.tmp.name
        self.drive = os.path.join(self.home, "drive"); os.makedirs(os.path.join(self.drive, "folder"))
        self.ctx = Path(self.drive, "folder", "CONTEXT.md"); self.ctx.write_text("# PROJECT CONTEXT\n- old line\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_installs_skill_and_appends_once(self):
        r = self.run_install(self.home, self.drive)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(Path(self.home, ".hermes/skills/side-chat/SKILL.md").is_file())
        text = self.ctx.read_text()
        self.assertTrue(text.startswith("# PROJECT CONTEXT\n- old line\n"))  # old text kept, unchanged
        self.assertIn("Side chat (Micah, 26 Dec 2026)", text)
        self.assertTrue(Path(self.drive, "folder", "SIDE_CHAT_RULES.md").is_file())
        self.assertEqual(Path(self.drive, "folder", "CONTEXT.before-side-chat.md").read_text(), "# PROJECT CONTEXT\n- old line\n")
        r2 = self.run_install(self.home, self.drive)
        self.assertEqual(r2.returncode, 0); self.assertEqual(self.ctx.read_text(), text)  # second run adds nothing

    def test_dry_run_changes_nothing(self):
        r = self.run_install(self.home, self.drive, "--dry-run")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(Path(self.home, ".hermes").exists())
        self.assertEqual(self.ctx.read_text(), "# PROJECT CONTEXT\n- old line\n")

if __name__ == "__main__":
    unittest.main()
