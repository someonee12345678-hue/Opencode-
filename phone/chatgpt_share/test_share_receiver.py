"""Tests for share_receiver.py (Termux ChatGPT share receiver).

`gh` is faked with an in-memory client and termux-notification with a
recorder; no network, no token. The install test runs install.sh with
stub `pkg` and `gh` commands on PATH and a throwaway HOME.
Run from this folder:  python3 -m unittest test_share_receiver -v
"""

import os
import re
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

if __package__:
    from . import share_receiver as sr
else:
    import share_receiver as sr

HERE = Path(__file__).resolve().parent
MARKER = "<!-- chatgpt-result:702:0123456789abcdef -->"


def good_issue(**overrides):
    issue = {
        "number": 702,
        "state": "open",
        "user": {"login": sr.OWNER},
        "labels": [{"name": "chatgpt-job"}],
    }
    issue.update(overrides)
    return issue


class FakeGh:
    """Stands in for GhClient; records calls, touches no network."""

    def __init__(self, issue=None, wake_issue=702):
        self.issue = good_issue() if issue is None else issue
        self.wake_issue = wake_issue
        self.posted = []          # (number, body)
        self.issue_requests = []  # numbers asked for
        self.wake_requests = 0

    def get_issue(self, number):
        self.issue_requests.append(number)
        return self.issue

    def get_wake_issue_number(self):
        self.wake_requests += 1
        return self.wake_issue

    def post_comment(self, number, body):
        self.posted.append((number, body))


class ShareTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.log_file = self.dir / "log"
        self.notes = []

    def share_text(self, text, gh):
        path = self.dir / "shared.txt"
        if isinstance(text, bytes):
            path.write_bytes(text)
        else:
            path.write_text(text, encoding="utf-8")
        return sr.handle_share(str(path), gh, notify_fn=self.notes.append,
                               log_file=self.log_file)

    def log_text(self):
        return self.log_file.read_text(encoding="utf-8")

    def test_marker_present_posts_as_is(self):
        gh = FakeGh()
        text = f"Here is the answer.\n\n{MARKER}\n"
        message = self.share_text(text, gh)
        self.assertEqual(message, "Posted to #702")
        self.assertEqual(self.notes, ["Posted to #702"])
        self.assertEqual(gh.posted, [(702, text)])
        self.assertEqual(gh.wake_requests, 0)
        self.assertIn("posted #702", self.log_text())
        self.assertNotIn("Here is the answer", self.log_text())

    def test_marker_missing_uses_wake_job_and_adds_marker(self):
        gh = FakeGh(wake_issue=702)
        text = "An answer with no marker."
        message = self.share_text(text, gh)
        self.assertEqual(message, "Posted to #702")
        self.assertEqual(gh.wake_requests, 1)
        self.assertEqual(len(gh.posted), 1)
        number, body = gh.posted[0]
        self.assertEqual(number, 702)
        self.assertTrue(body.startswith(text))
        match = sr.MARKER_RE.search(body)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), "702")

    def test_closed_issue_refused(self):
        gh = FakeGh(issue=good_issue(state="closed"))
        message = self.share_text(f"Answer.\n{MARKER}", gh)
        self.assertIn("closed", message)
        self.assertEqual(self.notes, [message])
        self.assertEqual(gh.posted, [])
        self.assertIn("refused", self.log_text())

    def test_non_owner_issue_refused(self):
        gh = FakeGh(issue=good_issue(user={"login": "someone-else"}))
        message = self.share_text(f"Answer.\n{MARKER}", gh)
        self.assertIn("not opened by the owner", message)
        self.assertEqual(gh.posted, [])

    def test_legal_label_refused(self):
        issue = good_issue(labels=[{"name": "chatgpt-job"},
                                   {"name": "legal"}])
        gh = FakeGh(issue=issue)
        message = self.share_text(f"Answer.\n{MARKER}", gh)
        self.assertIn("legal", message)
        self.assertEqual(gh.posted, [])

    def test_missing_chatgpt_job_label_refused(self):
        gh = FakeGh(issue=good_issue(labels=[]))
        message = self.share_text(f"Answer.\n{MARKER}", gh)
        self.assertIn("chatgpt-job", message)
        self.assertEqual(gh.posted, [])

    def test_empty_text_refused(self):
        gh = FakeGh()
        message = self.share_text("  \n\n", gh)
        self.assertIn("empty", message)
        self.assertEqual(gh.posted, [])
        self.assertEqual(gh.issue_requests, [])

    def test_link_shared_asks_for_text_and_fetches_nothing(self):
        gh = FakeGh()
        message = sr.handle_share(
            "https://chatgpt.com/share/12345678-abcd", gh,
            notify_fn=self.notes.append, log_file=self.log_file)
        self.assertIn("long-press", message)
        self.assertEqual(self.notes, [message])
        self.assertEqual(gh.posted, [])
        self.assertEqual(gh.issue_requests, [])
        self.assertEqual(gh.wake_requests, 0)
        self.assertIn("link shared", self.log_text())

    def test_oversize_text_refused(self):
        gh = FakeGh()
        big = b"x" * (sr.MAX_TEXT_BYTES + 1)
        message = self.share_text(big, gh)
        self.assertIn("cap", message)
        self.assertEqual(gh.posted, [])
        self.assertEqual(gh.issue_requests, [])


