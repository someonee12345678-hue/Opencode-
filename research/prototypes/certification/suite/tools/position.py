"""Position probe for facts in long prompts."""

import random

BUCKETS = ["0-20", "20-40", "40-60", "60-80", "80-100"]


def _bucket_index(position):
    position = float(position)
    if position >= 1.0:
        return 4
    if position <= 0.0:
        return 0
    index = int(position * 5)
    return min(4, max(0, index))


def position_curve(rows, min_per_bucket=20):
    """Summarize accuracy by position bucket."""
    counts = {name: 0 for name in BUCKETS}
    corrects = {name: 0 for name in BUCKETS}

    for row in rows:
        name = BUCKETS[_bucket_index(row["position"])]
        counts[name] += 1
        if row.get("correct"):
            corrects[name] += 1

    buckets = {}
    for name in BUCKETS:
        n = counts[name]
        accuracy = round(corrects[name] / n, 4) if n else None
        buckets[name] = {"n": n, "accuracy": accuracy}

    non_empty = [
        (name, buckets[name]["accuracy"])
        for name in BUCKETS
        if buckets[name]["n"] > 0
    ]
    if non_empty:
        worst_bucket, worst_accuracy = min(non_empty, key=lambda item: item[1])
    else:
        worst_bucket, worst_accuracy = None, None

    first = buckets[BUCKETS[0]]["accuracy"]
    last = buckets[BUCKETS[-1]]["accuracy"]
    middle = buckets["40-60"]["accuracy"]

    if first is not None and last is not None:
        edge_accuracy = round((first + last) / 2, 4)
        pull = round(last - first, 4)
    else:
        edge_accuracy = None
        pull = None

    if edge_accuracy is not None and middle is not None:
        middle_gap = round(edge_accuracy - middle, 4)
    else:
        middle_gap = None

    return {
        "buckets": buckets,
        "complete": all(counts[name] >= min_per_bucket for name in BUCKETS),
        "worst_bucket": worst_bucket,
        "worst_accuracy": worst_accuracy,
        "edge_accuracy": edge_accuracy,
        "middle_accuracy": middle,
        "middle_gap": middle_gap,
        "pull": pull,
        "u_shape": middle_gap is not None and middle_gap > 0.10,
    }


def by_length(rows, min_per_bucket=20):
    """Return one position curve per prompt length."""
    groups = {}
    for row in rows:
        groups.setdefault(row["length_tokens"], []).append(row)
    return {
        length: position_curve(group, min_per_bucket)
        for length, group in sorted(groups.items())
    }


def certifiable_accuracy(curve):
    """Return the worst position when every position was measured.

    Certification and sweet-spot numbers use the worst position, never the
    average, and nothing at all unless every position was measured.
    """
    if curve["complete"]:
        return curve["worst_accuracy"]
    return None


def swap_agreement(judgements):
    """Judge-order test: compare the same item across AB and BA orders."""
    groups = {}
    for judgement in judgements:
        pair_id = judgement["pair_id"]
        order = judgement["order"]
        winner = judgement["winner"]
        groups.setdefault(pair_id, {})[order] = winner

    pairs = 0
    incomplete = 0
    agreements = 0
    first_slot_wins = 0
    complete_judgements = 0

    for orders in groups.values():
        if "AB" in orders and "BA" in orders:
            pairs += 1
            if orders["AB"] == orders["BA"]:
                agreements += 1
            complete_judgements += 2
            if orders["AB"] == "A":
                first_slot_wins += 1
            if orders["BA"] == "B":
                first_slot_wins += 1
        else:
            incomplete += 1

    return {
        "pairs": pairs,
        "incomplete": incomplete,
        "agreement": (agreements / pairs) if pairs else None,
        "first_slot_rate": (
            first_slot_wins / complete_judgements
            if complete_judgements
            else None
        ),
    }


def make_probe_items(
    fact,
    filler_sentences,
    positions=(0.0, 0.25, 0.5, 0.75, 1.0),
    length_sentences=200,
    seed=0,
):
    """Build deterministic made-up probe texts with the fact at each position."""
    rng = random.Random(seed)
    filler = [
        rng.choice(filler_sentences) for _ in range(length_sentences)
    ]

    items = []
    for position in positions:
        index = round(position * length_sentences)
        index = max(0, min(length_sentences, index))
        sentences = list(filler)
        sentences.insert(index, fact)
        items.append(
            {
                "position": position,
                "index": index,
                "text": " ".join(sentences),
            }
        )
    return items
