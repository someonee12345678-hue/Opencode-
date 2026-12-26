"""Panel-side calibration math (B28 ``calibrate``).

Mirror of ``factory/core/factory/calibration.py`` for the panel, which
cannot import the factory package: reliability table, expected
calibration error, temperature scaling where a lane gives
log-probabilities, isotonic score bins where it does not, and cutoffs
derived from the calibrated numbers. Below the minimum sample size a
lane + job type is ``UNDECIDED`` and keeps the default cutoff.
Standard library only.
"""

import math

SUCCESS_OUTCOMES = {"passed_review", "merged_clean"}
FAILURE_OUTCOMES = {"needed_fixes", "reverted"}
OUTCOMES = SUCCESS_OUTCOMES | FAILURE_OUTCOMES
DEFAULT_MIN_SAMPLES = 50
DEFAULT_PASS_CONFIDENCE = 0.8
PASS_SUCCESS_TARGET = 0.9
ESCALATE_SUCCESS_TARGET = 0.5


def outcome_success(outcome):
    if outcome not in OUTCOMES:
        raise ValueError(f"unknown calibration outcome: {outcome!r}")
    return outcome in SUCCESS_OUTCOMES


def reliability_table(records, bins=10):
    buckets = [[] for _ in range(bins)]
    for entry in records:
        index = min(int(entry["score"] * bins), bins - 1)
        buckets[index].append(entry)
    table = []
    for index, bucket in enumerate(buckets):
        row = {"bin_low": round(index / bins, 4),
               "bin_high": round((index + 1) / bins, 4),
               "count": len(bucket), "mean_score": None, "success_rate": None}
        if bucket:
            row["mean_score"] = round(
                sum(e["score"] for e in bucket) / len(bucket), 4)
            row["success_rate"] = round(
                sum(1 for e in bucket if e["success"]) / len(bucket), 4)
        table.append(row)
    return table


def expected_calibration_error(records, bins=10, *, scores=None):
    records = list(records)
    if not records:
        return 0.0
    if scores is not None:
        records = [{**e, "score": s} for e, s in zip(records, scores)]
    total = len(records)
    return round(sum(
        (row["count"] / total) * abs(row["mean_score"] - row["success_rate"])
        for row in reliability_table(records, bins=bins) if row["count"]
    ), 6)


def _sigmoid(value):
    if value >= 0:
        return 1.0 / (1.0 + math.exp(-value))
    exp_value = math.exp(value)
    return exp_value / (1.0 + exp_value)


def fit_temperature(records):
    usable = [e for e in records if e.get("logit") is not None]
    if not usable:
        return None

    def nll(temperature):
        total = 0.0
        for entry in usable:
            p = min(max(_sigmoid(entry["logit"] / temperature), 1e-9), 1 - 1e-9)
            total += -(math.log(p) if entry["success"] else math.log(1 - p))
        return total / len(usable)

    return round(min((0.05 * (1.25 ** step) for step in range(0, 61)),
                     key=lambda c: (nll(c), c)), 6)


def _isotonic_points(records):
    ordered = sorted(records, key=lambda e: e["score"])
    blocks = []
    for entry in ordered:
        blocks.append([entry["score"], 1.0 if entry["success"] else 0.0, 1])
        while (len(blocks) >= 2
               and blocks[-2][1] / blocks[-2][2] > blocks[-1][1] / blocks[-1][2]):
            merged = [a + b for a, b in zip(blocks[-2], blocks[-1])]
            blocks[-2:] = [merged]
    return [(b[0] / b[2], b[1] / b[2]) for b in blocks]


class Calibrator:
    def __init__(self, method, *, temperature=None, points=()):
        self.method = method
        self.temperature = temperature
        self.points = tuple(points)

    def calibrate(self, score, logit=None):
        if self.method == "temperature":
            return round(_sigmoid(logit / self.temperature), 6) if logit is not None else score
        if self.method == "isotonic":
            value = 0.0
            for point_score, point_value in self.points:
                if score >= point_score:
                    value = point_value
                else:
                    break
            return round(value, 6)
        return score


def fit_calibrator(records):
    records = list(records)
    if any(e.get("logit") is not None for e in records):
        temperature = fit_temperature(records)
        if temperature is not None:
            return Calibrator("temperature", temperature=temperature)
    if records:
        return Calibrator("isotonic", points=_isotonic_points(records))
    return Calibrator("identity")


def train_heldout_split(records, *, heldout_fraction=0.3):
    records = list(records)
    if len(records) < 2:
        return records, []
    cut = max(1, int(len(records) * (1 - heldout_fraction)))
    return records[:cut], records[cut:]


def _cutoff_for_target(pairs, target):
    cutoff = None
    for score, calibrated in reversed(pairs):
        if calibrated >= target:
            cutoff = score
        else:
            break
    return cutoff


def calibration_for(records, lane, job_type, *,
                    min_samples=DEFAULT_MIN_SAMPLES,
                    default_pass=DEFAULT_PASS_CONFIDENCE):
    selected = [e for e in records
                if e["lane"] == lane and e["job_type"] == job_type]
    base = {"lane": lane, "job_type": job_type,
            "sample_count": len(selected), "min_samples": min_samples,
            "reliability": reliability_table(selected)}
    if len(selected) < min_samples:
        return {**base, "status": "UNDECIDED", "method": None,
                "temperature": None, "ece_before": None, "ece_after": None,
                "pass_cutoff": float(default_pass),
                "escalate_cutoff": float(default_pass),
                "passes_alone": False, "calibrated_success_rate": None}
    train, heldout = train_heldout_split(selected)
    check = heldout or train
    calibrator = fit_calibrator(train)
    calibrated = [calibrator.calibrate(e["score"], e.get("logit")) for e in check]
    pairs = sorted((e["score"], calibrator.calibrate(e["score"], e.get("logit")))
                   for e in selected)
    pass_cutoff = _cutoff_for_target(pairs, PASS_SUCCESS_TARGET)
    escalate_cutoff = _cutoff_for_target(pairs, ESCALATE_SUCCESS_TARGET)
    decided = pass_cutoff if pass_cutoff is not None else 1.0
    return {**base, "status": "CALIBRATED", "method": calibrator.method,
            "temperature": calibrator.temperature,
            "ece_before": expected_calibration_error(check),
            "ece_after": expected_calibration_error(check, scores=calibrated),
            "pass_cutoff": round(float(decided), 4),
            "escalate_cutoff": round(float(
                escalate_cutoff if escalate_cutoff is not None else decided), 4),
            "passes_alone": pass_cutoff is not None,
            "calibrated_success_rate": round(
                sum(1 for e in selected if e["success"]) / len(selected), 4)}
