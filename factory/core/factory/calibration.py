"""Calibration: confidence scores that mean what they say (B28).

The checker's raw confidence is only a number until it is compared with
what really happened later. This module keeps that comparison:

- ``OutcomeLog`` records, for every scored result, the score, the lane,
  the job type and the later outcome: ``passed_review`` or
  ``merged_clean`` (merged with no fix rounds — the same measure
  ``job_spec.record_merge_outcome`` records) count as success;
  ``needed_fixes`` and ``reverted`` count as failure.
- ``reliability_table`` bins scores against the real success rate and
  ``expected_calibration_error`` (ECE) summarises the gap.
- ``fit_calibrator`` fits a mapping on older records and is checked on
  newer held-out records. Lanes that supply log-probabilities get
  temperature scaling (one fitted number, standard library only); the
  rest get plain score bins fitted with isotonic regression (pool
  adjacent violators), so calibrated values stay monotonic in the score.
- ``calibration_for`` derives pass / escalate cutoffs from the calibrated
  numbers. Below ``min_samples`` records for a lane + job type (default
  50) the lane is ``UNDECIDED``: today's default cutoff is kept and the
  lane never passes on its own.

Standard library only; no new dependency.
"""

import math

SUCCESS_OUTCOMES = {"passed_review", "merged_clean"}
FAILURE_OUTCOMES = {"needed_fixes", "reverted"}
OUTCOMES = SUCCESS_OUTCOMES | FAILURE_OUTCOMES
DEFAULT_MIN_SAMPLES = 50
DEFAULT_PASS_CONFIDENCE = 0.8
# Calibrated success a result must reach, on held-out data, to pass alone,
# and the lower band at which escalation goes to a stronger lane rather
# than straight to a person. These are targets on *calibrated* success
# rates, not raw-score cutoffs.
PASS_SUCCESS_TARGET = 0.9
ESCALATE_SUCCESS_TARGET = 0.5


def outcome_success(outcome):
    if outcome not in OUTCOMES:
        raise ValueError(f"unknown calibration outcome: {outcome!r}")
    return outcome in SUCCESS_OUTCOMES


def _check_score(score):
    if (not isinstance(score, (int, float)) or isinstance(score, bool)
            or not math.isfinite(score) or not 0.0 <= score <= 1.0):
        raise ValueError("score must be a number between 0 and 1")
    return float(score)


def _check_logit(logit):
    if logit is None:
        return None
    if (not isinstance(logit, (int, float)) or isinstance(logit, bool)
            or not math.isfinite(logit)):
        raise ValueError("logit must be a finite number")
    return float(logit)


class OutcomeLog:
    """Ordered in-memory outcome log; ``records()`` returns copies."""

    def __init__(self, records=()):
        self._records = []
        for record in records or ():
            self.record(**record)

    def record(self, *, score, lane, job_type, outcome, logit=None):
        if not isinstance(lane, str) or not lane:
            raise ValueError("lane must be a nonempty string")
        if not isinstance(job_type, str) or not job_type:
            raise ValueError("job_type must be a nonempty string")
        entry = {
            "score": _check_score(score),
            "lane": lane,
            "job_type": job_type,
            "outcome": outcome,
            "success": outcome_success(outcome),
            "logit": _check_logit(logit),
            "sequence": len(self._records),
        }
        self._records.append(entry)
        return dict(entry)

    def record_merge_outcome(self, *, score, lane, job_type, marked_ready,
                             merged, fix_rounds, reverted=False):
        """Record an outcome in the terms ``record_merge_outcome`` uses."""
        if reverted:
            outcome = "reverted"
        elif merged and fix_rounds == 0:
            outcome = "merged_clean"
        elif merged or marked_ready:
            outcome = "needed_fixes"
        else:
            outcome = "needed_fixes"
        return self.record(score=score, lane=lane, job_type=job_type,
                           outcome=outcome)

    def records(self, lane=None, job_type=None):
        return [dict(entry) for entry in self._records
                if (lane is None or entry["lane"] == lane)
                and (job_type is None or entry["job_type"] == job_type)]

    def __len__(self):
        return len(self._records)


