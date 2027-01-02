"""Mock the existing GitHub issue protocol; no live requests."""
import tempfile
import unittest
from pathlib import Path

from panel.ledger import Ledger
from panel.register import load_register
from panel.router import Router, GitHubIssueExecutor
from panel.tests.test_panel import fixture_register, job


class FakeGitHub:
    repository = "someonee12345678-hue/Opencode-"

    def __init__(self):
        self.issues = []
        self.posts = 0

    def pages(self, path, params):
        assert path == "/issues"
        return list(self.issues)

    def call(self, method, path, data=None):
        assert method == "POST" and path == "/issues"
        self.posts += 1
        item = {**data, "number": self.posts, "state": "open",
                "user": {"login": "someonee12345678-hue"}}
        self.issues.append(item)
        return item


class ExecutorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger = Ledger(Path(self.tmp.name) / "ledger")
        self.lanes = {lane["name"]: lane for lane in fixture_register()}
        self.github = FakeGitHub()
        self.task = job(approval="micah", payload={
            "title": "Example", "text": "Add a small calculator",
            "files": ["panel/example.py"], "acceptance_test": "calculator test passes"})
        self.executor = GitHubIssueExecutor(self.github)

    def test_chatgpt_queues_one_issue_and_reconciles_replay(self):
        router = Router([self.lanes["chatgpt"]], self.ledger)
        for _ in range(2):
            result = router.route(self.task, github=self.executor, legal=False, approved_by="micah")
            self.assertEqual(result["status"], "queued")
        self.assertEqual(self.github.posts, 1)
        item = self.github.issues[0]
        self.assertEqual(item["labels"], ["chatgpt-job"])
        self.assertIn("Files: panel/example.py", item["body"])
        self.assertIn("Acceptance test: calculator test passes", item["body"])

    def test_muse_disabled_then_owner_enabled_single_bundle(self):
        muse = self.lanes["muse"]
        self.assertFalse(muse["on"])
        task = {**self.task, "kind": "report"}
        self.assertEqual(Router([muse], self.ledger).route(task, github=self.executor,
                         legal=False, approved_by="micah")["status"], "stalled")
        router = Router([{**muse, "on": True}], self.ledger)
        self.assertEqual(router.route(task, github=self.executor, legal=False,
                                      approved_by="micah")["status"], "queued")
        self.assertEqual(self.github.issues[0]["labels"], ["for-muse"])
        self.assertEqual(self.github.posts, 1)

    def test_refuses_private_unapproved_or_legal_dispatch(self):
        router = Router([self.lanes["chatgpt"]], self.ledger)
        for task, legal, approval in [(self.task, True, "micah"),
                ({**self.task, "privacy": "micah"}, False, "micah"),
                (self.task, False, None)]:
            self.assertNotEqual(router.route(task, github=self.executor, legal=legal,
                                             approved_by=approval)["status"], "queued")
        self.assertEqual(self.github.posts, 0)

    def test_qwen_stays_manual_deepseek_stays_refused(self):
        qwen = self.lanes["qwen-paste"]
        result = Router([qwen], self.ledger).route(self.task, github=self.executor,
                                     legal=False, approved_by="micah")
        self.assertEqual(result["status"], "manual")
        deepseek = {**self.lanes["zen-deepseek"], "on": True}
        result = Router([deepseek], self.ledger).route(self.task, github=self.executor,
                                     legal=True, approved_by="micah")
        self.assertEqual(result["status"], "stalled")
        self.assertEqual(self.github.posts, 0)

    def test_critic_different_company(self):
        codex = self.lanes["codex"]
        chatgpt = self.lanes["chatgpt"]
        task = {**self.task, "payload": {**self.task["payload"],
            "action": "critic_review", "author_lane": "codex", "subject": "plan"}}
        result = Router([codex, chatgpt], self.ledger).route(task, github=self.executor,
                                     legal=False, approved_by="micah")
        self.assertEqual(result["status"], "stalled")
        self.assertEqual(self.github.posts, 0)

    def test_uncertain_post_is_not_retried_or_fallen_back(self):
        class Uncertain(FakeGitHub):
            def call(self, *args, **kwargs):
                super().call(*args, **kwargs)
                raise OSError("response lost")
        github = Uncertain()
        router = Router([self.lanes["chatgpt"], {**self.lanes["muse"], "on": True}],
                        self.ledger)
        result = router.route(self.task, github=GitHubIssueExecutor(github),
                              legal=False, approved_by="micah")
        self.assertEqual(result["status"], "uncertain")
        self.assertEqual(github.posts, 1)
        result = router.route(self.task, github=GitHubIssueExecutor(github),
                              legal=False, approved_by="micah")
        self.assertEqual(result["status"], "queued")
        self.assertEqual(github.posts, 1)

    def test_direct_executor_requires_actual_approval_and_classification(self):
        self.assertEqual(self.executor(self.lanes["chatgpt"], self.task)["status"], "failed")
        self.assertEqual(self.github.posts, 0)
