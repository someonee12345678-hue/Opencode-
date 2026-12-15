#!/usr/bin/env python3
"""Optional OpenAI-compatible client for a free lane or a phone-local model.

The prototype never needs it. The no-AI fallback always works. No key is
written to a file or printed. Use an environment variable for the key, or pass
an empty key environment name for a local model that needs no key.
"""

import json
import os
import urllib.request


class OpenAICompatibleClient:
    def __init__(self, base_url, model, api_key_env="OPENCODE_API_KEY",
                 opener=None, timeout=60):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key_env = api_key_env
        self.opener = opener or urllib.request.urlopen
        self.timeout = timeout

    def _key(self):
        if not self.api_key_env:
            return ""
        key = os.environ.get(self.api_key_env, "")
        if not key:
            raise RuntimeError(
                f"{self.api_key_env} is not set; use the no-AI fallback or set it"
            )
        return key

    def complete(self, prompt):
        key = self._key()
        body = json.dumps({
            "model": self.model,
            "temperature": 0,
            "messages": [{"role": "user", "content": prompt}],
        }).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = "Bearer " + key
        request = urllib.request.Request(
            self.base_url + "/chat/completions",
            data=body,
            headers=headers,
            method="POST",
        )
        with self.opener(request, timeout=self.timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return payload["choices"][0]["message"]["content"]
