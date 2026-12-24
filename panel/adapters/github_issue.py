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
        number = pull.get("number") if isinstance(pull, dict) else None
        created_at = pull.get("created_at") if isinstance(pull, dict) else None
        if type(number) is int and number > 0 and isinstance(created_at, str):
            for attempt in range(2):
                try:
                    self.ledger.append(
                        event="pull_request_opened", lane=self.lane, kind=job["kind"],
                        privacy="public", error=None, next_action="recorded",
                        reference=str(number), occurred_at=created_at,
                    )
                    break
                except (OSError, ValueError):
                    if attempt == 1:
                        self.ledger.append(
                            event="stall_alert", lane=self.lane, kind=job["kind"],
                            privacy="public", error="pull_request_record_failed",
                            next_action="reconcile", reference=str(number),
                        )
        return result(job, "done", output={"issue": issue, "pull_request": pull})
