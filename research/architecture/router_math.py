"""Offline routing, budget, reliability and context-degradation formulas.

No network access and no model calls. The thresholds in MODEL_THRESHOLDS are
made-up starting values and must be calibrated per model and per task.
"""

MODEL_THRESHOLDS = {
    "small": {
        "advertised_tokens": 128_000,
        "effective_tokens": 64_000,
        "compact_tokens": 32_000,
        "split_tokens": 48_000,
        "fresh_tokens": 56_000,
        "compact_turns": 12,
        "split_turns": 24,
        "fresh_turns": 40,
    },
    "mid": {
        "advertised_tokens": 256_000,
        "effective_tokens": 128_000,
        "compact_tokens": 64_000,
        "split_tokens": 96_000,
        "fresh_tokens": 115_000,
        "compact_turns": 18,
        "split_turns": 36,
        "fresh_turns": 60,
    },
    "large": {
        "advertised_tokens": 1_000_000,
        "effective_tokens": 400_000,
        "compact_tokens": 200_000,
        "split_tokens": 300_000,
        "fresh_tokens": 360_000,
        "compact_turns": 24,
        "split_turns": 48,
        "fresh_turns": 80,
    },
}


def _as_list(values, name):
    values = list(values)
    if not values:
        raise ValueError(name + " must not be empty")
    return values


def expected_cascade(costs, qualities, reach_probs):
    """Return expected cost, expected quality and stop probabilities.

    costs[k] and qualities[k] are the cost and quality of tier k.
    reach_probs[k] is P(tier k is invoked); it must be non-increasing.
    Expected cost is sum(P(reach k) * cost_k).
    Expected quality is sum((P(reach k) - P(reach k+1)) * quality_k).
    """
    costs = _as_list(costs, "costs")
    qualities = _as_list(qualities, "qualities")
    reach_probs = _as_list(reach_probs, "reach_probs")

    if not (len(costs) == len(qualities) == len(reach_probs)):
        raise ValueError("costs, qualities and reach_probs must have equal length")

    for cost in costs:
        if cost < 0:
            raise ValueError("costs must be non-negative")
    for quality in qualities:
        if quality < 0:
            raise ValueError("qualities must be non-negative")
    previous = 1.0
    for prob in reach_probs:
        if prob < 0 or prob > 1:
            raise ValueError("reach_probs must be between 0 and 1")
        if prob > previous:
            raise ValueError("reach_probs must be non-increasing")
        previous = prob

    stop_probs = []
    for index, prob in enumerate(reach_probs):
        next_prob = reach_probs[index + 1] if index + 1 < len(reach_probs) else 0.0
        stop_probs.append(prob - next_prob)

    expected_cost = sum(prob * cost for prob, cost in zip(reach_probs, costs))
    expected_quality = sum(
        stop * quality for stop, quality in zip(stop_probs, qualities)
    )

    return {
        "expected_cost": expected_cost,
        "expected_quality": expected_quality,
        "stop_probs": stop_probs,
    }


def reach_from_pass(pass_probs):
    """Turn per-tier pass probabilities into tier-reach probabilities."""
    pass_probs = _as_list(pass_probs, "pass_probs")
    for prob in pass_probs:
        if prob < 0 or prob > 1:
            raise ValueError("pass_probs must be between 0 and 1")

    reach = []
    reach_prob = 1.0
    for prob in pass_probs:
        reach.append(reach_prob)
        reach_prob *= 1.0 - prob
    return reach


def budget_left(profile, used_tokens, used_requests):
    """Return the tokens and requests left for a profile, clamped at zero."""
    if "structured_usage" in profile:
        entries = profile["structured_usage"]
        if not isinstance(entries, list) or not entries:
            raise ValueError("structured usage must not be empty")
        left = {"tokens": None, "requests": None, "messages": None}
        exhausted = False
        for entry in entries:
            kind = entry["kind"]
            if (kind not in left or type(entry["limit"]) is not int or entry["limit"] < 0
                    or type(entry.get("blocked", False)) is not bool):
                raise ValueError("invalid structured usage")
            if entry["used"] is None and entry.get("blocked", False):
                exhausted = True
                continue
            if type(entry["used"]) is not int or entry["used"] < 0:
                raise ValueError("invalid structured usage")
            remaining = max(0, entry["limit"] - entry["used"])
            left[kind] = remaining if left[kind] is None else min(left[kind], remaining)
            exhausted = exhausted or remaining == 0 or entry.get("blocked", False)
        return {"tokens_left": left["tokens"], "requests_left": left["requests"],
                "messages_left": left["messages"], "exhausted": exhausted}
    for key in ("daily_token_budget", "daily_request_budget"):
        if key not in profile:
            raise ValueError("profile is missing " + key)
        if profile[key] < 0:
            raise ValueError(key + " must be non-negative")
    if used_tokens < 0 or used_requests < 0:
        raise ValueError("usage must be non-negative")

    tokens_left = max(0, profile["daily_token_budget"] - used_tokens)
    requests_left = max(0, profile["daily_request_budget"] - used_requests)

    return {
        "tokens_left": tokens_left,
        "requests_left": requests_left,
        "exhausted": tokens_left <= 0 or requests_left <= 0,
    }


def step_reliability(p, n):
    """Return p**n for n independent dependent steps."""
    if p < 0 or p > 1:
        raise ValueError("p must be between 0 and 1")
    if not isinstance(n, int) or isinstance(n, bool):
        raise ValueError("n must be an integer")
    if n < 0:
        raise ValueError("n must be non-negative")
    return p ** n


def context_action(context_tokens, turns, model="mid"):
    """Recommend ok, compact, split or fresh from context and turn counts."""
    if model not in MODEL_THRESHOLDS:
        raise ValueError("unknown model profile: " + str(model))
    if context_tokens < 0 or turns < 0:
        raise ValueError("context_tokens and turns must be non-negative")

    limits = MODEL_THRESHOLDS[model]

    if context_tokens >= limits["fresh_tokens"] or turns >= limits["fresh_turns"]:
        return "fresh"
    if context_tokens >= limits["split_tokens"] or turns >= limits["split_turns"]:
        return "split"
    if context_tokens >= limits["compact_tokens"] or turns >= limits["compact_turns"]:
        return "compact"
    return "ok"
