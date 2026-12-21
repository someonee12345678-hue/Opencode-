"""Submit public panel jobs to the factory's single queue."""

from panel.adapters.base import Adapter, result


class FactoryAdapter(Adapter):
    def __init__(self, lane, ledger, *, client):
        super().__init__(lane, ledger)
        self.client = client

    def _run(self, job):
        if job["privacy"] != "public" or job["payload_ref"] is not None:
            raise ValueError("factory jobs must be public and inline")

        ticket = self.client.submit(job)
        if ticket is not None and not isinstance(ticket, dict):
            raise ValueError("invalid factory submit ticket")

        finished = self.client.result(job["idempotency_key"])
        if finished is not None and not isinstance(finished, dict):
            raise ValueError("invalid factory result")
        if finished is not None and finished.get("status") == "failed":
            raise ValueError("factory job failed")
        if finished is not None and finished.get("status") not in {"queued", "waiting"}:
            return result(job, "done", output={"result": finished})

        depth = self.client.depth()
        if not isinstance(depth, int) or isinstance(depth, bool) or depth < 0:
            raise ValueError("invalid factory queue depth")
        output = {"depth": depth}
        if ticket is not None:
            output["ticket"] = ticket
        if finished is not None:
            output["result"] = finished
        return result(job, "queued", output=output)
