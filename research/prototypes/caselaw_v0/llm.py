"""Call the free model lanes.

Both NVIDIA NIM and Groq speak the OpenAI chat-completions shape, so one
client serves both. The key is read from the environment at call time and
never stored on the object, printed or written to a file.

The escalation ladder is: retry the cheap model, try the better model on
the same provider, try the other provider, then stop with `UC-M1`.
"""

import json
import os
import re
import time
import urllib.error
import urllib.request

from errors import PipelineError
from models import (candidates_from_environment, ladder, provider_by_name,
                    validate_candidates)

# The most an empty-answer retry may ask for (see LLMClient.call).
MAX_TOKEN_BUDGET = 8000
RETRY_BACKOFF = (5, 15)
RATE_LIMIT_BACKOFF = (30, 60)

_ANALYSIS_BLOCK = re.compile(r"<(analysis|think|thinking)>.*?</\1>", re.DOTALL | re.IGNORECASE)
_CODE_FENCE = re.compile(r"^```[A-Za-z0-9_+.-]*\s*\n?(.*?)\n?```$", re.DOTALL)


class ModelResult:
    """What one model call returned, and what it cost."""

    def __init__(self, provider, model, tier, content, tokens_in, tokens_out,
                 seconds):
        self.provider = provider
        self.model = model
        self.tier = tier
        self.content = content
        self.tokens_in = tokens_in
        self.tokens_out = tokens_out
        self.seconds = seconds

    def label(self):
        return f"{self.provider}/{self.model} ({self.tier})"


def clean_content(text):
    """Drop reasoning blocks and code fences from a model answer."""
    if not text:
        return ""
    cleaned = _ANALYSIS_BLOCK.sub("", text)
    fenced = _CODE_FENCE.match(cleaned.strip())
    if fenced:
        cleaned = fenced.group(1)
    return cleaned.strip()


def is_json_object(text):
    """True when `parse_json_object` would accept this answer."""
    try:
        parse_json_object(text)
    except PipelineError:
        return False
    return True


def parse_json_object(text):
    """Read a JSON object out of a model answer, or fail with `UC-P1`."""
    cleaned = clean_content(text)
    if not cleaned:
        raise PipelineError("UC-P1", "the model returned nothing")
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        data = None
    if not isinstance(data, dict):
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end <= start:
            raise PipelineError("UC-P1", "the model answer was not a JSON object")
        try:
            data = json.loads(cleaned[start:end + 1])
        except json.JSONDecodeError:
            raise PipelineError("UC-P1", "the model answer was not a JSON object")
    if not isinstance(data, dict):
        raise PipelineError("UC-P1", "the model answer was not a JSON object")
    return data


