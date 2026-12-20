"""OpenAI-compatible chat completions adapter."""

import json
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.parse import urlsplit

from panel.adapters.base import Adapter, result


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def post_json(url, body, headers, timeout):
    request = Request(url, data=json.dumps(body).encode("utf-8"),
                      headers=headers, method="POST")
    with build_opener(_NoRedirect()).open(request, timeout=timeout) as response:
        return json.load(response)


class OpenAIHTTPAdapter(Adapter):
    def __init__(self, lane, ledger, *, base_url, model, api_key=None,
                 timeout=30, post=post_json):
        super().__init__(lane, ledger)
        url = urlsplit(base_url)
        if (not url.hostname or url.username is not None or url.password is not None
                or url.query or url.fragment or not (
                    url.scheme == "https" or (url.scheme == "http" and url.hostname == "localhost")
                )):
            raise ValueError("use HTTPS or localhost HTTP for the endpoint")
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        self.post = post

    def _run(self, job):
        if job["payload_ref"] is not None:
            raise ValueError("references must be resolved by the caller")
        messages = job["payload"]["messages"]
        if not isinstance(messages, list) or not messages:
            raise ValueError("messages required")
        headers = {"Content-Type": "application/json",
                   "Idempotency-Key": job["idempotency_key"]}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        response = self.post(self.url, {"model": self.model, "messages": messages},
                             headers, self.timeout)
        content = response["choices"][0]["message"]["content"]
        model = response["model"]
        if not isinstance(content, str) or not isinstance(model, str) or not model:
            raise ValueError("invalid completion")
        usage = response.get("usage") or {}
        if not isinstance(usage, dict):
            raise ValueError("invalid usage")
        return result(job, "done", output={"content": content}, model=model, usage=usage)
