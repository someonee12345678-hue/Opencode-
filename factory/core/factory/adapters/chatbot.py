"""Chatbot service layer shared by the phone bridge and the HTTP API."""

import json
import os
import urllib.request


class ChatbotService:
    def complete(self, prompt: str) -> str:
        raise NotImplementedError


class MockChatbot(ChatbotService):
    """Deterministic offline bot. A prompt containing 'flaky' fails on the
    first attempt and succeeds once a fingerprint note is present (retry).
    """

    def complete(self, prompt: str) -> str:
        plan = (
            "PLAN: 1) read the request 2) write the module "
            "3) prove with checks 4) polish and package"
        )
        if "flaky" in prompt and "fingerprint" not in prompt:
            code = "def solved():\n    raise RuntimeError('boom')\n"
        else:
            code = "def solved():\n    return 42\n"
        return plan + "\n```python\n" + code + "```\n"


class ChatCompletionsChatbot(ChatbotService):
    """Any OpenAI-compatible /chat/completions endpoint. Purely configuration."""

    def __init__(self, base_url: str, model: str, api_key: str):
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._api_key = api_key

    def complete(self, prompt: str) -> str:
        payload = json.dumps({
            "model": self._model,
            "messages": [{"role": "user", "content": prompt}],
        }).encode("utf-8")
        request = urllib.request.Request(
            self._base_url + "/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self._api_key,
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            data = json.loads(response.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]


def chatbot_from_config(config: dict) -> ChatbotService:
    chat = config.get("chatbot", {})
    if chat.get("adapter") == "chat_completions":
        key = os.environ.get(chat.get("api_key_env", ""), "")
        return ChatCompletionsChatbot(
            chat["base_url"],
            chat["model"],
            key,
        )
    return MockChatbot()
