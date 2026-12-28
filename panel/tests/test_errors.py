import unittest

from panel.errors import ERROR_CODES, ErrorResolver


class ErrorCodesTest(unittest.TestCase):
    def test_every_code_carries_meaning_and_fix(self):
        for code, entry in ERROR_CODES.items():
            self.assertRegex(code, r"^[A-Z]+-\d{3}$")
            self.assertTrue(entry["meaning"])
            self.assertTrue(entry["fix"])

    def test_site_001_fix_is_reload_then_relearn(self):
        self.assertIn("reload", ERROR_CODES["SITE-001"]["fix"])
        self.assertIn("relearn", ERROR_CODES["SITE-001"]["fix"])

    def test_first_failure_runs_the_set_fix(self):
        resolver = ErrorResolver()
        result = resolver.handle("SITE-001", "shop.example")
        self.assertEqual(result["action"], "auto_fix")
        self.assertFalse(result["escalated"])
        self.assertEqual(result["fix"], ERROR_CODES["SITE-001"]["fix"])

    def test_double_failure_escalates_to_owner(self):
        seen = []
        resolver = ErrorResolver(notify=seen.append)
        resolver.handle("NET-001", "lane-a")
        second = resolver.handle("NET-001", "lane-a")
        self.assertTrue(second["escalated"])
        self.assertEqual(second["action"], "escalate")
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0]["code"], "NET-001")

    def test_triple_failure_restarts_the_cycle(self):
        resolver = ErrorResolver()
        resolver.handle("SITE-002", "k")
        resolver.handle("SITE-002", "k")
        third = resolver.handle("SITE-002", "k")
        self.assertEqual(third["action"], "auto_fix")

    def test_success_resets_the_streak(self):
        resolver = ErrorResolver()
        resolver.handle("OCR-001", "f1")
        resolver.reset("OCR-001", "f1")
        self.assertEqual(resolver.handle("OCR-001", "f1")["action"], "auto_fix")

    def test_same_code_other_key_is_independent(self):
        resolver = ErrorResolver()
        resolver.handle("AUTH-001", "lane-a")
        self.assertEqual(resolver.handle("AUTH-001", "lane-b")["action"],
                         "auto_fix")

    def test_unknown_code_refused(self):
        resolver = ErrorResolver()
        with self.assertRaises(KeyError):
            resolver.handle("SITE-999", "k")


if __name__ == "__main__":
    unittest.main()
