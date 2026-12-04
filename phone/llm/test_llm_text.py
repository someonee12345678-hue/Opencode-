import json
import re
import sys
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import bench


SCRIPT_PATH = HERE / "install.sh"
BENCH_PATH = HERE / "bench.py"
README_PATH = HERE / "README.md"
FIXTURES_PATH = HERE / "fixtures" / "abstracts.json"

LABELS = (
    "context-and-memory",
    "agents-and-tools",
    "retrieval-rag",
    "evaluation",
    "efficiency",
    "other",
)

KEY_STRINGS = (
    "API_KEY",
    "api_key",
    "apikey",
    "api-key",
    "sk-",
    "Bearer",
    "secret",
    "password",
    "passwd",
    "Authorization",
    "BEGIN PRIVATE KEY",
    "hf_",
    "ghp_",
    "github_pat_",
)


def shell_value(text, name):
    match = re.search(rf'^{name}="([^"]*)"', text, re.MULTILINE)
    return match.group(1) if match else None


class LlmTextTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(SCRIPT_PATH.exists(), "phone/llm/install.sh is missing")
        self.assertTrue(BENCH_PATH.exists(), "phone/llm/bench.py is missing")
        self.assertTrue(README_PATH.exists(), "phone/llm/README.md is missing")
        self.assertTrue(
            FIXTURES_PATH.exists(),
            "phone/llm/fixtures/abstracts.json is missing",
        )
        self.script = SCRIPT_PATH.read_text()
        self.bench = BENCH_PATH.read_text()
        self.readme = README_PATH.read_text()
        self.fixtures_text = FIXTURES_PATH.read_text()

    def test_night_model_is_pinned_with_a_sha256(self):
        sha = shell_value(self.script, "NIGHT_MODEL_SHA256")
        self.assertIsNotNone(sha, "install.sh does not pin NIGHT_MODEL_SHA256")
        self.assertRegex(sha, r"^[0-9a-f]{64}$")
        repo = shell_value(self.script, "NIGHT_MODEL_REPO")
        self.assertIsNotNone(repo, "install.sh does not pin NIGHT_MODEL_REPO")
        self.assertTrue(repo.startswith("Qwen/"), repo)
        file_name = shell_value(self.script, "NIGHT_MODEL_FILE")
        self.assertIsNotNone(file_name, "install.sh does not pin NIGHT_MODEL_FILE")
        url = shell_value(self.script, "NIGHT_MODEL_URL")
        self.assertIsNotNone(url, "install.sh does not pin NIGHT_MODEL_URL")
        self.assertIn("https://huggingface.co/", url)
        self.assertIn(repo, url)
        self.assertIn(file_name, url)
        size = shell_value(self.script, "NIGHT_MODEL_SIZE")
        self.assertIsNotNone(size, "install.sh does not pin NIGHT_MODEL_SIZE")
        self.assertRegex(size, r"^[0-9]+$")
        self.assertGreater(int(size), 1_000_000_000)

    def test_day_model_is_pinned_with_a_sha256(self):
        sha = shell_value(self.script, "DAY_MODEL_SHA256")
        self.assertIsNotNone(sha, "install.sh does not pin DAY_MODEL_SHA256")
        self.assertRegex(sha, r"^[0-9a-f]{64}$")
        repo = shell_value(self.script, "DAY_MODEL_REPO")
        self.assertIsNotNone(repo, "install.sh does not pin DAY_MODEL_REPO")
        self.assertTrue(repo.startswith("Qwen/"), repo)
        file_name = shell_value(self.script, "DAY_MODEL_FILE")
        self.assertIsNotNone(file_name, "install.sh does not pin DAY_MODEL_FILE")
        url = shell_value(self.script, "DAY_MODEL_URL")
        self.assertIsNotNone(url, "install.sh does not pin DAY_MODEL_URL")
        self.assertIn("https://huggingface.co/", url)
        self.assertIn(repo, url)
        self.assertIn(file_name, url)
        size = shell_value(self.script, "DAY_MODEL_SIZE")
        self.assertIsNotNone(size, "install.sh does not pin DAY_MODEL_SIZE")
        self.assertRegex(size, r"^[0-9]+$")
        self.assertGreater(int(size), 100_000_000)

    def test_the_two_models_are_different_files(self):
        night = shell_value(self.script, "NIGHT_MODEL_FILE")
        day = shell_value(self.script, "DAY_MODEL_FILE")
        self.assertNotEqual(night, day)
        self.assertNotEqual(
            shell_value(self.script, "NIGHT_MODEL_SHA256"),
            shell_value(self.script, "DAY_MODEL_SHA256"),
        )

    def test_install_uses_the_official_termux_package(self):
        self.assertIn("pkg install -y llama-cpp", self.script)
        self.assertNotIn("ollama", self.script.lower())
        self.assertNotIn("DioNanos", self.script)
        self.assertNotIn("sudo", self.script)

    def test_install_verifies_the_sha256_of_every_download(self):
        self.assertIn("sha256sum", self.script)
        self.assertIn("NIGHT_MODEL_SHA256", self.script)
        self.assertIn("DAY_MODEL_SHA256", self.script)
        self.assertIn("llm-models", self.script)

    def test_install_has_a_wifi_guard(self):
        self.assertIn("--allow-mobile-data", self.script)
        self.assertIn("termux-wifi-connectioninfo", self.script)
        self.assertIn("wlan0", self.script)
        self.assertIn("mobile data", self.script.lower())
        self.assertIn("exit 1", self.script)

    def test_bench_has_a_wifi_guard(self):
        self.assertIn("termux-wifi-connectioninfo", self.bench)
        self.assertIn("wlan0", self.bench)
        self.assertIn("Wi-Fi", self.bench)
        self.assertIn("--force", self.bench)

    def test_bench_checks_the_battery_before_a_night_run(self):
        self.assertIn("termux-battery-status", self.bench)
        self.assertIn("/sys/class/power_supply/battery/capacity", self.bench)
        self.assertIn("/sys/class/power_supply/battery/status", self.bench)
        self.assertIn("/sys/class/power_supply/battery/temp", self.bench)
        self.assertIn("termux-wake-lock", self.bench)
        self.assertIn("termux-wake-unlock", self.bench)

    def test_bench_saves_a_result_file_and_can_post_the_table(self):
        self.assertIn("llm-bench", self.bench)
        self.assertIn("results-", self.bench)
        self.assertIn("gh issue comment", self.bench)
        self.assertIn("someonee12345678-hue/Opencode-", self.bench)

    def test_fixtures_hold_twenty_items_with_valid_labels(self):
        items = json.loads(self.fixtures_text)
        self.assertIsInstance(items, list)
        self.assertEqual(len(items), 20)
        seen = set()
        for item in items:
            self.assertIn("expected", item)
            self.assertIn(item["expected"], LABELS)
            abstract = item.get("abstract", "")
            self.assertIsInstance(abstract, str)
            self.assertGreater(len(abstract), 40)
            seen.add(item["expected"])
        self.assertEqual(seen, set(LABELS))

    def test_no_key_strings_appear(self):
        for path, text in (
            ("install.sh", self.script),
            ("bench.py", self.bench),
            ("README.md", self.readme),
            ("fixtures/abstracts.json", self.fixtures_text),
        ):
            for needle in KEY_STRINGS:
                with self.subTest(path=path, needle=needle):
                    self.assertNotIn(needle, text)

    def test_readme_has_the_install_night_and_day_lines(self):
        self.assertIn(
            "git -C ~/repos/Opencode- pull --ff-only"
            " && bash ~/repos/Opencode-/phone/llm/install.sh",
            self.readme,
        )
        self.assertIn(
            "python ~/repos/Opencode-/phone/llm/bench.py --mode night --post 124",
            self.readme,
        )
        self.assertIn(
            "python ~/repos/Opencode-/phone/llm/bench.py --mode day",
            self.readme,
        )
        self.assertIn("Unrestricted", self.readme)
        self.assertIn("rm -rf ~/llm-models", self.readme)


