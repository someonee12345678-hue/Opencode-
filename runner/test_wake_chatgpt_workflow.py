import re
import unittest
from pathlib import Path


class WakeWorkflowTests(unittest.TestCase):
    def test_dispatch_only_with_limited_permissions(self):
        text = Path(__file__).with_name("wake-chatgpt.yml").read_text()
        self.assertIn("workflow_dispatch:", text)
        self.assertIn("issue:", text)
        self.assertNotIn("schedule:", text)
        permissions = re.search(r"(?m)^permissions:\n((?:  [^\n]*\n)+)", text)
        self.assertIsNotNone(permissions)
        self.assertEqual(permissions.group(1).splitlines(),
                         ["  contents: write", "  pull-requests: write"])
        # Runs may overlap: the publisher writes with the file sha and retries,
        # so no concurrency group (which would drop a pending wake) is used.
        self.assertNotIn("concurrency:", text)
        self.assertIn("persist-credentials: false", text)
        self.assertIn("python3 -m factory.chatgpt_wake", text)
        self.assertNotIn("secrets.", text)


if __name__ == "__main__":
    unittest.main()
