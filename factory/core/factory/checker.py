"""One checker on every job: check-and-retry, confidence, skipped work.

The checker is the working half of the factory proof gate:

- ``run_check_loop`` drives generate -> verify -> retry on one lane, with
  a round limit. At the limit the job hands on to the next lane; when no
  lane is left it hands on to the normal fallback. It never just stops.
- ``collect_reviews`` gathers at least two independent reviewers on
  different lanes or models. Each reviewer sees only the subject, never
  another reviewer's verdict (blind).
- ``confidence`` combines the deterministic checks with reviewer
  agreement. High confidence passes on its own; low confidence goes to a
  stronger lane from the register (``stronger_lane``).
- ``check_skipped_work`` compares a result's own skipped/changed report
  against the job spec and the actual diff. An unreported skip or change
  fails the gate.

Thresholds live in the ``checker`` config section:
``retry_rounds`` (default 3) and ``pass_confidence`` (default 0.8).
When an outcome log (``factory.calibration.OutcomeLog``) is supplied, the
pass cutoff comes from the calibrated numbers instead of the fixed 0.8;
a lane + job type below the minimum sample size stays ``UNDECIDED`` and
never passes on its own (B28 ``calibrate``).
"""

DEFAULT_ROUND_LIMIT = 3
DEFAULT_PASS_CONFIDENCE = 0.8
MAX_PARALLEL_ATTEMPTS = 4

# B28 part `spec`, rule 3: the one fixed order that settles a disagreement
# between lanes (parallel best-of-N attempts or split reviewers). Earlier
# keys win outright; a later key is consulted only when every earlier key
# ties. Nothing is ever picked at random and two different answers are
# never averaged into a third one.
TIE_BREAK_ORDER = (
    "deterministic_checks",
    "locked_tests",
    "calibrated_confidence",
    "lane_rank",
)


def checker_config(config):
    section = (config or {}).get("checker", {})
    if not isinstance(section, dict):
        raise ValueError("checker config must be an object")
    rounds = section.get("retry_rounds", DEFAULT_ROUND_LIMIT)
    if not isinstance(rounds, int) or isinstance(rounds, bool) or rounds < 1:
        raise ValueError("checker retry_rounds must be a positive integer")
    threshold = section.get("pass_confidence", DEFAULT_PASS_CONFIDENCE)
    if (not isinstance(threshold, (int, float)) or isinstance(threshold, bool)
            or not 0.0 <= threshold <= 1.0):
        raise ValueError("checker pass_confidence must be between 0 and 1")
    return {"retry_rounds": rounds, "pass_confidence": float(threshold)}


def run_check_loop(lanes, *, round_limit=DEFAULT_ROUND_LIMIT):
    """Run generate -> verify -> retry across ordered lanes.

    ``lanes`` is an ordered list of ``(name, generate, verify)`` triples.
    ``generate()`` returns a candidate; ``verify(candidate)`` returns a
    bool or an ``(ok, detail)`` pair. Each lane gets up to ``round_limit``
    rounds; at the limit the job hands on to the next lane. The result is
    the first verified candidate, or a ``handed_on`` result naming the
    normal fallback when every lane is exhausted.
    """
    if not isinstance(round_limit, int) or isinstance(round_limit, bool) or round_limit < 1:
        raise ValueError("round limit must be a positive integer")
    history = []
    for name, generate, verify in lanes:
        for round_number in range(1, round_limit + 1):
            candidate = generate()
            outcome = verify(candidate)
            if isinstance(outcome, tuple):
                ok, detail = outcome
            else:
                ok, detail = outcome, ""
            history.append({
                "lane": name, "round": round_number,
                "ok": bool(ok), "detail": detail,
            })
            if ok:
                return {
                    "status": "passed", "lane": name, "candidate": candidate,
                    "rounds": len(history), "history": history,
                }
    return {
        "status": "handed_on", "next": "fallback", "lane": None,
        "candidate": None, "rounds": len(history), "history": history,
    }


