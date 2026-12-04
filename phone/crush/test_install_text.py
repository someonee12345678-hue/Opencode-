import re
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
SCRIPT_PATH = HERE / "install.sh"
README_PATH = HERE / "README.md"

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


class InstallTextTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(SCRIPT_PATH.exists(), "phone/crush/install.sh is missing")
        self.assertTrue(README_PATH.exists(), "phone/crush/README.md is missing")
        self.script = SCRIPT_PATH.read_text()
        self.readme = README_PATH.read_text()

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
        self.assertIn("export OPENCODE_API_KEY=", self.readme)
        self.assertIn("crush run", self.readme)
        self.assertIn("crush run --continue", self.readme)
        self.assertIn("hello.txt", self.readme)
        self.assertIn("rm ", self.readme)


if __name__ == "__main__":
    unittest.main()