def reliability_table(records, bins=10):
    """Score bins against the real success rate, with ECE contributions."""
    if not isinstance(bins, int) or isinstance(bins, bool) or bins < 1:
        raise ValueError("bins must be a positive integer")
    buckets = [[] for _ in range(bins)]
    for entry in records:
        index = min(int(entry["score"] * bins), bins - 1)
        buckets[index].append(entry)
    total = len(records)
    table = []
    for index, bucket in enumerate(buckets):
        row = {
            "bin_low": round(index / bins, 4),
            "bin_high": round((index + 1) / bins, 4),
            "count": len(bucket),
            "mean_score": None,
            "success_rate": None,
        }
        if bucket:
            row["mean_score"] = round(
                sum(e["score"] for e in bucket) / len(bucket), 4)
            row["success_rate"] = round(
                sum(1 for e in bucket if e["success"]) / len(bucket), 4)
        table.append(row)
    return table


def expected_calibration_error(records, bins=10, *, scores=None):
    """ECE: count-weighted |mean score - success rate| across bins.

    ``scores`` optionally replaces each record's raw score (e.g. with its
    calibrated value) while outcomes stay the records' own.
    """
    records = list(records)
    if not records:
        return 0.0
    if scores is not None:
        records = [{**entry, "score": score}
                   for entry, score in zip(records, scores)]
    table = reliability_table(records, bins=bins)
    total = len(records)
    return round(sum(
        (row["count"] / total) * abs(row["mean_score"] - row["success_rate"])
        for row in table if row["count"]
    ), 6)


def _sigmoid(value):
    if value >= 0:
        return 1.0 / (1.0 + math.exp(-value))
    exp_value = math.exp(value)
    return exp_value / (1.0 + exp_value)


def fit_temperature(records):
    """Fit one temperature on records carrying logits (grid search on NLL)."""
    usable = [e for e in records if e.get("logit") is not None]
    if not usable:
        return None

    def nll(temperature):
        total = 0.0
        for entry in usable:
            p = min(max(_sigmoid(entry["logit"] / temperature), 1e-9), 1 - 1e-9)
            total += -(math.log(p) if entry["success"] else math.log(1 - p))
        return total / len(usable)

    best = min(
        (0.05 * (1.25 ** step) for step in range(0, 61)),
        key=lambda candidate: (nll(candidate), candidate),
    )
    return round(best, 6)


def _isotonic_points(records):
    """Pool-adjacent-violators fit of success on score; returns step points."""
    ordered = sorted(records, key=lambda e: e["score"])
    blocks = []  # [sum_scores, sum_success, count]
    for entry in ordered:
        blocks.append([entry["score"], 1.0 if entry["success"] else 0.0, 1])
        while (len(blocks) >= 2
               and blocks[-2][1] / blocks[-2][2] > blocks[-1][1] / blocks[-1][2]):
            merged = [a + b for a, b in zip(blocks[-2], blocks[-1])]
            blocks[-2:] = [merged]
    return [(block[0] / block[2], block[1] / block[2]) for block in blocks]


class Calibrator:
    """A fitted score -> calibrated-success-probability mapping."""

    def __init__(self, method, *, temperature=None, points=()):
        self.method = method
        self.temperature = temperature
        self.points = tuple(points)

    def calibrate(self, score, logit=None):
        score = _check_score(score)
        if self.method == "temperature":
            if logit is None:
                # No log-probability for this result: fall back to the raw
                # score rather than inventing one.
                return score
            return round(_sigmoid(_check_logit(logit) / self.temperature), 6)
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
    """Temperature scaling when logits exist, else isotonic score bins."""
    records = list(records)
    if any(entry.get("logit") is not None for entry in records):
        temperature = fit_temperature(records)
        if temperature is not None:
            return Calibrator("temperature", temperature=temperature)
    if records:
        return Calibrator("isotonic", points=_isotonic_points(records))
    return Calibrator("identity")


def train_heldout_split(records, *, heldout_fraction=0.3):
    """Older records fit the mapping; newer records are held out to check it."""
    records = list(records)
    if len(records) < 2:
        return records, []
    cut = max(1, int(len(records) * (1 - heldout_fraction)))
    return records[:cut], records[cut:]


