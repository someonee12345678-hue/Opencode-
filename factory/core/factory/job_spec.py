"""A job spec the factory checks: plan coverage and locked tests.

A spec declares the goal, the acceptance criteria, the files in scope,
the locked tests and the per-lane limits for one job.

- **Plan check before code:** ``check_plan`` verifies the written plan
  covers every acceptance criterion before the generate stage runs. A
  criterion is covered when every significant word of it (four letters
  or more) appears in the plan.
- **Locked tests:** test files named in the spec are hashed at spec
  time (``capture_locked_hashes``). ``verify_locked_tests`` fails when a
  result changed or removed one, and ``locked_tests_in_paths`` catches a
  diff that touches one.
- **Merge-readiness measure:** ``record_merge_outcome`` records whether
  a pull request that was marked ready later merged with no fix rounds,
  into the shared lane score store, so the panel Usage screen can show
  the clean-merge rate per lane.
- **Hand-off cap (B28 part ``spec``, rule 2):** a job may change hands at
  most ``DEFAULT_HANDOFF_CAP`` times (lane fallback, reassignment, help
  that takes over). The cap lives in the spec's lane limits as
  ``max_handoffs`` — per lane, or under the ``"*"`` key for every lane —
  and defaults to 3. At the cap the shared job record sends the job to
  the normal fallback once and marks it stalled; it is never passed
  round again. (Help *requests* keep their own separate cap of 2.)
- **Tie-break (rule 3):** disagreements between lanes are settled by the
  one fixed order in ``factory.checker.TIE_BREAK_ORDER`` — deterministic
  checks, locked tests, calibrated confidence, lane rank — exposed here
  as ``JobSpec.resolve_disagreement``. Never random, never an average of
  two different answers.
"""

import hashlib
import re

_WORD = re.compile(r"[a-z0-9]+")

DEFAULT_HANDOFF_CAP = 3
HANDOFF_LIMIT_KEY = "max_handoffs"


def _string_list(value, field):
    if value is None:
        return []
    if not isinstance(value, (list, tuple)) or any(
        not isinstance(item, str) or not item for item in value
    ):
        raise ValueError(f"{field} must be a list of nonempty strings")
    return list(value)


def _hash(content):
    if isinstance(content, str):
        content = content.encode("utf-8")
    if not isinstance(content, (bytes, bytearray)):
        raise ValueError("locked test content must be text or bytes")
    return hashlib.sha256(bytes(content)).hexdigest()


def _significant_words(text):
    return {word for word in _WORD.findall(text.lower()) if len(word) >= 4}


