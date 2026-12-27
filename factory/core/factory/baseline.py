"""Single-lane baseline: multi-lane setups must earn their keep (B28).

Rule 4 of part ``spec``: any multi-lane setup (helpers, parallel
attempts, extra reviewers) is kept only if it beats one lane alone on
the same sample jobs on this setup. Every added lane costs tokens and
adds a place to fail, so "about the same" is not enough.

``run_baseline_comparison`` runs the same sample jobs twice through the
same checks — once with the single lane alone, once with the multi-lane
setup — and aggregates score, tokens and time for both runs. The
verdict is:

- ``KEEP`` — the multi-lane setup's mean score is strictly higher;
- ``DROP`` — it is not (equal scores included: it did not beat the
  baseline);
- ``UNDECIDED`` — fewer than ``min_jobs`` sample jobs ran, so there is
  not enough evidence to tell.

``record_comparison`` writes both runs and the verdict into the
capability register (``panel.register.LaneScoreStore``), so the register
shows what each setup costs and whether it stays.
"""

MIN_BASELINE_JOBS = 5

_MEASURE_FIELDS = ("score", "tokens", "seconds")


def _run_jobs(jobs, runner):
    if not callable(runner):
        raise ValueError("runner must be callable")
    totals = {"score": 0.0, "tokens": 0, "seconds": 0.0}
    count = 0
    for job in jobs:
        result = runner(job)
        if not isinstance(result, dict):
            raise ValueError("runner must return a result object")
        for field in _MEASURE_FIELDS:
            value = result.get(field)
            if (isinstance(value, bool)
                    or not isinstance(value, (int, float)) or value < 0):
                raise ValueError(f"runner result needs a nonnegative {field}")
        if not 0.0 <= result["score"] <= 1.0:
            raise ValueError("runner score must be between 0 and 1")
        totals["score"] += float(result["score"])
        totals["tokens"] += result["tokens"]
        totals["seconds"] += float(result["seconds"])
        count += 1
    if count:
        totals["score"] = round(totals["score"] / count, 4)
    totals["jobs"] = count
    return totals


def run_baseline_comparison(sample_jobs, single_lane_runner,
                            multi_lane_runner, *, min_jobs=MIN_BASELINE_JOBS):
    """Run the same jobs single-lane and multi-lane; return both
    aggregates and the KEEP / DROP / UNDECIDED verdict."""
    if (not isinstance(min_jobs, int) or isinstance(min_jobs, bool)
            or min_jobs < 1):
        raise ValueError("min_jobs must be a positive integer")
    jobs = list(sample_jobs or ())
    single = _run_jobs(jobs, single_lane_runner)
    multi = _run_jobs(jobs, multi_lane_runner)
    if single["jobs"] < min_jobs:
        verdict = "UNDECIDED"
    elif multi["score"] > single["score"]:
        verdict = "KEEP"
    else:
        verdict = "DROP"
    return {"verdict": verdict, "single": single, "multi": multi,
            "min_jobs": min_jobs}


def record_comparison(store, setup, kind, comparison):
    """Record one baseline comparison in the capability register.

    ``store`` is the panel ``LaneScoreStore`` (duck-typed: anything with
    ``record_setup_comparison``). Returns the stored record.
    """
    if not isinstance(setup, str) or not setup:
        raise ValueError("setup name is required")
    if not isinstance(comparison, dict) or comparison.get("verdict") not in {
            "KEEP", "DROP", "UNDECIDED"}:
        raise ValueError("comparison must carry a KEEP/DROP/UNDECIDED verdict")
    return store.record_setup_comparison(
        setup, kind,
        verdict=comparison["verdict"],
        single=comparison["single"], multi=comparison["multi"],
    )