class LLMClient:
    """One client for the free lanes, with the escalation ladder inside."""

    def __init__(self, opener=None, timeout=120, sleep=None, key_lookup=None,
                 clock=None, time_budget=None, candidates=None):
        self.opener = opener or urllib.request.urlopen
        self.timeout = timeout
        self.sleep = sleep or time.sleep
        self.key_lookup = key_lookup or (lambda env: os.environ.get(env, ""))
        self.clock = clock or time.monotonic
        # None means "read CASELAW_CANDIDATE_MODELS at call time"; tests can
        # pass a map instead of touching the real environment.
        self.candidates = (validate_candidates(candidates)
                           if candidates is not None else None)
        # Candidates skipped this run, as (step, provider, model, why).
        self.skipped = []
        self._listed = {}
        self._skipped_seen = set()
        # Third live run (#285, 9 Dec) hit the workflow's 20-minute limit and was
        # cancelled with no report. With a time budget (seconds; from
        # CASELAW_TIME_BUDGET_SECONDS when not given) the engine stops itself with
        # UC-T1 first, so a report with the Steps table is always posted.
        if time_budget is None:
            try:
                time_budget = float(os.environ.get("CASELAW_TIME_BUDGET_SECONDS") or 0)
            except ValueError:
                time_budget = 0
        self.deadline = self.clock() + time_budget if time_budget else None
        self.prompts = []
        # Answers the ladder turned down: (step, provider, model, why, first 160 characters).
        self.rejected = []

    def _key(self, env):
        return self.key_lookup(env) or ""

    def _body(self, model, prompt, max_tokens, temperature):
        body = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
        }
        if "gpt-oss" in model:
            body["max_completion_tokens"] = max_tokens
        else:
            body["max_tokens"] = max_tokens
            if temperature is not None:
                body["temperature"] = temperature
        return json.dumps(body).encode("utf-8")

    def _once(self, provider, model, prompt, max_tokens, temperature):
        """Send one request. Returns (payload, transient, status)."""
        url = provider.base_url.rstrip("/") + "/chat/completions"
        request = urllib.request.Request(
            url,
            data=self._body(model, prompt, max_tokens, temperature),
            headers={
                "Authorization": "Bearer " + self._key(provider.key_env),
                "Content-Type": "application/json",
                "User-Agent": "UCLRCDE-caselaw-v0/0.1",
            },
            method="POST",
        )
        try:
            with self.opener(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8")
            return json.loads(body), False, 200
        except urllib.error.HTTPError as exc:
            transient = exc.code == 429 or exc.code >= 500
            return None, transient, exc.code
        except (urllib.error.URLError, TimeoutError, OSError):
            return None, True, 0
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None, True, 0

    def _listed_on_models(self, provider, model):
        """Check GET /v1/models once per run, without ever crashing it."""
        key = (provider.name, model)
        if key in self._listed:
            return self._listed[key]
        url = provider.base_url.rstrip("/") + "/models"
        request = urllib.request.Request(
            url,
            headers={
                "Authorization": "Bearer " + self._key(provider.key_env),
                "User-Agent": "UCLRCDE-caselaw-v0/0.1",
            },
            method="GET",
        )
        try:
            with self.opener(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8")
            payload = json.loads(body)
            data = payload.get("data") if isinstance(payload, dict) else []
            listed = isinstance(data, list) and any(
                isinstance(item, dict) and str(item.get("id")) == model
                for item in data)
            reason = "" if listed else "not listed on /v1/models"
        except urllib.error.HTTPError as exc:
            listed = False
            reason = f"not listed on /v1/models (HTTP {exc.code})"
        except Exception:  # a failed check must never stop the run
            listed = False
            reason = "could not check /v1/models"
        self._listed[key] = (listed, reason)
        return listed, reason

    def _note_skip(self, step, provider, model, reason):
        key = (step, provider, model)
        if key in self._skipped_seen:
            return
        self._skipped_seen.add(key)
        self.skipped.append((step, provider, model, reason))

    def call(self, step, prompt, provider_order=("nvidia", "groq"),
             max_retries=2, max_tokens=2000, temperature=0, accept=None):
        """Run the ladder until one rung gives an answer the step can use.

        `accept(content)` says whether an answer is usable (for most steps: a JSON
        object). An empty or unusable answer is a failed try, like a timeout.
        """
        self.prompts.append(prompt)
        candidates = (self.candidates if self.candidates is not None
                      else candidates_from_environment())
        candidates = validate_candidates(candidates)
        active = dict(candidates)
        if "nvidia" in provider_order and step in active:
            provider = provider_by_name("nvidia")
            if self._key(provider.key_env):
                listed, reason = self._listed_on_models(
                    provider, active[step])
                if not listed:
                    self._note_skip(
                        step, "nvidia", active[step],
                        reason + "; fell back to the normal rung")
                    active.pop(step)
        attempts = ladder(step, provider_order, active)
        for attempt in attempts:
            provider = provider_by_name(attempt.provider)
            if not self._key(provider.key_env):
                continue
            budget = max_tokens
            bad_answers = 0
            for retry in range(max_retries + 1):
                if self.deadline is not None and self.clock() >= self.deadline:
                    raise PipelineError(
                        "UC-T1", f"the time budget ran out before step {step}")
                started = self.clock()
                payload, transient, status = self._once(
                    provider, attempt.model, prompt, budget, temperature)
                seconds = self.clock() - started
                if payload is not None:
                    result = self._result(attempt, payload, seconds)
                    if result.content and (accept is None or accept(result.content)):
                        return result
                    # Second live run (#285, 9 Dec): "UC-P1: the model answer was not a
                    # JSON object" stopped the whole run. An unusable answer now falls
                    # through like an empty one; a cut-off JSON gets the bigger budget.
                    self.rejected.append((step, attempt.provider, attempt.model,
                                          "not usable" if result.content else "empty",
                                          " ".join(result.content.split())[:160]))
                    # An empty answer counts as a failed rung (9 Dec 2026, Opencode- #285: the
                    # first live run stopped with "UC-P1: the model returned nothing"). A
                    # reasoning model can spend its whole budget thinking, so ask once more
                    # with double the budget, then move on to the next rung.
                    # At most two answers per rung: a slow rung (NVIDIA, 1-4 min a call)
                    # must not eat the run's time on a third.
                    bad_answers += 1
                    if bad_answers >= 2:
                        break
                    budget = min(budget * 2, MAX_TOKEN_BUDGET)
                    continue
                if not transient:
                    break
                if retry < max_retries:
                    backoff = (RATE_LIMIT_BACKOFF if status == 429
                               else RETRY_BACKOFF)
                    self.sleep(backoff[min(retry, len(backoff) - 1)])
        last = [r for r in self.rejected if r[0] == step]
        detail = ""
        if last:
            _, provider, model, why, excerpt = last[-1]
            detail = (f"; the last answer, from {provider}/{model}, was {why}"
                      + (f": {excerpt!r}" if excerpt else ""))
        raise PipelineError("UC-M1", f"no free model answered step {step}{detail}")

    def _result(self, attempt, payload, seconds):
        choices = payload.get("choices") or []
        message = {}
        if choices and isinstance(choices[0], dict):
            message = choices[0].get("message") or {}
        content = clean_content(message.get("content") or "")
        usage = payload.get("usage") or {}
        return ModelResult(
            attempt.provider,
            attempt.model,
            attempt.tier,
            content,
            int(usage.get("prompt_tokens") or 0),
            int(usage.get("completion_tokens") or 0),
            seconds,
        )