def collect_reviews(reviewers, subject):
    """Collect blind verdicts from at least two independent reviewers.

    ``reviewers`` is a list of ``{"lane", "model", "review"}`` dicts; the
    reviewers must all differ by lane or model. Each ``review`` callable
    receives only its own copy of the subject — never another verdict.
    Returns ``[{"lane", "model", "verdict"}]`` with verdicts "pass"/"fail".
    """
    if not isinstance(reviewers, (list, tuple)) or len(reviewers) < 2:
        raise ValueError("the critic needs at least two reviewers")
    identities = set()
    for reviewer in reviewers:
        if not isinstance(reviewer, dict) or not callable(reviewer.get("review")):
            raise ValueError("each reviewer needs a review callable")
        identity = (reviewer.get("lane"), reviewer.get("model"))
        if identity in identities:
            raise ValueError("reviewers must differ by lane or model")
        identities.add(identity)
    verdicts = []
    for reviewer in reviewers:
        outcome = reviewer["review"](dict(subject))
        verdict = outcome.get("verdict") if isinstance(outcome, dict) else outcome
        if verdict not in {"pass", "fail"}:
            raise ValueError("reviewer verdict must be pass or fail")
        verdicts.append({
            "lane": reviewer.get("lane"), "model": reviewer.get("model"),
            "verdict": verdict,
        })
    return verdicts


def confidence(deterministic_ok, reviews=None):
    """Score a result from deterministic checks plus reviewer agreement.

    The deterministic half is 1.0 when the sandbox checks pass. The
    reviewer half is the fraction of reviewers passing, so disagreement
    lowers the score and unanimous failure halves it.
    """
    deterministic = 1.0 if deterministic_ok else 0.0
    if not reviews:
        return deterministic
    passed = sum(1 for review in reviews if review["verdict"] == "pass")
    return round(0.5 * deterministic + 0.5 * (passed / len(reviews)), 4)


def resolve_tie(candidates, register=None, *, kind="code",
                calibrated_confidence=None):
    """Settle a disagreement between lanes by ``TIE_BREAK_ORDER``.

    ``candidates`` is a list of dicts, one per parallel attempt (best-of-N,
    at most ``MAX_PARALLEL_ATTEMPTS``) or per split reviewer, each with:

    - ``lane``: the lane that produced it;
    - ``answer``: the answer itself (compared by equality, never averaged);
    - ``checks_ok``: the deterministic checks passed;
    - ``locked_tests_ok``: the spec's locked tests still pass
      (defaults to ``checks_ok`` when not recorded separately);
    - ``confidence``: the lane's raw confidence score, used only through
      ``calibrated_confidence`` when that callable is supplied.

    ``calibrated_confidence`` maps a candidate to its calibrated success
    rate from part ``calibrate`` (a float, or None when the lane is
    UNDECIDED for the job type — UNDECIDED ranks below every calibrated
    value). ``register`` is the ordered lane register; earlier is higher
    rank, and a lane missing from it ranks below every listed lane.

    Returns ``{"status": "settled", "winner": candidate, "answer": ...,
    "order": TIE_BREAK_ORDER}`` when the order picks one candidate, or
    ``{"status": "escalate", "next": <stronger lane or None>, "tied":
    [...]}`` when the leading candidates tie on every key while giving
    different answers — that split goes to the next stronger lane.
    Candidates that tie on every key with the *same* answer agree, so the
    first of them (register order) is the winner.
    """
    if not isinstance(candidates, (list, tuple)) or not candidates:
        raise ValueError("tie-break needs at least one candidate")
    if len(candidates) > MAX_PARALLEL_ATTEMPTS:
        raise ValueError("parallel attempts are capped at %d"
                         % MAX_PARALLEL_ATTEMPTS)
    rank = {}
    for index, lane in enumerate(register or ()):
        if isinstance(lane, dict) and isinstance(lane.get("name"), str):
            rank.setdefault(lane["name"], index)

    def key(candidate):
        if not isinstance(candidate, dict) or not isinstance(
                candidate.get("lane"), str):
            raise ValueError("each candidate needs a lane")
        checks = candidate.get("checks_ok") is True
        locked = candidate.get("locked_tests_ok", checks) is True
        calibrated = None
        if calibrated_confidence is not None:
            calibrated = calibrated_confidence(candidate)
        if calibrated is None:
            calibrated = candidate.get("calibrated_confidence")
        if calibrated is not None and (
                isinstance(calibrated, bool)
                or not isinstance(calibrated, (int, float))):
            raise ValueError("calibrated confidence must be a number or None")
        return (
            not checks,               # deterministic checks first
            not locked,               # then locked tests
            # then calibrated confidence, higher first; UNDECIDED (None)
            # ranks below every calibrated value
            calibrated is None,
            -(float(calibrated) if calibrated is not None else 0.0),
            rank.get(candidate["lane"], len(rank)),  # then lane rank
        )

    ordered = sorted(candidates, key=key)
    winner = ordered[0]
    tied = [item for item in ordered[1:] if key(item) == key(winner)]
    if any(item.get("answer") != winner.get("answer") for item in tied):
        excluded = {item["lane"] for item in [winner, *tied]}
        stronger = [
            lane for lane in register or ()
            if isinstance(lane, dict) and lane.get("on")
            and lane.get("name") not in excluded
            and lane.get("capabilities", {}).get(kind) in {"ok", "strong"}
        ]
        stronger.sort(key=lambda lane: (
            lane.get("capabilities", {}).get(kind) != "strong",
            -float(lane.get("score", 0) or 0),
            rank.get(lane["name"], len(rank)),
        ))
        return {
            "status": "escalate",
            "next": stronger[0]["name"] if stronger else None,
            "tied": [winner, *tied],
            "order": TIE_BREAK_ORDER,
        }
    return {
        "status": "settled", "winner": winner,
        "answer": winner.get("answer"), "order": TIE_BREAK_ORDER,
    }


