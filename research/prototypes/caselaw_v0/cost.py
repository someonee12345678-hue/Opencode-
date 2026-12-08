"""Price a run as if paid models had done the same work.

The numbers come from `research/tools/CASELAW_COST_2026-12.md` section
4b only. Parsing just that table means editing another part of the report
cannot silently move the estimate.
"""

import re

_TABLE_HEADING = re.compile(r"^###\s*4b\..*$", re.IGNORECASE | re.MULTILINE)
_NEXT_HEADING = re.compile(r"^#{2,3}\s", re.MULTILINE)
_PAIR = re.compile(r"\$([0-9]+(?:\.[0-9]+)?)\s*/\s*\$([0-9]+(?:\.[0-9]+)?)")
_TIERS = ("cheap", "mid", "top")

BEST_TIERS = {
    "understand": "cheap",
    "queries": "cheap",
    "keep": "cheap",
    "read": "mid",
    "answer": "top",
    "critic": "mid",
}

BALANCED_TIERS = {
    "understand": "cheap",
    "queries": "cheap",
    "keep": "cheap",
    "read": "mid",
    "answer": "mid",
    "critic": "mid",
}


def _section(text):
    match = _TABLE_HEADING.search(text or "")
    if not match:
        return ""
    start = match.end()
    rest = text[start:]
    end = _NEXT_HEADING.search(rest)
    if end:
        rest = rest[:end.start()]
    return rest


def _price(cell, fallback=None):
    if fallback and "same" in cell.lower():
        return fallback
    match = _PAIR.search(cell)
    if not match:
        return None
    return (float(match.group(1)), float(match.group(2)))


def parse_prices(text):
    """Return provider -> tier -> (input $/M, output $/M)."""
    prices = {}
    for line in _section(text).splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) < 4:
            continue
        name = cells[0]
        if not name or name.lower() == "provider":
            continue
        if set(name) <= set("-: "):
            continue
        tiers = {}
        for index, tier in enumerate(_TIERS, start=1):
            pair = _price(cells[index], fallback=tiers.get("mid"))
            if pair is not None:
                tiers[tier] = pair
        if tiers:
            prices[name] = tiers
    return prices


def _by_step(logs):
    totals = {}
    for log in logs or []:
        entry = totals.setdefault(log.step, [0, 0])
        entry[0] += int(getattr(log, "tokens_in", 0) or 0)
        entry[1] += int(getattr(log, "tokens_out", 0) or 0)
    return totals


def _total(tokens_by_step, tiers, price_table):
    total = 0.0
    for step, (tokens_in, tokens_out) in tokens_by_step.items():
        tier = tiers.get(step)
        if not tier or tier not in price_table:
            continue
        input_price, output_price = price_table[tier]
        total += tokens_in * input_price / 1_000_000
        total += tokens_out * output_price / 1_000_000
    return total


def estimate(logs, prices):
    """Price this run under the Balanced and Best set-ups of the cost file."""
    tokens_by_step = _by_step(logs)
    providers = {}
    for provider, price_table in (prices or {}).items():
        providers[provider] = {
            "balanced": _total(tokens_by_step, BALANCED_TIERS, price_table),
            "best": _total(tokens_by_step, BEST_TIERS, price_table),
        }
    best = {name: values["best"] for name, values in providers.items()}
    if best:
        cheapest = min(best, key=best.get)
        total = best[cheapest]
    else:
        cheapest = ""
        total = 0.0
    return {
        "providers": providers,
        "best": best,
        "total": total,
        "total_provider": cheapest,
    }
