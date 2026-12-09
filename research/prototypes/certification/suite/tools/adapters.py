"""Provider-agnostic adapter layer for the certification suite.

Nothing here is tied to one company's API. A provider is a ladder of tiers,
each tier naming a model, its price and whether its data terms are confirmed.
The suite drives any provider through the same three calls:

* ``describe()`` - who and what am I.
* ``run_step(step, item_id, payload)`` - do this pipeline step for this item.
* ``certified_tiers(step)`` - which tiers are certified for this step.

The fixture adapter replays recorded outputs from a JSON file, so the tests
never make a model call.

Prices are input USD per million tokens, from
research/tools/CASELAW_COST_2026-12.md (date checked 2026-12-06).
"""

import json
import os

# Cheapest tier first. A ladder is per provider; a step's certified minimum is
# the first tier in the ladder that passes that step's bar.
LADDERS = {
    "anthropic": [
        {
            "model": "claude-haiku-5.5",
            "tier": "cheap",
            "price": 0.10,
            "output_price": 0.50,
            "data_terms_confirmed": True,
        },
        {
            "model": "claude-sonnet-5.5",
            "tier": "mid",
            "price": 2.00,
            "output_price": 10.00,
            "data_terms_confirmed": True,
        },
        {
            "model": "claude-opus-5.5",
            "tier": "top",
            "price": 4.00,
            "output_price": 20.00,
            "data_terms_confirmed": True,
        },
    ],
    "openai": [
        {
            "model": "gpt-6-luna",
            "tier": "cheap",
            "price": 0.10,
            "output_price": 0.50,
            "data_terms_confirmed": True,
        },
        {
            "model": "gpt-6.1-terra",
            "tier": "mid",
            "price": 1.00,
            "output_price": 5.00,
            "data_terms_confirmed": True,
        },
        {
            "model": "gpt-6.2-sol",
            "tier": "mid-plus",
            "price": 2.00,
            "output_price": 10.00,
            "data_terms_confirmed": True,
        },
        {
            "model": "gpt-6.2-astra",
            "tier": "top",
            "price": 8.00,
            "output_price": 40.00,
            "data_terms_confirmed": True,
        },
    ],
    "google": [
        {
            "model": "gemini-3.5-flash-lite",
            "tier": "cheap",
            "price": 0.30,
            "output_price": 2.50,
            "data_terms_confirmed": True,
        },
        {
            "model": "gemini-3.8-flash",
            "tier": "mid",
            "price": 0.75,
            "output_price": 3.75,
            "data_terms_confirmed": True,
        },
        {
            "model": "gemini-4-carbon",
            "tier": "top",
            "price": 4.00,
            "output_price": 20.00,
            "data_terms_confirmed": True,
        },
    ],
    "deepseek": [
        {
            "model": "deepseek-flash",
            "tier": "cheap",
            "price": 0.15,
            "output_price": 0.60,
            "data_terms_confirmed": False,
        },
        {
            "model": "deepseek-v4-pro",
            "tier": "top",
            "price": 0.66,
            "output_price": 1.98,
            "data_terms_confirmed": False,
        },
    ],
}

# A provider whose data terms are not confirmed in writing may be used for
# made-up text and for certification runs, but not for real family-law text.
CONFIRMED_DATA_TERMS = {
    "anthropic": True,
    "openai": True,
    "google": True,
    "deepseek": False,
}


def ladder_for(provider):
    """Return the tier ladder for a provider, cheapest first."""
    return [dict(entry) for entry in LADDERS.get(provider, [])]


def data_terms_ok(provider):
    """Return True when a provider's data terms are confirmed in writing."""
    return bool(CONFIRMED_DATA_TERMS.get(provider, False))


COMPANY_ALIASES = {
    "anthropic": "anthropic",
    "claude": "anthropic",
    "openai": "openai",
    "gpt": "openai",
    "google": "google",
    "gemini": "google",
    "deepseek": "deepseek",
}


def _company_root(name):
    """Return the company part of a provider or model name."""
    text = str(name or "").strip().lower()
    for separator in ("-", "_", " ", "/"):
        text = text.split(separator)[0]
    return COMPANY_ALIASES.get(text, text)


def check_critic_independence(answer_company, critic_company):
    """Refuse a critic that comes from the same company as the answer model.

    Raises ValueError. A critic from the same company shares the same blind
    spots, so it cannot be the gate on that company's own answer.
    """
    if _company_root(answer_company) == _company_root(critic_company):
        raise ValueError(
            "the critic must come from a different company than the model that "
            "wrote the answer (answer: %s, critic: %s)"
            % (answer_company, critic_company)
        )
    return True


class FixtureAdapter:
    """An adapter that replays recorded outputs from a JSON file.

    The file looks like::

        {
          "provider": "made-up-provider",
          "model": "made-up-model",
          "prompt_version": "v0",
          "steps": {
            "1": {"items": [{"id": "s1-01", "output": {...}}]}
          }
        }
    """

    def __init__(self, path):
        self.path = str(path)
        with open(self.path, "r", encoding="utf-8") as handle:
            self.record = json.load(handle)

    def describe(self):
        """Return the provider, model and prompt version this adapter stands for."""
        return {
            "provider": self.record.get("provider"),
            "model": self.record.get("model"),
            "prompt_version": self.record.get("prompt_version"),
        }

    def run_step(self, step, item_id, payload=None):
        """Return the recorded output for one item of one step."""
        steps = self.record.get("steps") or {}
        step_record = steps.get(str(step)) or {}
        items = step_record.get("items") or []
        for item in items:
            if item.get("id") == item_id:
                result = {
                    "id": item_id,
                    "step": step,
                    "output": item.get("output"),
                    "latency_ms": item.get("latency_ms"),
                    "repeat_outputs": item.get("repeat_outputs") or [],
                    "model": item.get("model") or self.record.get("model"),
                    "provider": item.get("provider") or self.record.get("provider"),
                    "prompt_version": item.get("prompt_version")
                    or self.record.get("prompt_version"),
                }
                if item.get("error_code"):
                    result["error_code"] = item["error_code"]
                return result
        raise KeyError("no recorded output for step %s item %s" % (step, item_id))

    def certified_tiers(self, step, certifications=None):
        """Return the tiers certified for a step, cheapest first."""
        certified = certifications or self.record.get("certified") or {}
        chosen = certified.get(str(step)) or []
        entries = []
        for entry in chosen:
            entries.append(
                {
                    "provider": self.record.get("provider"),
                    "model": entry.get("model") or self.record.get("model"),
                    "tier": entry.get("tier"),
                    "price": entry.get("price"),
                    "passed": True,
                }
            )
        return entries


def adapter_from_env():
    """Return the adapter named by the environment, or None.

    ``UCLRCDE_ADAPTER`` names a provider key in LADDERS. No key is read here
    and no key is ever written to a file; a real adapter reads its own key
    from its own environment variable.
    """
    provider = os.environ.get("UCLRCDE_ADAPTER")
    if not provider:
        return None
    if provider not in LADDERS:
        raise KeyError("unknown provider: %s" % provider)
    return provider