def stronger_lane(register, kind, *, current=None):
    """Name the strongest eligible lane in the register for ``kind``.

    A lane counts when it is on and its capability for the kind is "ok" or
    "strong"; "strong" beats "ok", then the higher recorded score wins.
    The current lane is never its own escalation target.
    """
    candidates = [
        lane for lane in register or ()
        if isinstance(lane, dict) and lane.get("on")
        and lane.get("name") != current
        and lane.get("capabilities", {}).get(kind) in {"ok", "strong"}
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda lane: (
        lane.get("capabilities", {}).get(kind) != "strong",
        -float(lane.get("score", 0) or 0),
    ))
    return candidates[0]["name"]


def _string_list(value, field):
    if value is None:
        return []
    if not isinstance(value, (list, tuple)) or any(
        not isinstance(item, str) for item in value
    ):
        raise ValueError(f"{field} must be a list of paths")
    return list(value)


def check_skipped_work(spec, changed_paths, report):
    """Fail a result whose skipped/changed report does not match the diff.

    ``spec`` may declare ``files_in_scope`` (exact paths or prefixes) and
    ``expected_changes`` (paths the plan said would change). ``report`` is
    the result's own ``{"changed": [...], "skipped": [...]}`` list. A
    missing report, an unreported change, a change outside the scope, a
    reported change that did not happen, or an expected change that was
    neither made nor reported as skipped all fail the check.
    """
    spec = spec or {}
    if not isinstance(spec, dict):
        raise ValueError("job spec must be an object")
    changed = _string_list(list(changed_paths or ()), "changed paths")
    if report is None:
        return {
            "ok": False, "reason": "missing skipped-work report",
            "unreported_changes": changed, "unreported_skips": [],
            "out_of_scope": [], "phantom_changes": [],
        }
    if not isinstance(report, dict):
        raise ValueError("skipped-work report must be an object")
    reported_changed = _string_list(report.get("changed"), "report changed")
    reported_skipped = _string_list(report.get("skipped"), "report skipped")
    scope = _string_list(spec.get("files_in_scope"), "spec files_in_scope")
    expected = _string_list(
        spec.get("expected_changes"), "spec expected_changes",
    )

    def in_scope(path):
        return not scope or any(
            path == prefix or path.startswith(prefix) for prefix in scope
        )

    unreported_changes = [path for path in changed if path not in reported_changed]
    phantom_changes = [path for path in reported_changed if path not in changed]
    out_of_scope = [path for path in changed if not in_scope(path)]
    unreported_skips = [
        path for path in expected
        if path not in changed and path not in reported_skipped
    ]
    return {
        "ok": not (unreported_changes or phantom_changes
                   or out_of_scope or unreported_skips),
        "unreported_changes": unreported_changes,
        "unreported_skips": unreported_skips,
        "out_of_scope": out_of_scope,
        "phantom_changes": phantom_changes,
    }


