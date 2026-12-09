"""Cost arithmetic, the tier ladder and the certified cost per question.

The blended-cost rule is the one in the issue:

    blended cost = price x (1 + escalation rate x the next tier's cost)

The tier ladder is per step, cheapest first. The suite tests a provider's
tiers from the cheapest up and stops at the first tier that passes that step's
bar. That tier is the step's certified minimum.

Prices used by the report come from research/tools/CASELAW_COST_2026-12.md.
This module does arithmetic only; it never calls a provider.
"""

PROMOTION_MULTIPLE = 1.5


def blended_cost(price, escalation_rate, next_tier_cost):
    """Return the blended cost of a step after escalations."""
    rate = float(escalation_rate)
    if rate < 0 or rate > 1:
        raise ValueError("the escalation rate must be between 0 and 1")
    return float(price) * (1.0 + rate * float(next_tier_cost))


def strict_expected_value(price, escalation_rate, next_tier_cost):
    """Return the strict expected cost of a step after escalations.

    This is ``price + escalation_rate x (next_tier_cost - price)``: the price
    paid on every request plus the extra paid on the escalated fraction. It
    differs from the issue's literal blended index, which mixes a price with a
    cost. Both are reported so a later version can settle which to rank on.
    """
    rate = float(escalation_rate)
    if rate < 0 or rate > 1:
        raise ValueError("the escalation rate must be between 0 and 1")
    base = float(price)
    return base + rate * (float(next_tier_cost) - base)


def certified_minimum(ladder):
    """Return the cheapest tier in a ladder that passed its bar."""
    entries = sorted(
        list(ladder or ()),
        key=lambda entry: float("inf")
        if entry.get("price") is None
        else float(entry.get("price")),
    )
    for entry in entries:
        if entry.get("passed"):
            return {
                "provider": entry.get("provider"),
                "tier": entry.get("tier"),
                "price": entry.get("price"),
            }
    return None


def next_tier_up(ladder, tier):
    """Return the entry above a tier in the ladder, or None."""
    entries = list(ladder or ())
    for index, entry in enumerate(entries):
        if entry.get("tier") == tier:
            if index + 1 < len(entries):
                return entries[index + 1]
            return None
    return None


def cost_per_question(steps):
    """Return the raw cost of one question from the per-step costs."""
    return round(sum(float(step.get("cost") or 0.0) for step in steps or ()), 8)


def cost_report(steps, escalation_rate=0.0):
    """Return raw cost, blended cost and step 5's share of the cost."""
    raw = 0.0
    blended = 0.0
    strict = 0.0
    step5 = 0.0
    for step in steps or ():
        cost = float(step.get("cost") or 0.0)
        raw += cost
        next_cost = step.get("next_tier_cost")
        if next_cost is None:
            blended += cost
            strict += cost
        else:
            blended += blended_cost(cost, escalation_rate, next_cost)
            strict += strict_expected_value(cost, escalation_rate, next_cost)
        if int(step.get("step") or 0) == 5:
            step5 += cost
    return {
        "raw": round(raw, 8),
        "blended": round(blended, 8),
        "strict": round(strict, 8),
        "step5_share": round(step5 / raw, 6) if raw else 0.0,
        "escalation_rate": float(escalation_rate),
    }


def provider_table(rows, escalation_rate=0.0):
    """Return one row per provider from per-step certification rows.

    Each row is ``{"provider", "step", "certified_minimum", "cost"}``.
    """
    table = {}
    for row in rows or ():
        provider = row.get("provider")
        entry = table.setdefault(
            provider,
            {
                "provider": provider,
                "steps": {},
                "cost_per_question": 0.0,
                "blended_cost_per_question": 0.0,
                "strict_cost_per_question": 0.0,
            },
        )
        entry["steps"][str(row.get("step"))] = {
            "certified_minimum": row.get("certified_minimum"),
            "cost": row.get("cost"),
            "next_tier_cost": row.get("next_tier_cost"),
        }
        entry["cost_per_question"] = round(
            entry["cost_per_question"] + float(row.get("cost") or 0.0), 8
        )
    for provider, entry in table.items():
        steps = [
            {
                "step": int(step),
                "cost": value["cost"],
                "next_tier_cost": value.get("next_tier_cost"),
            }
            for step, value in entry["steps"].items()
        ]
        report = cost_report(steps, escalation_rate=escalation_rate)
        entry["blended_cost_per_question"] = report["blended"]
        entry["strict_cost_per_question"] = report["strict"]
    return table


def should_promote_default(current_cost, next_tier_cost, current_blended):
    """Decide whether the default tier should move up a tier.

    Promotion is worth it when the next tier costs little more than the
    blended cost of staying where we are. If the jump is steep, the engine
    stays on the cheap tier and escalates per question instead.
    """
    current = float(current_cost)
    higher = float(next_tier_cost)
    blended = float(current_blended)
    threshold = blended * PROMOTION_MULTIPLE
    promote = higher <= threshold
    if promote:
        why = (
            "the next tier costs %.4f, within %.1fx of the blended cost %.4f, "
            "so moving the default up is cheaper than escalating per question"
            % (higher, PROMOTION_MULTIPLE, blended)
        )
    else:
        why = (
            "the next tier costs %.4f, more than %.1fx the blended cost %.4f, "
            "so the default stays and the engine escalates per question"
            % (higher, PROMOTION_MULTIPLE, blended)
        )
    return {"promote": promote, "why": why, "threshold": threshold}


def rerank_on_price_change(table, new_costs):
    """Re-rank the certified cost table after a price change.

    A price change re-ranks the table. It does not need recertification: the
    model has not changed, only what it costs.
    """
    reranked = {}
    for provider, entry in (table or {}).items():
        new_cost = new_costs.get(provider)
        if new_cost is None:
            new_cost = entry.get("cost_per_question")
        reranked[provider] = {
            **entry,
            "cost_per_question": new_cost,
            "previous_cost_per_question": entry.get("cost_per_question"),
            "recertification_required": False,
        }
    return dict(
        sorted(
            reranked.items(),
            key=lambda item: (
                item[1].get("cost_per_question") is None,
                item[1].get("cost_per_question") or 0.0,
            ),
        )
    )
