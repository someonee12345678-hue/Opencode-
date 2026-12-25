import json
from pathlib import Path
import tempfile
import time
import unittest

import adapter_eval as ev


def battery(temp=30.0, plugged="PLUGGED_AC"):
    return lambda cmd: {"temperature": temp, "plugged": plugged}


WIFI_OK = lambda cmd: {"supplicant_state": "COMPLETED"}  # noqa: E731
NOON = time.struct_time((2026, 12, 25, 12, 0, 0, 4, 359, -1))
NIGHT = time.struct_time((2026, 12, 25, 2, 0, 0, 4, 359, -1))


class ConditionsTest(unittest.TestCase):
    def test_all_gates_pass_at_night(self):
        ok, reason = ev.conditions(battery(), WIFI_OK, now=NIGHT)
        self.assertTrue(ok, reason)

    def test_hot_phone_is_refused(self):
        ok, reason = ev.conditions(battery(temp=36.0), WIFI_OK, now=NIGHT)
        self.assertFalse(ok)
        self.assertIn("hot", reason)

    def test_unplugged_and_daytime_refused(self):
        ok, _ = ev.conditions(battery(plugged="UNPLUGGED"), WIFI_OK, now=NIGHT)
        self.assertFalse(ok)
        ok, reason = ev.conditions(battery(), WIFI_OK, now=NOON)
        self.assertFalse(ok)
        self.assertIn("window", reason)

    def test_missing_battery_api(self):
        def boom(cmd):
            raise OSError("missing")
        ok, reason = ev.conditions(boom, WIFI_OK, now=NIGHT)
        self.assertFalse(ok)
        self.assertEqual(reason, "termux-api-missing")


def score(passed, false_claims=0, peak=1000, tps=10.0):
    return {"passed": passed, "false_claims": false_claims,
            "peak_kib": peak, "tokens_per_second": tps}


class DecideTest(unittest.TestCase):
    def test_kept_only_when_all_four_rules_pass(self):
        keep, reasons = ev.decide(score(3), score(4, tps=9.5))
        self.assertTrue(keep, reasons)

    def test_each_rule_can_veto(self):
        self.assertFalse(ev.decide(score(4), score(4))[0])                    # not more tests
        self.assertFalse(ev.decide(score(3), score(4, false_claims=1))[0])    # more false claims
        self.assertFalse(ev.decide(score(3), score(4, peak=ev.BUDGET_KIB + 1))[0])
        self.assertFalse(ev.decide(score(3), score(4, tps=8.0))[0])           # >10% slower
        self.assertFalse(ev.decide(score(3), score(4, tps=None))[0])          # unmeasured speed


class FilesTest(unittest.TestCase):
    def test_holdout_conversion(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "holdout.jsonl"
            path.write_text(json.dumps({"name": "t1", "prompt": "Write f(x).",
                                        "tests": [[[2], 4]]}) + "\n")
            tasks = ev.holdout_tasks(path)
            self.assertEqual(tasks[0]["tests"], [([2], 4)])

    def test_apply_keep_replaces_lora(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "local-model.json"
            config.write_text(json.dumps({"server": "s", "model": "m",
                                          "args": ["-c", "8192", "--lora", "old.gguf"]}))
            ev.apply_keep(config, "new.gguf")
            data = json.loads(config.read_text())
            self.assertEqual(data["args"], ["-c", "8192", "--lora", "new.gguf"])
            self.assertEqual(data["server"], "s")


if __name__ == "__main__":
    unittest.main()