class Checker:
    """Config-bound checker used by the pipeline and the policy gate."""

    def __init__(self, config=None, register=None, outcome_log=None,
                 min_samples=None):
        settings = checker_config(config)
        self.round_limit = settings["retry_rounds"]
        self.pass_confidence = settings["pass_confidence"]
        self._register = register
        self._outcome_log = outcome_log
        if min_samples is not None and (
            not isinstance(min_samples, int) or isinstance(min_samples, bool)
            or min_samples < 1
        ):
            raise ValueError("min_samples must be a positive integer")
        self._min_samples = min_samples

    def record_outcome(self, *, score, lane, job_type, outcome, logit=None):
        """Record one scored result's later outcome in the outcome log."""
        if self._outcome_log is None:
            return None
        return self._outcome_log.record(
            score=score, lane=lane, job_type=job_type, outcome=outcome,
            logit=logit,
        )

    def calibration(self, lane, job_type):
        """Calibration summary for a lane + job type, or None without a log."""
        if self._outcome_log is None:
            return None
        from .calibration import DEFAULT_MIN_SAMPLES, calibration_for
        return calibration_for(
            self._outcome_log.records(), lane, job_type,
            min_samples=self._min_samples or DEFAULT_MIN_SAMPLES,
            default_pass=self.pass_confidence,
        )

    def calibrated_gate_decision(self, *, score, lane, job_type,
                                 gate_checks_green, logit=None):
        """Gate decision on calibrated cutoffs; falls back to the fixed
        cutoff (never passes alone) when no outcome log is configured."""
        if self._outcome_log is None:
            # Without calibration data a lane is UNDECIDED: it cannot pass
            # on its own when a calibrated decision was requested.
            return {
                "action": "escalate",
                "reason": ("gate checks not green" if not gate_checks_green
                           else "lane UNDECIDED: no outcome log"),
                "next": stronger_lane(self._register, job_type, current=lane)
                or "micah",
                "calibration": None,
            }
        from .calibration import DEFAULT_MIN_SAMPLES, gate_decision
        return gate_decision(
            score=score, lane=lane, job_type=job_type,
            records=self._outcome_log.records(),
            gate_checks_green=gate_checks_green, register=self._register,
            min_samples=self._min_samples or DEFAULT_MIN_SAMPLES,
            default_pass=self.pass_confidence, logit=logit,
        )

    def run_loop(self, lanes):
        return run_check_loop(lanes, round_limit=self.round_limit)

    def collect_reviews(self, reviewers, subject):
        return collect_reviews(reviewers, subject)

    def confidence(self, deterministic_ok, reviews=None):
        return confidence(deterministic_ok, reviews)

    def stronger_lane(self, kind, *, current=None):
        return stronger_lane(self._register, kind, current=current)

    def resolve_tie(self, candidates, *, kind="code"):
        """Tie-break using this checker's outcome log for calibrated
        confidence (part ``calibrate``); lanes with no calibrated rate are
        UNDECIDED and rank below every calibrated lane."""
        def calibrated(candidate):
            if self._outcome_log is None:
                return candidate.get("calibrated_confidence")
            summary = self.calibration(candidate["lane"], kind)
            if summary is None or summary.get("status") != "CALIBRATED":
                return None
            return summary.get("calibrated_success_rate")

        return resolve_tie(
            candidates, self._register, kind=kind,
            calibrated_confidence=calibrated,
        )

    def check_skipped_work(self, spec, changed_paths, report):
        return check_skipped_work(spec, changed_paths, report)
