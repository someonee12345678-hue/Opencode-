"""Pydantic AI behind the factory's adapter layer (B30 part `adapters`).

Our router, controller and adapter layer stay the core; frameworks
plug in behind them, never the other way round. This module wraps
Pydantic AI (https://github.com/pydantic/pydantic-ai) as one more
`ChatbotService`, the same interface every other lane implements.

Licence checked firsthand 2026-12-26: MIT (Copyright Pydantic
Services Inc.), which allows this use. None of its code is vendored;
the framework is imported lazily at call time, so the factory runs
exactly as before wherever pydantic-ai is not installed.

Off by default: `pydantic_ai_from_config` returns None unless the
`framework_adapters.pydantic_ai` config section sets `enabled` to
true, and nothing else in the factory calls this module unless a lane
chooses to.

Modes:
- `test` (the default): Pydantic AI's own offline TestModel — a real
  run through the framework that costs no tokens and needs no key.
- `model`: a model string the owner puts in config (for example
  "openai:gpt-4o-mini"). Credentials stay in the framework's own
  environment variables; none are read or stored here. The factory's
  policy gate still decides what may be published, and this adapter
  is never a DeepSeek-served lane, so the legal gate (nothing legal
  to DeepSeek) is untouched.
"""

from .chatbot import ChatbotService

LICENCE = "MIT"
LICENCE_SOURCE = "https://github.com/pydantic/pydantic-ai/blob/main/LICENSE"


class FrameworkUnavailable(RuntimeError):
    """The framework is not installed in this environment."""


class PydanticAIChatbot(ChatbotService):
    """One Pydantic AI agent behind the shared chatbot interface."""

    def __init__(self, mode="test", model=None):
        if mode not in ("test", "model"):
            raise ValueError("pydantic_ai mode must be 'test' or 'model'")
        if mode == "model" and not model:
            raise ValueError("pydantic_ai model mode needs a model string")
        self._mode = mode
        self._model = model
        self.last_usage = None

    def _build_agent(self):
        try:
            from pydantic_ai import Agent
            from pydantic_ai.models.test import TestModel
        except ImportError as exc:
            raise FrameworkUnavailable(
                "pydantic-ai is not installed in this environment"
            ) from exc
        if self._mode == "test":
            return Agent(TestModel())
        return Agent(self._model)

    def complete(self, prompt: str) -> str:
        agent = self._build_agent()
        result = agent.run_sync(prompt)
        usage = result.usage
        if callable(usage):  # pydantic-ai < 2: usage is a method
            usage = usage()
        self.last_usage = {
            "requests": usage.requests,
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "total_tokens": usage.total_tokens,
        }
        return str(result.output)


def pydantic_ai_from_config(config: dict):
    """Build the adapter from `framework_adapters.pydantic_ai`.

    Returns None when the section is missing or `enabled` is not
    true: the adapter is off by default and stays off until the
    owner turns it on by hand.
    """
    section = config.get("framework_adapters", {}).get("pydantic_ai", {})
    if not section.get("enabled"):
        return None
    return PydanticAIChatbot(
        mode=section.get("mode", "test"),
        model=section.get("model"),
    )