class BenchHelperTest(unittest.TestCase):
    def test_extract_label_reads_a_json_object(self):
        self.assertEqual(
            bench.extract_label('{"label": "evaluation"}'),
            ("evaluation", True),
        )

    def test_extract_label_reads_a_json_object_in_a_code_fence(self):
        answer = '```json\n{"label": "efficiency"}\n```'
        self.assertEqual(bench.extract_label(answer), ("efficiency", True))

    def test_extract_label_reports_a_missing_json_object(self):
        self.assertEqual(bench.extract_label("I cannot help with that."), (None, False))

    def test_extract_label_keeps_valid_json_with_a_wrong_label(self):
        self.assertEqual(bench.extract_label('{"label": "banana"}'), (None, True))

    def test_detect_network_reads_the_termux_wifi_report(self):
        report = json.dumps(
            {"supplicant_info": {"wifi_info": {"supplicant_state": "COMPLETED"}}}
        )
        self.assertEqual(bench.detect_network(report, None, None), "wifi")

    def test_detect_network_reads_the_flat_termux_wifi_report(self):
        connected = json.dumps(
            {"supplicant_state": "COMPLETED", "ip": "example", "rssi": -55}
        )
        self.assertEqual(bench.detect_network(connected, None, None), "wifi")
        disconnected = json.dumps({"supplicant_state": "DISCONNECTED"})
        self.assertEqual(bench.detect_network(disconnected, None, None), "mobile")

    def test_detect_network_reads_the_default_route(self):
        self.assertEqual(
            bench.detect_network(None, "default dev wlan0 scope link", None),
            "wifi",
        )
        self.assertEqual(
            bench.detect_network(None, "default dev rmnet_data0 scope link", None),
            "mobile",
        )

    def test_detect_network_does_not_call_an_ordinary_wired_link_wifi(self):
        self.assertEqual(
            bench.detect_network(None, "default dev eth0 scope link", None),
            "unknown",
        )

    def test_detect_network_says_unknown_when_it_cannot_tell(self):
        self.assertEqual(bench.detect_network(None, None, None), "unknown")

    def test_battery_reads_the_termux_report(self):
        report = json.dumps(
            {"battery": {"percentage": 87, "status": "charging", "temperature": 31.5}}
        )
        state = bench.parse_battery_status(report)
        self.assertEqual(state["percent"], 87)
        self.assertIs(state["charging"], True)
        self.assertEqual(state["temperature_c"], 31.5)

    def test_battery_reads_the_sysfs_files(self):
        state = bench.parse_sysfs_battery("78\n", "Charging\n", "312\n")
        self.assertEqual(state["percent"], 78)
        self.assertIs(state["charging"], True)
        self.assertEqual(state["temperature_c"], 31.2)

    def test_battery_is_unknown_without_the_phone_files(self):
        state = bench.parse_sysfs_battery(None, None, None)
        self.assertIsNone(state["percent"])
        self.assertIsNone(state["charging"])
        self.assertIsNone(state["temperature_c"])

    def test_a_night_run_refuses_without_charging(self):
        reason = bench.night_refusal({"charging": False, "percent": 50}, "wifi")
        self.assertIsNotNone(reason)
        self.assertIn("charging", reason)

    def test_a_night_run_refuses_off_wifi(self):
        reason = bench.night_refusal({"charging": True, "percent": 80}, "mobile")
        self.assertIsNotNone(reason)
        self.assertIn("Wi-Fi", reason)

    def test_a_night_run_starts_when_it_is_charging_on_wifi(self):
        self.assertIsNone(
            bench.night_refusal({"charging": True, "percent": 80}, "wifi")
        )


if __name__ == "__main__":
    unittest.main()
