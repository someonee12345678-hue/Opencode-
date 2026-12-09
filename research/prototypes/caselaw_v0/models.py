"""The free model lanes and the ladder used when one of them fails.

Only two lanes are used: NVIDIA NIM and Groq. Both speak the OpenAI chat
completions shape, so one client serves both. Keys are read from the
environment at call time and never written to a file or printed.

Each step names a cheap model and a better model on each provider. The
ladder is: retry the cheap model, try the better model on the same
provider, try the other provider, then stop with an error code.
"""

from dataclasses import dataclass

from errors import PipelineError


@dataclass(frozen=True)
class Provider:
    name: str
    key_env: str
    base_url: str


@dataclass(frozen=True)
class Attempt:
    provider: str
    model: str
    tier: str


NVIDIA = Provider("nvidia", "NVIDIA_API_KEY", "https://integrate.api.nvidia.com/v1")
GROQ = Provider("groq", "GROQ_API_KEY", "https://api.groq.com/openai/v1")
PROVIDERS = (NVIDIA, GROQ)

MODEL_STEPS = ("understand", "queries", "keep", "read", "answer", "critic")

# step -> provider -> (cheap model, better model)
# NVIDIA model names checked against the live catalogue on 2026-12-08;
# `openai/gpt-oss-120b` answers 410 Gone there, so it is not used.
STEP_MODELS = {
    "understand": {
        "nvidia": ("minimaxai/minimax-m3.1-flash", "nvidia/nemotron-3-ultra-550b-a55b"),
        "groq": ("openai/gpt-oss-20b", "openai/gpt-oss-120b"),
    },
    "queries": {
        "nvidia": ("minimaxai/minimax-m3.1-flash", "nvidia/nemotron-3-ultra-550b-a55b"),
        "groq": ("openai/gpt-oss-20b", "openai/gpt-oss-120b"),
    },
    "keep": {
        "nvidia": ("minimaxai/minimax-m3.1-flash", "nvidia/nemotron-3-ultra-550b-a55b"),
        "groq": ("openai/gpt-oss-20b", "openai/gpt-oss-120b"),
    },
    "read": {
        "nvidia": ("minimaxai/minimax-m3.1-flash", "nvidia/nemotron-3-ultra-550b-a55b"),
        "groq": ("openai/gpt-oss-20b", "openai/gpt-oss-120b"),
    },
    "answer": {
        "nvidia": ("minimaxai/minimax-m3.1-flash", "nvidia/nemotron-3-ultra-550b-a55b"),
        "groq": ("openai/gpt-oss-20b", "openai/gpt-oss-120b"),
    },
    "critic": {
        "nvidia": ("minimaxai/minimax-m3.1-flash", "nvidia/nemotron-3-ultra-550b-a55b"),
        "groq": ("openai/gpt-oss-20b", "openai/gpt-oss-120b"),
    },
}


def steps():
    """The model-backed steps, in pipeline order."""
    return list(MODEL_STEPS)


def provider_by_name(name):
    for provider in PROVIDERS:
        if provider.name == name:
            return provider
    raise PipelineError("UC-M1", f"unknown provider {name}")


def ladder(step, provider_order=("nvidia", "groq")):
    """The rungs to try for one step: cheap, better, other provider, stop."""
    if step not in STEP_MODELS:
        raise PipelineError("UC-M1", f"unknown step {step}")
    attempts = []
    for name in provider_order:
        cheap, better = STEP_MODELS[step].get(name, (None, None))
        if not cheap:
            continue
        attempts.append(Attempt(name, cheap, "cheap"))
        attempts.append(Attempt(name, better, "better"))
    return attempts


def other_provider(name):
    """The lane that is not `name`."""
    for provider in PROVIDERS:
        if provider.name != name:
            return provider.name
    raise PipelineError("UC-M1", f"no other provider for {name}")
