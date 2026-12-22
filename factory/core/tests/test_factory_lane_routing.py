"""Factory-level routing for GitHub jobs that require the phone lane."""

from factory.server import FactoryApp


def test_github_issue_phone_request_flows_through_registered_phone_lane(config):
    app = FactoryApp(config)

    class Phone:
        def submit(self, job):
            assert job["origin"] == "github"
            return {"queued": True, "issue_number": 1}

        def poll_result(self, job, number):
            return {"status": "text", "reply": "answer"}

        def complete(self, job_id, confirmed=False):
            return confirmed

    app.phone_bridge = Phone()
    app.queue.enqueue({
        "id": "github-phone",
        "origin": "github",
        "target": "qwen4",
        "required_resources": ["phone"],
        "text": "answer this request",
        "privacy": "public",
    })

    assert app.drain_once() == {
        "id": "github-phone", "status": "done", "reply": "answer",
    }
    assert app.queue.get("github-phone")["state"] == "completed"
