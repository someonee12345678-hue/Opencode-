import json
import time

from factory.clarification import clarify
from factory.github_lane import GitHubLane
from factory.server import FactoryApp


class Lane:
    _repo = "owner/project"

    def __init__(self, ledger):
        self._ledger = ledger
        self.comments = []
        self.assignments = 0

    def _json(self, args):
        return [self.comments]

    def create_comment(self, repo, number, body):
        self.comments.append({"id": 10, "body": body})
        return {"id": "10"}

    def assign_issue(self, number):
        self.assignments += 1
        return {"status": "assigned"}

    def reconcile_job(self, job, review_helper=None):
        return {"status": "waiting"}


def test_missing_details_wait_for_new_owner_comment(config, monkeypatch):
    monkeypatch.setenv("FACTORY_GITHUB_TOKEN", "example")
    now = [time.time()]
    monkeypatch.setattr(time, "time", lambda: now[0])
    config["github_lane"]["repo"] = "owner/project"
    app = FactoryApp(config)
    lane = Lane(app.ledger)
    app.github_lane = lane
    app.queue.enqueue({"id": "issue-9", "number": 9, "origin": "github", "text": "fix it"})
    assert app.drain_once()["reason"] == "awaiting owner clarification"
    assert app.queue.depth() == 1
    assert lane.assignments == 0
    lane.comments.append({"id": 11, "author_association": "CONTRIBUTOR",
                          "body": "Files: src/a.py\nAcceptance test: pytest"})
    now[0] += max(1.0, app._github_interval) + 1
    assert app.drain_once()["reason"] == "awaiting owner clarification"
    assert len(lane.comments) == 2
    lane.comments.append({"id": 12, "author_association": "OWNER",
                          "body": "Files: src/a.py\nAcceptance test: pytest"})
    now[0] += max(1.0, app._github_interval) + 1
    assert app.drain_once()["reason"] == "GitHub handoff awaiting review"
    assert lane.assignments == 1


def test_uncertain_comment_does_not_get_reposted(config):
    app = FactoryApp(config)
    lane = Lane(app.ledger)
    def unconfirmed_post(repo, number, body):
        lane.comments.append({"id": 13, "body": body})
        return None

    lane.create_comment = unconfirmed_post
    job = {"id": "issue-1", "number": 1, "text": "", "code_target": "owner/project"}
    assert clarify(lane, job) == "clarification comment unconfirmed"
    lane.create_comment = lambda *args: (_ for _ in ()).throw(AssertionError())
    assert clarify(lane, job) == "awaiting owner clarification"
    assert len(lane.comments) == 1


def test_complete_issue_does_not_post_questions(config):
    app = FactoryApp(config)
    lane = Lane(app.ledger)
    job = {"id": "issue-1", "number": 1, "code_target": "owner/project",
           "text": "Files: src/a.py\nAcceptance test: pytest"}
    assert clarify(lane, job) is None
    assert lane.comments == []


def test_wrong_target_is_not_guessed(config):
    app = FactoryApp(config)
    lane = Lane(app.ledger)
    job = {"id": "issue-1", "number": 1, "code_target": "owner/project",
           "text": "Target: other/project\nFiles: src/a.py\nAcceptance test: pytest"}
    assert clarify(lane, job) == "awaiting owner clarification"
    assert "target repository" in lane.comments[0]["body"]


def test_new_issue_is_not_assigned_before_clarification(config):
    app = FactoryApp(config)
    calls = []

    def run(args, **kwargs):
        if args[1:3] == ["issue", "list"]:
            payload = []
        else:
            payload = {"number": 5}
            calls.append(json.loads(kwargs["input"]))
        return type("Response", (), {"returncode": 0, "stdout": json.dumps(payload)})()

    lane = GitHubLane("owner/project", app.ledger, runner=run)
    issue = lane.create_job_issue(
        {"id": "job", "text": "fix", "files": ["src/a.py"], "acceptance_test": "pytest"},
        assign=False,
    )
    assert issue["assigned_to"] is None
    assert "assignees" not in calls[0]
    assert "Files: src/a.py" in calls[0]["body"]
    assert "Acceptance test: pytest" in calls[0]["body"]
