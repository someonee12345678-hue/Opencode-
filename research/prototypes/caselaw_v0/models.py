"""The free model lanes and the ladder used when one of them fails.

Only two lanes are used: NVIDIA NIM and Groq. Both speak the OpenAI chat
completions shape, so one client serves both. Keys are read from the
environment at call time and never written to a file or printed.

Each step names a cheap model and a better model on each provider. The
ladder is: retry the cheap model, try the better model on the same
provider, try the other provider, then stop with an error code.
"""

import os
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

# DeepSeek models hosted for free on NVIDIA Build (build.nvidia.com, checked
# 9 Dec 2026). They are candidates to measure, not defaults: a run uses one
# only when CASELAW_CANDIDATE_MODELS names it for a step.
CANDIDATE_ENV = "CASELAW_CANDIDATE_MODELS"
CANDIDATE_MODELS = (
    "deepseek-ai/deepseek-v4.1-flash",
    "deepseek-ai/deepseek-v4-pro-0813",
    "deepseek-ai/deepseek-v3.2",
)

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


def validate_candidates(candidates):
    """Refuse a candidate map that names an unknown step or model."""
    clean = {}
    for step, model in (candidates or {}).items():
        if step not in MODEL_STEPS:
            raise PipelineError(
                "UC-M1", f"unknown step {step} in {CANDIDATE_ENV}")
        if model not in CANDIDATE_MODELS:
            raise PipelineError(
                "UC-M1",
                f"unknown candidate model {model}; expected one of "
                + ", ".join(CANDIDATE_MODELS))
        clean[step] = model
    return clean


def parse_candidates(spec):
    """Read `step=model,step=model` from CASELAW_CANDIDATE_MODELS."""
    candidates = {}
    for entry in (spec or "").split(","):
        entry = entry.strip()
        if not entry:
            continue
        if "=" not in entry:
            raise PipelineError(
                "UC-M1",
                f"candidate models are step=model pairs, got {entry!r}")
        step, model = (part.strip() for part in entry.split("=", 1))
        candidates[step] = model
    return validate_candidates(candidates)


def candidates_from_environment():
    """The candidate map for this run, from CASELAW_CANDIDATE_MODELS."""
    return parse_candidates(os.environ.get(CANDIDATE_ENV, ""))


def ladder(step, provider_order=("nvidia", "groq"), candidates=None):
    """The rungs to try for one step: cheap, better, other provider, stop.

    A candidate replaces the better model on the NVIDIA rung for the steps
    it names. Passing `candidates` explicitly keeps tests off the real
    environment; when it is None the environment variable is used.
    """
    if step not in STEP_MODELS:
        raise PipelineError("UC-M1", f"unknown step {step}")
    if candidates is None:
        candidates = candidates_from_environment()
    candidates = validate_candidates(candidates)
    attempts = []
    for name in provider_order:
        cheap, better = STEP_MODELS[step].get(name, (None, None))
        if not cheap:
            continue
        if name == "nvidia" and step in candidates:
            better = candidates[step]
        attempts.append(Attempt(name, cheap, "cheap"))
        attempts.append(Attempt(name, better, "better"))
    return attempts


def other_provider(name):
    """The lane that is not `name`."""
    for provider in PROVIDERS:
        if provider.name != name:
            return provider.name
    raise PipelineError("UC-M1", f"no other provider for {name}")