def _cutoff_for_target(pairs, target):
    """Lowest raw score whose calibrated success rate reaches ``target``.

    ``pairs`` is (raw score, calibrated value) sorted by raw score. The
    cutoff is where the calibrated value first reaches the target and
    stays at or above it for every higher score; None when never reached.
    """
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
    """Calibration summary and data-derived cutoffs for one lane + job type.

    Returns status ``UNDECIDED`` (default cutoff kept, ``passes_alone``
    False) when there are fewer than ``min_samples`` records.
    """
    if (not isinstance(min_samples, int) or isinstance(min_samples, bool)
            or min_samples < 1):
        raise ValueError("min_samples must be a positive integer")
    selected = [e for e in records
                if e["lane"] == lane and e["job_type"] == job_type]
    base = {
        "lane": lane, "job_type": job_type, "sample_count": len(selected),
        "min_samples": min_samples,
        "reliability": reliability_table(selected),
    }
    if len(selected) < min_samples:
        return {**base, "status": "UNDECIDED", "method": None,
                "temperature": None, "ece_before": None, "ece_after": None,
                "pass_cutoff": float(default_pass),
                "escalate_cutoff": float(default_pass),
                "passes_alone": False,
                "calibrated_success_rate": None}
    train, heldout = train_heldout_split(selected)
    check = heldout or train
    calibrator = fit_calibrator(train)
    calibrated = [calibrator.calibrate(e["score"], e.get("logit")) for e in check]
    pairs = sorted(
        (e["score"], calibrator.calibrate(e["score"], e.get("logit")))
        for e in selected
    )
    pass_cutoff = _cutoff_for_target(pairs, PASS_SUCCESS_TARGET)
    escalate_cutoff = _cutoff_for_target(pairs, ESCALATE_SUCCESS_TARGET)
    decided_pass = pass_cutoff if pass_cutoff is not None else 1.0
    return {
        **base, "status": "CALIBRATED", "method": calibrator.method,
        "temperature": calibrator.temperature,
        "ece_before": expected_calibration_error(check),
        "ece_after": expected_calibration_error(check, scores=calibrated),
        "pass_cutoff": round(float(decided_pass), 4),
        "escalate_cutoff": round(
            float(escalate_cutoff if escalate_cutoff is not None
                  else decided_pass), 4),
        "passes_alone": pass_cutoff is not None,
        "calibrated_success_rate": round(
            sum(1 for e in selected if e["success"]) / len(selected), 4),
    }


def calibration_report(records, *, min_samples=DEFAULT_MIN_SAMPLES):
    """One ``calibration_for`` entry per (lane, job type) present in records."""
    keys = sorted({(e["lane"], e["job_type"]) for e in records})
    return [calibration_for(records, lane, job_type, min_samples=min_samples)
            for lane, job_type in keys]


def gate_decision(*, score, lane, job_type, records, gate_checks_green,
                  register=None, min_samples=DEFAULT_MIN_SAMPLES,
                  default_pass=DEFAULT_PASS_CONFIDENCE, logit=None):
    """Auto-merge gate decision on calibrated numbers (spec item 5).

    A result passes on its own only above the calibrated pass cutoff AND
    with every existing gate check green. Below it, escalate to the next
    stronger lane in the register, then to Micah (``"micah"``).
    """
    try:
        from .checker import stronger_lane  # local: avoids a cycle
    except ImportError:  # pragma: no cover - direct module import
        from factory.checker import stronger_lane

    summary = calibration_for(records, lane, job_type,
                              min_samples=min_samples, default_pass=default_pass)
    if not gate_checks_green:
        return {"action": "escalate", "reason": "gate checks not green",
                "next": "micah", "calibration": summary}
    if summary["status"] != "CALIBRATED" or not summary["passes_alone"]:
        nxt = stronger_lane(register, job_type, current=lane) or "micah"
        return {"action": "escalate",
                "reason": "lane UNDECIDED: too few calibration records",
                "next": nxt, "calibration": summary}
    calibrator_records = [e for e in records
                          if e["lane"] == lane and e["job_type"] == job_type]
    train, _ = train_heldout_split(calibrator_records)
    calibrated = fit_calibrator(train).calibrate(score, logit)
    if calibrated >= PASS_SUCCESS_TARGET and score >= summary["pass_cutoff"]:
        return {"action": "pass", "reason": "above calibrated cutoff",
                "next": None, "calibration": summary,
                "calibrated_score": calibrated}
    nxt = stronger_lane(register, job_type, current=lane) or "micah"
    return {"action": "escalate", "reason": "below calibrated cutoff",
            "next": nxt, "calibration": summary,
            "calibrated_score": calibrated}


def preferred_lane(records, register, job_type, candidates, *,
                   min_samples=DEFAULT_MIN_SAMPLES):
    """Router helper: candidate with the highest calibrated success rate.

    Only CALIBRATED lanes compete on calibrated numbers; when none is
    calibrated, returns None and the router keeps its existing order.
    Lanes that are off never appear: ``candidates`` is the router's own
    eligible list.
    """
    best, best_rate = None, None
    for name in candidates:
        summary = calibration_for(records, name, job_type,
                                  min_samples=min_samples)
        if summary["status"] != "CALIBRATED":
            continue
        rate = summary["calibrated_success_rate"]
        if best_rate is None or rate > best_rate:
            best, best_rate = name, rate
    return best
