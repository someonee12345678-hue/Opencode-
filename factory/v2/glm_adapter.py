"""AI adapters: the mock, and the real GLM adapter behind an env seam.

The GLM key is a GitHub secret / environment value. This module reads the
KEY'S NAME from the environment at runtime; it never receives the value from
a caller, never writes it into any file, and never logs it. Until Micah wires
the secret, `make_adapter` falls back to the mock and `glm_status` says so.
"""
from __future__ import annotations

import os

ENV_NAME = "GLM_API_KEY"


class MockAdapter:
    """The practice stand-in: proposes nothing, so no edit is applied."""

    name = "mock"

    def propose_edit(self, goal: str, error_output: str) -> str:
        return ""


class GLMAdapter:
    """The real adapter. Holds the key only in memory, only from the env."""

    name = "glm"

    def __init__(self, post=None, env: dict | None = None):
        env = os.environ if env is None else env
        self._key = env.get(ENV_NAME, "")
        self._post = post  # injectable HTTP call; tests never reach a network

    def wired(self) -> bool:
        return bool(self._key)

    def propose_edit(self, goal: str, error_output: str) -> str:
        if not self.wired():
            return ""
        if self._post is None:
            return ""  # seam built; the live call is wired with the secret
        reply = self._post(self._key, goal, error_output[-2000:])
        return str(reply or "")


def glm_status(env: dict | None = None) -> str:
    env = os.environ if env is None else env
    return "wired" if env.get(ENV_NAME) else "not wired: %s is not set" % ENV_NAME


def make_adapter(env: dict | None = None, post=None):
    """GLM when its secret is in the environment, the mock until then."""
    adapter = GLMAdapter(post=post, env=env)
    return adapter if adapter.wired() else MockAdapter()
