import os
import shlex
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path


PHONE_DIR = Path(__file__).resolve().parent
INSTALLER = PHONE_DIR / "install_panel.sh"
PANEL_README = PHONE_DIR.parent / "panel/README.md"


class PanelInstallerTest(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory(dir=PHONE_DIR)
        self.addCleanup(self.work.cleanup)
        self.root = Path(self.work.name)
        self.home = self.root / "home"
        self.bin = self.root / "bin"
        self.home.mkdir()
        self.bin.mkdir()
        self.fake_log = self.root / "commands.log"
        self._write_command("pkg", """#!/usr/bin/env bash
set -euo pipefail
if [ "$1" = list-installed ]; then
    [ -f "$HOME/.packages-installed" ] && cat "$HOME/.packages-installed"
elif [ "$1" = install ]; then
    shift
    for package in "$@"; do
        [ "$package" = -y ] || printf '%s\\n' "$package" >>"$HOME/.packages-installed"
    done
fi
""")
        self._write_command("git", """#!/usr/bin/env bash
set -euo pipefail
if [ "$1" = clone ]; then
    mkdir -p "$5/.git" "$5/phone"
    cp "$SOURCE_INSTALLER" "$5/phone/install_panel.sh"
    printf 'clone\\n' >>"$FAKE_LOG"
elif [ "$1" = -C ]; then
    printf 'pull\\n' >>"$FAKE_LOG"
else
    exit 2
fi
""")
        self._write_command("termux-wake-lock", """#!/usr/bin/env bash
if [ "${FAKE_WAKE_LOCK_FAIL:-}" = 1 ]; then
    exit 1
fi
printf 'wake-lock\\n' >>"$FAKE_LOG"
""")
        self._write_command("termux-wake-unlock", """#!/usr/bin/env bash
printf 'wake-unlock\\n' >>"$FAKE_LOG"
""")
        python_mock = """#!/usr/bin/env bash
set -euo pipefail
if [ "$1" = -m ] && [ "$2" = panel.app ]; then
    [ -n "${PANEL_WRITE_TOKEN:-}" ] || exit 8
    printf 'app-started\\n' >>"$FAKE_LOG"
    printf '%s\\n' "$*" >>"$HOME/app-args"
    if [ -n "${FAKE_APP_DELAY:-}" ]; then
        sleep "$FAKE_APP_DELAY"
    fi
    exit 0
fi
exec __PYTHON__ "$@"
""".replace("__PYTHON__", shlex.quote(sys.executable))
        self._write_command("python", python_mock)
        self.env = os.environ.copy()
        self.env.update({
            "HOME": str(self.home),
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "FAKE_LOG": str(self.fake_log),
            "SOURCE_INSTALLER": str(INSTALLER),
        })

    def _write_command(self, name, content):
        command = self.bin / name
        command.write_text(content)
        command.chmod(0o755)

    def _install(self):
        return subprocess.run(
            ["bash", str(INSTALLER)],
            cwd=PHONE_DIR.parent,
            env=self.env,
            text=True,
            capture_output=True,
            check=False,
        )

    def _wait_for_log_count(self, item, count):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if self.fake_log.exists() and self.fake_log.read_text().splitlines().count(item) >= count:
                return
            time.sleep(0.01)
        self.fail(f"installer did not record expected event count: {item}")

    def test_installs_panel_and_is_safe_to_run_twice(self):
        first = self._install()
        self.assertEqual(first.returncode, 0, first.stderr)

        state = self.home / ".local/state/opencode-panel"
        self._wait_for_log_count("wake-unlock", 1)
        token = state / "write-token"
        boot = self.home / ".termux/boot/opencode-panel"
        repo = self.home / "repos/Opencode-"
        self.assertTrue((repo / ".git").is_dir())
        self.assertTrue(token.is_file())
        self.assertEqual(token.stat().st_mode & 0o777, 0o600)
        self.assertEqual(state.stat().st_mode & 0o777, 0o700)
        original_token = token.read_bytes()
        self.assertTrue(boot.is_file())
        self.assertEqual(boot.stat().st_mode & 0o777, 0o700)
        self.assertIn("termux-wake-lock", boot.read_text())
        self.assertIn("python -m panel.app --state-dir", boot.read_text())
        boot_check = subprocess.run(
            ["bash", "-n", str(boot)],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(boot_check.returncode, 0, boot_check.stderr)

        second = self._install()
        self.assertEqual(second.returncode, 0, second.stderr)
        self._wait_for_log_count("wake-unlock", 2)
        self.assertTrue(token.read_bytes() == original_token, "token should be preserved on rerun")
        command_log = self.fake_log.read_text().splitlines()
        self.assertEqual(command_log.count("clone"), 1)
        self.assertEqual(command_log.count("pull"), 1)
        self.assertEqual(command_log.count("wake-lock"), 2)
        self.assertEqual(command_log.count("wake-unlock"), 2)
        self.assertEqual(command_log.count("app-started"), 2)
        self.assertTrue((state / "panel.lock").is_file())
        self.assertEqual(
            (self.home / ".packages-installed").read_text().splitlines(),
            ["python", "git", "termux-api", "util-linux"],
        )
        app_args = (self.home / "app-args").read_text().splitlines()
        self.assertEqual(
            app_args,
            [
                f"-m panel.app --state-dir {state}",
                f"-m panel.app --state-dir {state}",
            ],
        )

        visible_output = (first.stdout + first.stderr + second.stdout + second.stderr).encode()
        self.assertFalse(
            original_token.strip() in visible_output,
            "installer output must not contain the token",
        )

    def test_empty_lock_file_left_by_crash_does_not_suppress_start(self):
        state = self.home / ".local/state/opencode-panel"
        state.mkdir(parents=True)
        lock = state / "panel.lock"
        lock.touch()

        result = self._install()

        self.assertEqual(result.returncode, 0, result.stderr)
        self._wait_for_log_count("wake-unlock", 1)
        self.assertTrue(lock.is_file())
        self.assertEqual(self.fake_log.read_text().splitlines().count("app-started"), 1)

    def test_concurrent_boot_start_does_not_launch_a_second_panel(self):
        self.env["FAKE_APP_DELAY"] = "0.5"
        result = self._install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self._wait_for_log_count("app-started", 1)

        boot = self.home / ".termux/boot/opencode-panel"
        duplicate = subprocess.run(
            ["bash", str(boot)],
            env=self.env,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(duplicate.returncode, 0, duplicate.stderr)
        self.assertEqual(self.fake_log.read_text().splitlines().count("app-started"), 1)
        self._wait_for_log_count("wake-unlock", 1)

    def test_wake_lock_failure_warns_but_starts_panel(self):
        self.env["FAKE_WAKE_LOCK_FAIL"] = "1"

        result = self._install()

        self.assertEqual(result.returncode, 0, result.stderr)
        self._wait_for_log_count("app-started", 1)
        self._wait_for_log_count("wake-unlock", 1)
        bootstrap_log = (self.home / ".local/state/opencode-panel/panel-bootstrap.log").read_text()
        self.assertIn("could not acquire the Termux wake lock", bootstrap_log)
        self.assertNotIn("FAKE_WAKE_LOCK_FAIL", bootstrap_log)

    def test_refuses_to_replace_a_non_repository_directory(self):
        target = self.home / "repos/Opencode-"
        target.mkdir(parents=True)
        marker = target / "keep"
        marker.write_text("unchanged")

        result = self._install()

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(marker.read_text(), "unchanged")

    def test_scripts_parse_as_bash(self):
        result = subprocess.run(
            ["bash", "-n", str(INSTALLER)],
            cwd=PHONE_DIR.parent,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_readme_bootstraps_the_checkout_before_running_installer(self):
        readme = PANEL_README.read_text()
        clone = 'git clone --depth 1 https://github.com/someonee12345678-hue/Opencode-.git "$HOME/repos/Opencode-"'
        installer = 'bash "$HOME/repos/Opencode-/phone/install_panel.sh"'
        bootstrap = readme.split("## Run it on your phone", 1)[1]
        bootstrap = bootstrap.split("```sh\n", 1)[1].split("\n```", 1)[0]

        self.assertEqual(len(bootstrap.splitlines()), 1)
        self.assertIn("pkg install -y git", readme)
        self.assertIn(clone, readme)
        self.assertIn('if [ ! -d "$HOME/repos/Opencode-/.git" ]', readme)
        self.assertIn(installer, readme)
        self.assertLess(readme.index(clone), readme.index(installer))
        result = subprocess.run(
            ["bash"],
            cwd=PHONE_DIR.parent,
            env=self.env,
            input=bootstrap,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self._wait_for_log_count("wake-unlock", 1)
        self.assertTrue((self.home / "repos/Opencode-/phone/install_panel.sh").is_file())
        self.assertEqual(self.fake_log.read_text().splitlines()[:2], ["clone", "pull"])


if __name__ == "__main__":
    unittest.main()
