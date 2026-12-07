"""Certified context budget per model.

The advertised context window is not the usable one. RULER (arXiv 2404.06654)
found that of 17 long-context models claiming 32K or more, only half kept
satisfactory performance at 32K. NoLiMa (arXiv 2502.05167) found that at 32K
most models fell below half their short-context baseline; its README lists
GPT-4.1 as claiming 1M with an effective length of 16K.

So each model gets a certified budget: the longest input length where the
model keeps at least 85% of its own short-context score on our legal reading
task, with the key passage no worse in the middle than at the start or the
end. The engine never sends more than that in one call. Longer material is
split.

This module does the arithmetic on measured rows. It does not make model
calls.
"""

THRESHOLD_RATIO = 0.85
MIDDLE_GAP_LIMIT = 0.10
POSITIONS = ("start", "middle", "end")


def _by_length(rows):
    grouped = {}
    for row in rows or ():
        length = int(row["length_tokens"])
        position = row["position"]
        grouped.setdefault(length, {})[position] = float(row["accuracy"])
    return grouped


def certified_budget(rows, advertised_window=None, threshold_ratio=THRESHOLD_RATIO,
                     middle_gap=MIDDLE_GAP_LIMIT):
    """Return the certified context budget from measured accuracy rows.

    Each row is ``{"length_tokens": int, "position": str, "accuracy": float}``.
    The budget is the longest length at which every position keeps at least
    ``threshold_ratio`` of the model's short-context score and the middle
    position stays within ``middle_gap`` of the worse of start and end.
    """
    grouped = _by_length(rows)
    if advertised_window:
        grouped = {
            length: positions
            for length, positions in grouped.items()
            if length <= int(advertised_window)
        }
    if not grouped:
        return {
            "certified_budget_tokens": 0,
            "short_context_score": 0.0,
            "threshold_ratio": threshold_ratio,
            "u_curve": [],
            "u_shape": "flat",
            "middle_gap_failed": False,
        }

    lengths = sorted(grouped)
    short_length = lengths[0]
    short_positions = grouped[short_length]
    short_score = sum(short_positions.values()) / len(short_positions)
    threshold = threshold_ratio * short_score

    curve = []
    middle_gap_failed = False
    for length in lengths:
        positions = grouped[length]
        start = positions.get("start")
        middle = positions.get("middle")
        end = positions.get("end")
        gap = None
        if start is not None and middle is not None and end is not None:
            gap = max(0.0, min(start, end) - middle)
        if gap is not None and gap > middle_gap:
            middle_gap_failed = True
        curve.append(
            {
                "length_tokens": length,
                "start": start,
                "middle": middle,
                "end": end,
                "middle_gap": gap,
                "meets_threshold": all(
                    value is not None and value >= threshold
                    for value in positions.values()
                ),
                "gap_ok": gap is None or gap <= middle_gap,
            }
        )

    # A model that already sits below the certification threshold at its
    # shortest measured length has no usable budget: the 85%-of-short-score
    # rule would otherwise certify a model whose best reading is unusable.
    budget = 0
    if short_score >= threshold_ratio:
        for entry in curve:
            if entry["meets_threshold"] and entry["gap_ok"]:
                budget = entry["length_tokens"]
            else:
                break

    shape = _u_shape(curve)
    return {
        "certified_budget_tokens": budget,
        "short_context_score": round(short_score, 4),
        "threshold": round(threshold, 4),
        "threshold_ratio": threshold_ratio,
        "middle_gap_failed": middle_gap_failed,
        "u_curve": curve,
        "u_shape": shape,
    }


def _u_shape(curve):
    """Name the shape of the curve: falling, U-shaped, or flat."""
    if len(curve) < 2:
        return "flat"
    middles = [entry["middle"] for entry in curve if entry["middle"] is not None]
    if len(middles) < 2:
        return "flat"
    start_scores = [entry["start"] for entry in curve if entry["start"] is not None]
    end_scores = [entry["end"] for entry in curve if entry["end"] is not None]
    falling = False
    u_shaped = False
    for index in range(1, len(curve)):
        previous = curve[index - 1]
        current = curve[index]
        previous_mean = _mean_position(previous)
        current_mean = _mean_position(current)
        if current_mean < previous_mean:
            falling = True
        if index < len(curve) - 1:
            if current["middle"] is not None and previous_mean is not None:
                if current["middle"] < previous_mean:
                    u_shaped = True
    if u_shaped:
        return "u_shaped"
    if falling:
        return "monotonic"
    if start_scores and end_scores and len(set(start_scores + end_scores)) == 1:
        return "flat"
    return "monotonic"


def _mean_position(entry):
    values = [entry.get("start"), entry.get("middle"), entry.get("end")]
    values = [value for value in values if value is not None]
    if not values:
        return None
    return sum(values) / len(values)


def split_for_calls(total_tokens, budget_tokens):
    """Split a pile of tokens into calls that each fit inside the budget."""
    budget = int(budget_tokens)
    if budget <= 0:
        raise ValueError("the certified context budget must be positive")
    total = int(total_tokens)
    if total <= 0:
        return []
    chunks = []
    remaining = total
    while remaining > 0:
        take = min(budget, remaining)
        chunks.append(take)
        remaining -= take
    return chunks
