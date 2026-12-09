"""The escalation policy.

The order is fixed:

1. Retry the same model, but only for a transient error. A quote that is not
   verbatim stays not verbatim; retrying it changes nothing and costs money.
2. Move to the next certified tier of the same provider.
3. Move to another certified provider at the same tier.
4. Fail safe: return only the parts the engine verified, clearly marked as
   unverified.

Every escalation is logged: the error code, the action, the model it was
raised against, and the reason.
"""

import errors

RETRY = "retry"
ESCALATE_TIER = "escalate_tier"
OTHER_PROVIDER = "other_provider"
FAIL_SAFE = "fail_safe"
SERVED = "served"

ACTIONS = (RETRY, ESCALATE_TIER, OTHER_PROVIDER, FAIL_SAFE, SERVED)


def decide(error_code, retry_budget=0, tier_position=0, tiers_above=1,
           other_provider_available=False):
    """Return the next action for one error code."""
    if error_code not in errors.ERROR_CODES:
        raise KeyError(error_code)
    transient = errors.is_transient(error_code)
    if transient and retry_budget > 0:
        return {
            "action": RETRY,
            "next": RETRY,
            "error_code": error_code,
            "same_model_allowed": True,
            "keep_verified_only": False,
            "mark_unverified": False,
            "recertification_flagged": False,
            "why": (
                "%s is transient, so the same model is retried before any "
                "money moves to a better model" % error_code
            ),
        }
    if tiers_above > 0:
        return {
            "action": ESCALATE_TIER,
            "next": ESCALATE_TIER,
            "error_code": error_code,
            "same_model_allowed": False,
            "keep_verified_only": False,
            "mark_unverified": False,
            "recertification_flagged": error_code == "UC-D1",
            "why": (
                "%s will not clear on a retry, so the next certified tier of "
                "the same provider is tried" % error_code
            ),
        }
    if other_provider_available:
        return {
            "action": OTHER_PROVIDER,
            "next": OTHER_PROVIDER,
            "error_code": error_code,
            "same_model_allowed": False,
            "keep_verified_only": False,
            "mark_unverified": False,
            "recertification_flagged": error_code == "UC-D1",
            "why": (
                "no higher tier is certified for this step, so another "
                "certified provider at the same tier is tried"
            ),
        }
    return {
        "action": FAIL_SAFE,
        "next": FAIL_SAFE,
        "error_code": error_code,
        "same_model_allowed": False,
        "keep_verified_only": True,
        "mark_unverified": True,
        "recertification_flagged": error_code == "UC-D1",
        "why": (
            "nothing is left to try, so the engine returns only the parts it "
            "verified and marks them as unverified"
        ),
    }


def record(log, error_code, action, model, reason):
    """Append one escalation entry to the log."""
    entry = {
        "sequence": len(log) + 1,
        "error_code": error_code,
        "action": action,
        "model": model,
        "reason": reason,
    }
    log.append(entry)
    return entry


def run(attempts, retry_budget=0):
    """Walk the escalation policy over a list of attempts.

    Each attempt is ``{"model": str, "error": code or None}``. The result
    says what the engine did and logs every escalation.
    """
    log = []
    budget = int(retry_budget)
    tier_position = 0
    tiers_above = 1
    other_provider_available = True
    final_action = FAIL_SAFE
    for attempt in attempts or ():
        code = attempt.get("error")
        if code is None:
            final_action = SERVED
            break
        if errors.is_transient(code) and budget > 0:
            decision = decide(
                code,
                retry_budget=budget,
                tier_position=tier_position,
                tiers_above=tiers_above,
                other_provider_available=other_provider_available,
            )
            budget -= 1
        else:
            decision = decide(
                code,
                retry_budget=0,
                tier_position=tier_position,
                tiers_above=tiers_above,
                other_provider_available=other_provider_available,
            )
            if decision["action"] == ESCALATE_TIER:
                tier_position += 1
                tiers_above = max(0, tiers_above - 1)
            elif decision["action"] == OTHER_PROVIDER:
                other_provider_available = False
                tiers_above = 0
        record(log, code, decision["action"], attempt.get("model"), decision["why"])
        final_action = decision["action"]
    else:
        final_action = FAIL_SAFE
    return {
        "log": log,
        "final_action": final_action,
        "fail_safe": final_action == FAIL_SAFE,
        "served": final_action == SERVED,
    }
