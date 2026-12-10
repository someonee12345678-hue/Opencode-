import math
import random
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import drift


class TestBernoulliCusum(unittest.TestCase):
    def test_failure_and_success_weights(self):
        cusum = drift.BernoulliCusum()
        self.assertEqual(cusum.update(True), "ok")
        self.assertAlmostEqual(cusum.score, 1.0986, places=4)
        before = cusum.score
        cusum.update(False)
        self.assertAlmostEqual(before - cusum.score, 0.2513, places=4)
        for _ in range(20):
            cusum.update(False)
        self.assertEqual(cusum.score, 0.0)

    def test_watch_and_alarm(self):
        cusum = drift.BernoulliCusum()
        self.assertEqual(cusum.update(True), "ok")
        self.assertEqual(cusum.update(True), "ok")
        self.assertEqual(cusum.update(True), "watch")

        cusum = drift.BernoulliCusum()
        for _ in range(4):
            cusum.update(True)
        self.assertEqual(cusum.update(True), "alarm")
        self.assertEqual(cusum.alarmed_at, 5)

    def test_only_successes(self):
        cusum = drift.BernoulliCusum()
        for _ in range(10):
            self.assertEqual(cusum.update(False), "ok")
        self.assertEqual(cusum.score, 0.0)

    def test_seeded_simulation(self):
        rng = random.Random(20261209)
        alarms = 0
        for _ in range(200):
            cusum = drift.BernoulliCusum()
            for _ in range(400):
                if cusum.update(rng.random() < 0.10) == "alarm":
                    alarms += 1
                    break
        self.assertLess(alarms / 200, 0.30)

        rng = random.Random(20261209)
        caught = 0
        for _ in range(200):
            cusum = drift.BernoulliCusum()
            for _ in range(60):
                if cusum.update(rng.random() < 0.30) == "alarm":
                    caught += 1
                    break
        self.assertGreaterEqual(caught / 200, 0.80)


class TestDriftMonitor(unittest.TestCase):
    def test_new_key_resets_and_marks_rebaseline(self):
        monitor = drift.DriftMonitor()
        monitor.record("m", "k1", False)
        monitor.record("m", "k2", True)
        self.assertIn("m", monitor.rebaseline_needed)
        status = monitor.status("m")
        self.assertEqual(status["key"], "k2")
        self.assertEqual(status["answers"], 1)
        self.assertTrue(status["rebaseline_needed"])

    def test_tag_can_alarm(self):
        monitor = drift.DriftMonitor()
        for _ in range(5):
            monitor.record("m", "k1", True, tags=("difficulty:hard",))
        status = monitor.status("m")
        self.assertEqual(status["tags"]["difficulty:hard"], "alarm")

    def test_day_backstop(self):
        monitor = drift.DriftMonitor()
        self.assertTrue(monitor.day_backstop(7, 20))
        self.assertFalse(monitor.day_backstop(6, 20))

    def test_pooled_certification(self):
        one_day = drift.pooled_certification([(19, 20)], 0.97)
        self.assertFalse(one_day["eligible"])

        good = drift.pooled_certification([(19, 20)] * 7, 0.97)
        self.assertTrue(good["eligible"])
        self.assertTrue(good["within_bar"])

        bad = drift.pooled_certification([(17, 20)] * 7, 0.97)
        self.assertFalse(bad["within_bar"])

    def test_ewma_constant(self):
        self.assertEqual(
            drift.ewma([0.5, 0.5, 0.5], lam=0.2),
            [0.5, 0.5, 0.5],
        )


class AlarmLatchTests(unittest.TestCase):
    def test_an_alarm_stays_on_until_reset(self):
        cusum = drift.BernoulliCusum()
        for _ in range(5):
            cusum.update(True)
        for _ in range(30):
            state = cusum.update(False)
        self.assertEqual(state, "alarm")
        self.assertEqual(cusum.alarmed_at, 5)
        cusum.reset()
        self.assertEqual(cusum.update(False), "ok")


if __name__ == "__main__":
    unittest.main()
