"""Browser fallback handoff and legal-content refusal tests."""

from factory.adapters.browser_lane import BrowserFallbackLane
from factory.server import FactoryApp


class FakeClient:
    def __init__(self):
        self.issues = []
        self.calls = 0

    def is_private(self, repo):
        return True

    def list_issues(self, repo):
        return list(self.issues)

    def create_issue(self, repo, title, body):
        self.calls += 1
        issue = {"number": self.calls, "title": title, "body": body}
        self.issues.append(issue)
        return issue


class FakeBridge:
    _repo = "owner/private-bridge"

    def __init__(self):
        self.client = FakeClient()

    def _github(self):
        return self.client

    def poll_result(self, job, issue_number):
        return {"status": "text", "reply": "answer"}


def job(**changes):
    return {
        "id": "browser-job",
        "text": "Please complete this task",
        "privacy": "public",
        **changes,
    }


def test_browser_lane_emits_deepseek_folder_agent_issue():
    bridge = FakeBridge()
    lane = BrowserFallbackLane(bridge)

    ticket = lane.submit(job())

    assert ticket["queued"] and ticket["issue_number"] == 1
    assert bridge.client.issues[0]["title"] == "[Builder-Text]"
    assert bridge.client.issues[0]["body"] == (
        "UNIVERSAL-BUILDER-JOB/1\nTASK: browser-job\nPROVIDER: deepseek\n\n"
        "PROMPT:\nPlease complete this task"
    )


def test_legal_engine_and_legal_text_are_refused_before_bridge_use():
    bridge = FakeBridge()
    lane = BrowserFallbackLane(bridge)

    cases = (
        job(engine="legal-engine"),
        job(text="Please review this legal contract"),
        job(files=["case-file.txt"]),
        job(text="Help me draft an NDA"),
        job(text="I need advice about eviction"),
        job(text="Can I sue over this?"),
        job(text="Can you review a bankruptcy filing?"),
        job(text="How do I get a restraining order?"),
        job(text="Explain this probate notice"),
        job(text="Calculate child support and alimony"),
        job(text="Draft a power of attorney"),
        job(text="I have a personal injury claim"),
    )
    for request in cases:
        assert lane.submit(request)["reason"] == "legal content refused"
    assert bridge.client.calls == 0


def test_browser_lane_can_be_disabled():
    bridge = FakeBridge()

    result = BrowserFallbackLane(bridge, enabled=False).submit(job())

    assert result["reason"] == "browser lane disabled"
    assert bridge.client.calls == 0


def test_browser_retry_reconciles_existing_issue_without_duplicate():
    bridge = FakeBridge()
    lane = BrowserFallbackLane(bridge)

    first = lane.submit(job())
    second = lane.submit(job())

    assert first["issue_number"] == second["issue_number"] == 1
    assert bridge.client.calls == 1


def test_chatbot_failure_falls_back_to_browser_and_reports_answer(config, monkeypatch):
    app = FactoryApp(config)
    bridge = FakeBridge()
    app.browser_lane = BrowserFallbackLane(bridge)
    app._github_interval = 1
    clock = [2000.0]
    monkeypatch.setattr("factory.server.time.time", lambda: clock[0])

    def fail(prompt):
        raise RuntimeError("chatbot unavailable")

    app.chatbot._chatbot.complete = fail
    app.queue.enqueue({
        "id": "browser-fallback",
        "target": "generic",
        "text": "Complete the task",
        "privacy": "public",
    })

    queued = app.drain_once()

    assert queued["status"] == "waiting"
    assert "browser" in app.queue.get("browser-fallback")["job"]["required_resources"]
    clock[0] += 2
    result = app.drain_once()

    assert result == {
        "id": "browser-fallback", "status": "done", "reply": "answer",
    }
    assert app.queue.get("browser-fallback")["result"]["reply"] == "answer"
