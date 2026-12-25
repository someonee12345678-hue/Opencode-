import unittest

import colab_backup


def fake(results):
    calls = []

    def invoke(args, **kwargs):
        calls.append(args)
        text = results.get(args[1], "")

        class Done:
            returncode = 0 if args[1] != "run" or "fail" not in text else 1
            stdout = text
            stderr = ""
        return Done()
    invoke.calls = calls
    return invoke


class ColabTest(unittest.TestCase):
    def test_parse_usage(self):
        self.assertEqual(colab_backup.parse_usage("You have used 12.5 compute units so far"), 12.5)
        self.assertIsNone(colab_backup.parse_usage("no numbers here"))

    def test_check_login_states(self):
        ok, _ = colab_backup.check_login(fake({"usage": "3 units used"}))
        self.assertTrue(ok)
        ok, message = colab_backup.check_login(fake({"usage": "please sign in first"}))
        self.assertFalse(ok)
        self.assertIn("not signed in", message)

    def test_round_stops_runtime_in_finally(self):
        invoke = fake({"usage": "3 units used", "run": "fail"})
        message = colab_backup.run_round("train_kernel.py", invoke)
        self.assertIn("FAIL", message)
        stops = [c for c in invoke.calls if c[1] == "stop"]
        self.assertEqual(len(stops), 3)  # one finally per GPU tried
        runs = [c for c in invoke.calls if c[1] == "run"]
        self.assertEqual([c[3] for c in runs], ["G4", "A100", "T4"])
        for call in runs:
            self.assertNotIn("--keep", call)

    def test_round_refuses_over_cap(self):
        invoke = fake({"usage": "31 units used"})
        message = colab_backup.run_round("train_kernel.py", invoke)
        self.assertIn("cap", message)
        self.assertFalse(any(c[1] == "run" for c in invoke.calls))


if __name__ == "__main__":
    unittest.main()
