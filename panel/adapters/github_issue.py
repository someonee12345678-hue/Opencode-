"""Issue-based asynchronous job handoff."""

from panel.adapters.base import Adapter, result


class GitHubIssueAdapter(Adapter):
    def __init__(self, lane, ledger, *, client):
        super().__init__(lane, ledger)
        self.client = client

    def _run(self, job):
        if job["privacy"] != "public" or job["payload_ref"] is not None:
            raise ValueError("only public inline jobs may be posted")
        title = job["payload"]["title"]
        body = job["payload"]["body"]
        if not isinstance(title, str) or not title or not isinstance(body, str):
            raise ValueError("issue title and body required")
        issue = self.client.get_or_create_issue(job["idempotency_key"], title, body)
        pull = self.client.find_pull_request(issue)
        if pull is None:
            return result(job, "queued", output={"issue": issue})
        return result(job, "done", output={"issue": issue, "pull_request": pull})