class InstallTests(unittest.TestCase):
    """install.sh with stub pkg/gh: an existing hook must be kept."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir()
        stub = Path(self.tmp.name) / "stubbin"
        stub.mkdir()
        (stub / "pkg").write_text(
            "#!/bin/sh\n"
            "if [ \"$1\" = list-installed ]; then\n"
            "  printf 'python/3.12.3\\ngh/2.102.0\\ntermux-api/0.50.1\\n'\n"
            "fi\n"
            "exit 0\n", encoding="utf-8")
        (stub / "gh").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        for name in ("pkg", "gh"):
            (stub / name).chmod(0o755)
        self.env = dict(os.environ)
        self.env["HOME"] = str(self.home)
        self.env["PATH"] = str(stub) + ":/usr/bin:/bin"

    def run_install(self):
        return subprocess.run(
            ["bash", str(HERE / "install.sh")],
            env=self.env, capture_output=True, text=True, timeout=60)

    def test_existing_hook_kept_and_install_is_repeatable(self):
        bin_dir = self.home / "bin"
        bin_dir.mkdir()
        old_hook = "#!/bin/sh\n# my own editor hook\necho old \"$1\"\n"
        (bin_dir / "termux-file-editor").write_text(old_hook,
                                                    encoding="utf-8")

        first = self.run_install()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)

        hook = (bin_dir / "termux-file-editor").read_text(encoding="utf-8")
        self.assertIn("chatgpt-share hook", hook)
        self.assertIn("share_receiver.py", hook)
        chain = bin_dir / ".termux-file-editor.before-chatgpt-share"
        self.assertEqual(chain.read_text(encoding="utf-8"), old_hook)
        self.assertTrue(os.access(chain, os.X_OK))
        receiver = (self.home / ".local" / "share" / "chatgpt-share"
                    / "share_receiver.py")
        self.assertTrue(receiver.is_file())
        url_hook = (bin_dir / "termux-url-opener").read_text(
            encoding="utf-8")
        self.assertIn("chatgpt-share hook", url_hook)
        self.assertIn("--url", url_hook)

        second = self.run_install()
        self.assertEqual(second.returncode, 0,
                         second.stdout + second.stderr)
        self.assertEqual(chain.read_text(encoding="utf-8"), old_hook)
        hook_again = (bin_dir / "termux-file-editor").read_text(
            encoding="utf-8")
        self.assertEqual(hook_again, hook)


if __name__ == "__main__":
    unittest.main()