class JobSpec:
    """The checked shape of one job: what done means before work starts."""

    def __init__(self, goal, acceptance_criteria=(), files_in_scope=(),
                 locked_tests=(), lane_limits=None, locked_test_hashes=None):
        if not isinstance(goal, str) or not goal:
            raise ValueError("job spec goal must be a nonempty string")
        self.goal = goal
        self.acceptance_criteria = _string_list(
            acceptance_criteria, "acceptance_criteria",
        )
        self.files_in_scope = _string_list(files_in_scope, "files_in_scope")
        self.locked_tests = _string_list(locked_tests, "locked_tests")
        self.lane_limits = self._lane_limits(lane_limits)
        self.locked_test_hashes = dict(locked_test_hashes or {})

    @staticmethod
    def _lane_limits(lane_limits):
        if lane_limits is None:
            return {}
        if not isinstance(lane_limits, dict):
            raise ValueError("lane_limits must be an object")
        result = {}
        for lane, limits in lane_limits.items():
            if not isinstance(lane, str) or not lane or not isinstance(limits, dict):
                raise ValueError("lane_limits must map lane names to objects")
            for key, value in limits.items():
                if (not isinstance(key, str) or not key
                        or not isinstance(value, int) or isinstance(value, bool)
                        or value < 0):
                    raise ValueError("lane limit values must be nonnegative integers")
            result[lane] = dict(limits)
        return result

    @classmethod
    def from_dict(cls, value):
        if not isinstance(value, dict):
            raise ValueError("job spec must be an object")
        if set(value) - {
            "goal", "acceptance_criteria", "files_in_scope", "locked_tests",
            "lane_limits", "locked_test_hashes",
        }:
            raise ValueError("unknown job spec fields")
        hashes = value.get("locked_test_hashes") or {}
        if not isinstance(hashes, dict) or any(
            not isinstance(path, str) or not isinstance(digest, str)
            for path, digest in hashes.items()
        ):
            raise ValueError("locked_test_hashes must map paths to digests")
        return cls(
            value.get("goal"),
            value.get("acceptance_criteria", ()),
            value.get("files_in_scope", ()),
            value.get("locked_tests", ()),
            value.get("lane_limits"),
            hashes,
        )

    def to_dict(self):
        value = {
            "goal": self.goal,
            "acceptance_criteria": list(self.acceptance_criteria),
            "files_in_scope": list(self.files_in_scope),
            "locked_tests": list(self.locked_tests),
            "lane_limits": {
                lane: dict(limits) for lane, limits in self.lane_limits.items()
            },
        }
        if self.locked_test_hashes:
            value["locked_test_hashes"] = dict(self.locked_test_hashes)
        return value

    def lane_limit(self, lane, key, default=None):
        return self.lane_limits.get(lane, {}).get(key, default)

    def handoff_cap(self, lane=None):
        """Hand-off cap for a lane: its own ``max_handoffs`` lane limit,
        else the ``"*"`` lane limit, else ``DEFAULT_HANDOFF_CAP`` (3)."""
        for key in (lane, "*"):
            if key is not None:
                value = self.lane_limits.get(key, {}).get(HANDOFF_LIMIT_KEY)
                if value is not None:
                    return value
        return DEFAULT_HANDOFF_CAP

    @staticmethod
    def resolve_disagreement(candidates, register=None, *, kind="code",
                             calibrated_confidence=None):
        """Settle parallel attempts / split reviewers by the fixed
        tie-break order (see ``factory.checker.resolve_tie``)."""
        from .checker import resolve_tie

        return resolve_tie(
            candidates, register, kind=kind,
            calibrated_confidence=calibrated_confidence,
        )

    def check_plan(self, plan_text):
        """Fail until the plan covers every acceptance criterion."""
        if not isinstance(plan_text, str):
            raise ValueError("plan must be text")
        plan_words = _significant_words(plan_text)
        normalized_plan = " ".join(plan_text.lower().split())
        uncovered = []
        for criterion in self.acceptance_criteria:
            words = _significant_words(criterion)
            if words:
                covered = words <= plan_words
            else:
                covered = " ".join(criterion.lower().split()) in normalized_plan
            if not covered:
                uncovered.append(criterion)
        return {"ok": not uncovered, "uncovered": uncovered}

    def capture_locked_hashes(self, read_file):
        """Hash every locked test now; a missing one is a spec error."""
        hashes = {}
        for path in self.locked_tests:
            content = read_file(path)
            if content is None:
                raise ValueError(f"locked test not found at spec time: {path}")
            hashes[path] = _hash(content)
        self.locked_test_hashes = hashes
        return dict(hashes)

    def verify_locked_tests(self, read_file):
        """Compare the locked tests on disk with the spec-time hashes."""
        if not self.locked_test_hashes:
            raise ValueError("locked test hashes have not been captured")
        changed, missing = [], []
        for path, digest in self.locked_test_hashes.items():
            content = read_file(path)
            if content is None:
                missing.append(path)
            elif _hash(content) != digest:
                changed.append(path)
        return {
            "ok": not changed and not missing,
            "changed": changed, "missing": missing,
        }

    def locked_tests_in_paths(self, changed_paths):
        """Locked tests a diff touches, by exact path."""
        changed = set(changed_paths or ())
        return [path for path in self.locked_tests if path in changed]


def record_merge_outcome(score_store, lane, *, marked_ready, merged,
                         fix_rounds):
    """Record one marked-ready PR outcome in the lane score store.

    Only PRs that were marked ready count toward the measure. A clean
    outcome is a merge with zero fix rounds. Returns True when the
    outcome was recorded.
    """
    if not isinstance(marked_ready, bool) or not isinstance(merged, bool):
        raise ValueError("marked_ready and merged must be booleans")
    if not isinstance(fix_rounds, int) or isinstance(fix_rounds, bool) or fix_rounds < 0:
        raise ValueError("fix_rounds must be a nonnegative integer")
    if not marked_ready:
        return False
    score_store.record_merge_readiness(
        lane, merged_without_fix_rounds=bool(merged and fix_rounds == 0),
    )
    return True
