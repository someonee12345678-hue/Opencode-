import json
import logging
import os
import unittest
from unittest.mock import patch

from panel.notify import StallNotifier


REPOSITORY = "acme/Opencode-"
ISSUE = "42"
OWNER = "acme"
TOKEN = "test-credential"
STALLED = (
    "@acme Panel alert: one or more stalls are active. "
    "Check the local panel for details."
)
CLEARED = (
    "@acme Panel alert: reported stalls have cleared. "
    "Check the local panel for details."
)


class StallNotifierTests(unittest.TestCase):
    def notifier(self, **kwargs):
        return StallNotifier(
            github_token=TOKEN, repository=REPOSITORY, issue_number=ISSUE, **kwargs
        )

    @staticmethod
    def body(request):
        return json.loads(request.data.decode("utf-8"))["body"]

    def test_github_comment_mentions_owner_and_contains_only_fixed_text(self):
        github_requests = []
        notifier = self.notifier(github_transport=github_requests.append, interval=0)
        item = {
            "type": "lane", "id": "private-job-identifier", "job_id": "private-job-identifier",
            "error": "private details", "payload": "must not escape",
        }

        notifier([item, item])
        notifier([item])

        self.assertEqual(len(github_requests), 1)
        request = github_requests[0]
        self.assertEqual(
            request.full_url,
            f"https://api.github.com/repos/{REPOSITORY}/issues/{ISSUE}/comments",
        )
        self.assertEqual(request.get_header("Authorization"), "Bearer " + TOKEN)
        self.assertEqual(self.body(request), STALLED)
        for private_value in ("private-job-identifier", "private details", "must not escape"):
            self.assertNotIn(private_value, self.body(request))

    def test_loads_github_credentials_and_pinned_issue_from_environment(self):
        settings = {
            "PANEL_GITHUB_TOKEN": TOKEN,
            "PANEL_GITHUB_REPOSITORY": REPOSITORY,
            "PANEL_ALERTS_ISSUE": ISSUE,
        }
        with patch.dict(os.environ, settings, clear=True):
            notifier = StallNotifier.from_environment()

        self.assertTrue(notifier.github_enabled)
        self.assertEqual(notifier.owner, OWNER)
        self.assertEqual(notifier.issue_number_valid, int(ISSUE))

    def test_cleared_notice_is_fixed_and_deduplicated(self):
        requests = []
        notifier = self.notifier(github_transport=requests.append, interval=0)
        item = {"type": "node", "id": "phone-1"}

        notifier([item])
        notifier.cleared(item)
        notifier.cleared(item)

        self.assertEqual([self.body(req) for req in requests], [STALLED, CLEARED])

    def test_github_and_webhook_channels_are_independent(self):
        github_attempts = []
        webhook_requests = []

        def fail_github(request):
            github_attempts.append(request)
            raise RuntimeError(TOKEN)

        notifier = self.notifier(
            webhook_url="https://hooks.example.invalid/secret",
            github_transport=fail_github,
            webhook_transport=webhook_requests.append,
            interval=0,
        )

        notifier([{"type": "lane", "id": "job-7"}])

        self.assertEqual(len(github_attempts), 1)
        self.assertEqual(len(webhook_requests), 1)
        webhook_body = json.loads(webhook_requests[0].data.decode("utf-8"))
        self.assertEqual(webhook_body, {"text": STALLED})
        self.assertNotIn("job-7", webhook_body["text"])

    def test_webhook_is_sent_even_when_github_is_not_configured(self):
        requests = []
        notifier = StallNotifier(
            "https://hooks.example.invalid/secret",
            webhook_transport=requests.append,
            interval=0,
        )

        notifier([{"type": "node", "id": "phone"}])

        self.assertEqual(len(requests), 1)
        self.assertEqual(
            json.loads(requests[0].data.decode("utf-8"))["text"],
            "Panel alert: one or more stalls are active. Check the local panel for details.",
        )

    def test_rate_limits_and_flushes_queued_notices(self):
        now = [0]
        requests = []
        notifier = self.notifier(
            github_transport=requests.append, interval=30, clock=lambda: now[0]
        )

        notifier([{"type": "node", "id": "phone"}])
        notifier([{"type": "node", "id": "laptop"}])
        self.assertEqual(len(requests), 1)
        now[0] = 30
        notifier.flush()
        self.assertEqual(len(requests), 2)
        self.assertEqual(self.body(requests[1]), STALLED)

    def test_rejects_unsafe_identifiers_and_invalid_configuration(self):
        requests = []
        notifier = self.notifier(github_transport=requests.append, interval=0)
        notifier([
            {"type": "node", "id": "203.0.113.4"},
            {"type": "node", "id": "phone", "job_id": "bad id"},
            {"type": "unknown", "id": "phone"},
        ])
        self.assertEqual(requests, [])

        invalid_issue = StallNotifier(
            github_token=TOKEN, repository=REPOSITORY, issue_number="0",
            github_transport=requests.append, interval=0,
        )
        invalid_issue([{"type": "node", "id": "phone"}])
        self.assertEqual(requests, [])

        for url in ("http://example.invalid/hook", "https://user@example.invalid/hook"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                StallNotifier(url)

    def test_delivery_failures_do_not_log_credentials(self):
        notifier = self.notifier(
            github_transport=lambda _: (_ for _ in ()).throw(RuntimeError(TOKEN)),
            interval=0,
        )
        with self.assertLogs("panel.notify", level=logging.WARNING) as captured:
            notifier([{"type": "node", "id": "phone"}])
        self.assertIn("panel GitHub alert delivery failed", captured.output[0])
        self.assertNotIn(TOKEN, "\n".join(captured.output))


if __name__ == "__main__":
    unittest.main()
