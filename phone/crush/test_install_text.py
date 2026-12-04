import re
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
SCRIPT_PATH = HERE / "install.sh"
README_PATH = HERE / "README.md"
TRY_PATH = HERE / "try.sh"

KEY_STRINGS = (
    "API_KEY",
    "api_key",
    "apikey",
    "OPENCODE",
    "sk-",
    "Bearer",
    "secret",
    "read -",
)

SECRET_STRINGS = (
    "sk-",
    "nvapi-",
    "Bearer",
    "secret",
    "read -",
)

NVIDIA_MODEL = "nvidia/minimaxai/minimax-m3.1-flash"
NVIDIA_PROVIDER_LINE = (
    'provider add nvidia --type completions'
    ' --base-url "https://integrate.api.nvidia.com/v1"'
    ' --api-key "$NVIDIA_API_KEY"'
)
NVIDIA_MODEL_LINE = (
    f"model add {NVIDIA_MODEL}"
    ' --name "MiniMax M3.1 Flash (NVIDIA, free)"'
    " --context-window 262144 --default-max-tokens 8192"
    " --price-input 0 --price-output 0"
)
NVIDIA_PERMISSIONS_LINE = "permissions allow view ls edit"


class InstallTextTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(SCRIPT_PATH.exists(), "phone/crush/install.sh is missing")
        self.assertTrue(README_PATH.exists(), "phone/crush/README.md is missing")
        self.script = SCRIPT_PATH.read_text()
        self.readme = README_PATH.read_text()

    def try_text(self):
        self.assertTrue(TRY_PATH.exists(), "phone/crush/try.sh is missing")
        return TRY_PATH.read_text()

    def test_pins_one_version_and_one_asset(self):
        match = re.search(r'CRUSH_VERSION="(\d+\.\d+\.\d+)"', self.script)
        self.assertIsNotNone(match, "install.sh does not pin a CRUSH_VERSION")
        version = match.group(1)
        self.assertIn(f'crush_{version}_Android_arm64.tar.gz', self.script)
        self.assertIn(f"v{version}", self.script)
        self.assertIn(
            "https://github.com/charmbracelet/crush/releases/download/",
            self.script,
        )
        self.assertNotIn("latest", self.script)

    def test_verifies_the_published_checksum(self):
        self.assertIn("checksums.txt", self.script)
        self.assertIn("sha256sum", self.script)
        self.assertIn("Checksum mismatch", self.script)
        self.assertIn("exit 1", self.script)

    def test_contains_no_key_strings(self):
        for needle in KEY_STRINGS:
            with self.subTest(needle=needle):
                self.assertNotIn(needle, self.script)

    def test_uses_no_sudo_and_asks_for_nothing(self):
        self.assertNotIn("sudo", self.script)
        self.assertNotRegex(self.script, r"(^|\s)read\s")

    def test_sets_the_two_variables_once_in_bashrc(self):
        self.assertIn("CRUSH_DISABLE_METRICS=1", self.script)
        self.assertIn("DO_NOT_TRACK=1", self.script)
        self.assertIn(".bashrc", self.script)
        self.assertIn("grep -Eq", self.script)

    def test_readme_has_install_test_and_removal(self):
        self.assertIn("bash ~/repos/Opencode-/phone/crush/install.sh", self.readme)
        self.assertIn("git -C ~/repos/Opencode- pull --ff-only", self.readme)
        self.assertIn("export NVIDIA_API_KEY=", self.readme)
        self.assertIn("crush run", self.readme)
        self.assertIn("crush run -C", self.readme)
        self.assertIn("hello.txt", self.readme)
        self.assertIn("rm ", self.readme)

    def test_try_script_is_strict_bash(self):
        self.assertTrue(self.try_text().startswith("#!/usr/bin/env bash"))
        self.assertIn("set -euo pipefail", self.try_text())

    def test_try_script_stops_when_the_nvidia_key_is_empty(self):
        self.assertIn("NVIDIA_API_KEY", self.try_text())
        self.assertRegex(self.try_text(), r"\$\{NVIDIA_API_KEY:-\}")
        self.assertIn("exit 1", self.try_text())
        self.assertNotRegex(
            self.try_text(),
            r"(echo|printf)[^\n]*\$\{?NVIDIA_API_KEY",
            "try.sh must not print the key",
        )

    def test_try_script_does_not_use_the_zen_key_or_the_zen_model(self):
        self.assertNotIn("OPENCODE_API_KEY", self.try_text())
        self.assertNotIn("opencode-zen", self.try_text())
        self.assertNotIn("big-pickle", self.try_text())
        self.assertNotIn("deepseek-v4.1-flash", self.try_text())

    def test_try_script_writes_the_config_fresh_with_a_single_quoted_heredoc(self):
        text = self.try_text()
        self.assertIn(
            "cat > ~/crush-test/.crushrc <<'CRUSHRC'",
            text,
            "try.sh must write .crushrc with a single-quoted heredoc",
        )
        self.assertNotIn(
            ">>",
            text,
            "try.sh must rewrite .crushrc on every run, not append to it",
        )

    def test_try_script_config_adds_the_nvidia_provider_for_free(self):
        text = self.try_text()
        self.assertIn(NVIDIA_PROVIDER_LINE, text)
        self.assertIn(NVIDIA_MODEL_LINE, text)
        self.assertIn(NVIDIA_PERMISSIONS_LINE, text)
        self.assertIn(
            '--api-key "$NVIDIA_API_KEY"',
            text,
            "the config must hold the literal $NVIDIA_API_KEY, not the key",
        )
        self.assertNotRegex(
            text,
            r"--api-key\s+(?!\"\$NVIDIA_API_KEY\")\S",
            "the config must not write a key value into .crushrc",
        )

    def test_try_script_uses_the_nvidia_model_for_both_models(self):
        self.assertIn(f"-m {NVIDIA_MODEL}", self.try_text())
        self.assertIn(f"--small-model {NVIDIA_MODEL}", self.try_text())

    def test_try_script_uses_no_yolo_flag(self):
        self.assertNotIn("yolo", self.try_text())
        self.assertNotRegex(self.try_text(), r"(^|\s)-y(\s|=|$)")

    def test_try_script_contains_no_key_strings(self):
        for needle in SECRET_STRINGS:
            with self.subTest(needle=needle):
                self.assertNotIn(needle, self.try_text())
        self.assertNotRegex(
            self.try_text(),
            r"NVIDIA_API_KEY\s*=\s*[^\s$]",
            "try.sh must not assign a key value",
        )

    def test_try_script_makes_the_file_and_runs_both_steps(self):
        text = self.try_text()
        self.assertIn("mkdir -p ~/crush-test", text)
        self.assertIn("printf 'hello\\n' > ~/crush-test/hello.txt", text)
        self.assertIn("cd ~/crush-test", text)
        self.assertIn(
            f"crush run -m {NVIDIA_MODEL}"
            f" --small-model {NVIDIA_MODEL}"
            ' "add a second line that says hello again to hello.txt"',
            text,
        )
        self.assertIn(
            f"crush run -C -m {NVIDIA_MODEL}"
            f" --small-model {NVIDIA_MODEL} \"now add a third line\"",
            text,
        )
        self.assertEqual(
            text.count("cat ~/crush-test/hello.txt"),
            2,
            "try.sh must print the file after each run",
        )

    def test_readme_one_minute_test_is_the_script(self):
        self.assertIn("bash ~/repos/Opencode-/phone/crush/try.sh", self.readme)
        self.assertIn("free", self.readme.lower())
        self.assertIn("allow", self.readme.lower())
        self.assertIn(f"-m {NVIDIA_MODEL}", self.readme)
        self.assertIn(f"--small-model {NVIDIA_MODEL}", self.readme)

    def test_readme_points_at_the_nvidia_key_page(self):
        self.assertIn("https://build.nvidia.com/settings/api-keys", self.readme)
        self.assertNotIn("OPENCODE_API_KEY", self.readme)

    def test_readme_says_why_the_zen_free_models_do_not_work_in_crush(self):
        self.assertIn("Zen", self.readme)
        self.assertRegex(
            self.readme,
            r"Zen[^\n]*free[^\n]*(only|OpenCode)",
            "the README must say why Zen's free models do not work in Crush",
        )


if __name__ == "__main__":
    unittest.main()
