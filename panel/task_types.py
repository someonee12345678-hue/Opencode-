"""Capability-map task types and measured eligibility, not a difficulty score.

See research/architecture/CAPABILITY_MAP_2026-12.md sections 1.1, 2.1, 2.5,
6 and 7. Operational ability cells and published proxies are not certification.
"""
from math import isfinite

TASK_TYPES = frozenset("T%d" % n for n in range(1, 13))
DEFAULT_TYPES = {"chat": "T12", "code": "T9", "scrape": "T2",
                 "health": "T11", "control": "T11", "report": "T6"}
TIER_ORDER = {"cheap": 0, "standard": 1, "frontier": 2}


def task_type(job):
    explicit = job.get("task_type")
    if "task_type" in job:
        if not isinstance(explicit, str) or explicit not in TASK_TYPES:
            raise ValueError("invalid task_type; expected T1–T12")
        return explicit
    # Legacy envelopes have coarse kinds only. Never infer from private text.
    payload = job.get("payload")
    action = payload.get("action") if isinstance(payload, dict) else None
    if action == "critic_review":
        return "T10"
    if action == "conversation_critic":
        return "T7"
    kind = job.get("kind", "code")
    return DEFAULT_TYPES.get(kind, "T9") if isinstance(kind, str) else "T9"


def validate_capability_profile(profile):
    """Validate the existing #798 capability-profile format, not a new score."""
    import re
    if not isinstance(profile, dict) or profile.get("bars_version") != "v0":
        raise ValueError("capability profile must name the supported bars version")
    evidence = profile.get("measured")
    if not isinstance(evidence, dict) or set(evidence) - TASK_TYPES:
        raise ValueError("measured evidence must map T1–T12 to certification")
    for entry in evidence.values():
        if not isinstance(entry, dict):
            raise ValueError("invalid task measurement")
        score = entry.get("score")
        if (type(score) not in (int, float) or not isfinite(score) or not 0 < score <= 1):
            raise ValueError("invalid measured task score")
        run = entry.get("run_id")
        if not isinstance(run, str) or not re.fullmatch(r"CERT-[A-Za-z0-9_.-]+", run):
            raise ValueError("measured task requires a certification run ID")
        if type(entry.get("hard_gates_passed")) is not bool:
            raise ValueError("hard gate result must be boolean")


def measured_score(lane, task):
    """Return only a current measured score with explicitly green hard gates."""
    if lane.get("tested") != "tested":
        return None
    profile = lane.get("capability_profile")
    try:
        validate_capability_profile(profile)
    except (TypeError, ValueError):
        return None
    item = profile["measured"].get(task)
    if item is None or item["hard_gates_passed"] is not True:
        return None
    return item["score"]


def task_eligible(lane, task, roster):
    score = measured_score(lane, task)
    if score is None:
        return False
    scores = [value for other in roster
              if (value := measured_score(other, task)) is not None]
    return bool(scores) and score >= .95 * max(scores)


def tier_rank(lane):
    return TIER_ORDER.get(lane.get("tier"), len(TIER_ORDER))
