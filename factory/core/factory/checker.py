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
"""

DEFAULT_ROUND_LIMIT = 3
DEFAULT_PASS_CONFIDENCE = 0.8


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

    def __init__(self, config=None, register=None):
        settings = checker_config(config)
        self.round_limit = settings["retry_rounds"]
        self.pass_confidence = settings["pass_confidence"]
        self._register = register

    def run_loop(self, lanes):
        return run_check_loop(lanes, round_limit=self.round_limit)

    def collect_reviews(self, reviewers, subject):
        return collect_reviews(reviewers, subject)

    def confidence(self, deterministic_ok, reviews=None):
        return confidence(deterministic_ok, reviews)

    def stronger_lane(self, kind, *, current=None):
        return stronger_lane(self._register, kind, current=current)

    def check_skipped_work(self, spec, changed_paths, report):
        return check_skipped_work(spec, changed_paths, report)
