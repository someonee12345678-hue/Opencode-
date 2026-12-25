import unittest

import failure_loop


class LoopTest(unittest.TestCase):
    def results(self):
        return {"runs": [
            {"label": "plain", "tasks": [{"task": "is_prime", "passed": False,
                                          "prompt": "p", "answer": "a"}]},
            {"label": "adapter", "tasks": [
                {"task": "is_prime", "passed": True, "prompt": "p1", "answer": "a1"},
                {"task": "fizzbuzz", "passed": False, "prompt": "p2", "answer": "a2"},
            ]},
        ]}

    def test_only_adapter_failures(self):
        items = failure_loop.failed_items(self.results())
        self.assertEqual([item["name"] for item in items], ["fizzbuzz"])

    def test_issue_shape(self):
        created = {}

        def gh(args):
            created["args"] = args

            class Done:
                stdout = "https://example.invalid/issues/1"
            return Done()

        url = failure_loop.open_issue(failure_loop.failed_items(self.results()), gh, "o/r")
        self.assertEqual(url, "https://example.invalid/issues/1")
        self.assertIn("chatgpt-job", created["args"])
        body = created["args"][created["args"].index("--body") + 1]
        self.assertIn("fizzbuzz", body)
        for banned in ("Muse", "Hermes", "automation"):
            self.assertNotIn(banned, body)

    def test_legal_item_refused(self):
        items = [{"name": "x", "prompt": "Write to the court about the defendant", "answer": ""}]
        with self.assertRaises(ValueError):
            failure_loop.open_issue(items, lambda args: None, "o/r")


if __name__ == "__main__":
    unittest.main()
