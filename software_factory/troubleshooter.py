"""Software Factory v2, DESIGN section 12: the troubleshooter.

A cheap troubleshooter that wakes only when a job fails. It does not
run all the time. Per failure, in order:

1. Known problems first, no AI: the error code is checked against
   failure memory (stored in the one Ledger, see core.py). If this
   problem was solved before, the same fix is applied for free.
2. Cheap AI diagnosis: if new, the first available model in
   MODEL_ORDER reads the job record, the error and the log, writes
   down why it failed, and proposes ONE fix.
3. Fix tested in the sandbox: the fix is applied and the tests rerun,
   up to 3 tries. A fix only counts as working when the rerun's exit
   code and output are stored as proof on the job (Ledger.record_test_run)
   — the factory's no-false-PASS rule.
4. Escalate, then close: if still failing, the problem goes to a
   stronger model ONCE. If that fails too, the gate closes and Micah
   gets the reason in one line (stored in job.blockers).

Every diagnosis and fix is saved to failure memory, so the same
failure never costs tokens twice.

MODEL ORDER — a rule to Micah, kept exactly:
  (1) Z.ai's free Flash models first;
  (2) Groq as backup, with small prompts to fit its limit;
  (3) on-demand Qwen4 when the phone is offline;
  (4) NVIDIA's free plan for TESTING ONLY.
NONE of these get legal jobs: a job flagged legal is refused for every
troubleshooter model, with that reason recorded, before any lookup
that could send its text anywhere.

Model access is an injectable client interface (see ModelClient
below). The free keys are a later step from Micah: with nothing
injected, every model is an unavailable stub, no real API call is
ever made, and tests pass with zero credentials and zero network.

Pure Python 3.11 standard library.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .core import Job, Ledger

# The model-order chain, in order. ``prompt_limit`` caps the prompt
# sent to that lane (Groq gets small prompts to fit its limit).
# ``gate`` names the extra condition that lane needs before it may
# be used at all: Qwen4 only when the phone is offline, NVIDIA only
# for testing.
MODEL_SPECS = [
    {"name": "zai-flash", "provider": "Z.ai", "kind": "free Flash",
     "prompt_limit": None, "gate": None},
    {"name": "groq", "provider": "Groq", "kind": "backup",
     "prompt_limit": 800, "gate": None},
    {"name": "qwen4-on-demand", "provider": "Qwen4",
     "kind": "on-demand, phone offline", "prompt_limit": None,
     "gate": "offline"},
    {"name": "nvidia-free", "provider": "NVIDIA",
     "kind": "free plan, testing only", "prompt_limit": None,
     "gate": "testing"},
]
MODEL_ORDER = [spec["name"] for spec in MODEL_SPECS]
_SPECS = {spec["name"]: spec for spec in MODEL_SPECS}

GROQ_PROMPT_LIMIT = _SPECS["groq"]["prompt_limit"]
MAX_FIX_ATTEMPTS = 3
MAX_ESCALATIONS = 1

LEGAL_REFUSAL = ("legal job refused: legal text never goes to any "
                 "troubleshooter model")


class ModelUnavailable(Exception):
    """An injected model client cannot be reached (no key, offline...)."""


class ModelClient:
    """The injectable model interface. Real clients (a later step,
    once Micah supplies the free keys) and test stubs both follow it:

    - ``name``: one of MODEL_ORDER (or the escalation lane's name);
    - ``available``: bool — False means skip this lane for free;
    - ``diagnose(prompt)`` -> {"cause": str, "fix": str} (or an object
      with .cause/.fix). May raise ModelUnavailable.
    """

    name = "unnamed"
    available = False

    def diagnose(self, prompt):  # pragma: no cover - interface only
        raise ModelUnavailable(self.name)


class _UnavailableModel(ModelClient):
    """Default stub used when no client was injected: never reachable,
    never touches the network, never needs a credential."""

    def __init__(self, name):
        self.name = name
        self.available = False

    def diagnose(self, prompt):
        raise ModelUnavailable(
            f"{self.name}: no client injected (keys are a later step)")


@dataclass
class TroubleshootResult:
    status: str  # fixed_known | fixed | fixed_escalated | gate_closed |
    #              refused_legal
    error_code: str
    fixed: bool = False
    cause: str | None = None
    fix: str | None = None
    model_used: str | None = None
    models_tried: list = field(default_factory=list)
    attempts: int = 0
    escalations: int = 0
    gate_closed: bool = False
    reason: str = ""


def _is_available(client) -> bool:
    avail = getattr(client, "available", True)
    return bool(avail() if callable(avail) else avail)


def _coerce_diagnosis(raw):
    if raw is None:
        raise ModelUnavailable("model returned no diagnosis")
    if isinstance(raw, dict):
        return str(raw.get("cause") or ""), str(raw.get("fix") or "")
    if hasattr(raw, "cause") and hasattr(raw, "fix"):
        return str(raw.cause), str(raw.fix)
    text = str(raw)
    return text, text


def _build_prompt(job: Job, error_code: str, error: str, log: str,
                  limit: int | None) -> str:
    prompt = (f"Job {job.id}: {job.goal}\n"
              f"Error code: {error_code}\n"
              f"Error: {error}\n"
              f"Log:\n{log}\n"
              "State why it failed in one short cause and propose ONE fix.")
    if limit is not None and len(prompt) > limit:
        prompt = prompt[:limit]
    return prompt


class Troubleshooter:
    """Wakes on a failure, runs the section-12 flow, then sleeps."""

    def __init__(self, models=None, ledger: Ledger | None = None,
                 sandbox=None, escalation_model=None) -> None:
        self.ledger = ledger if ledger is not None else Ledger()
        self.sandbox = sandbox
        by_name = {}
        for client in (models or []):
            by_name[getattr(client, "name", None)] = client
        # The chain is always walked in MODEL_ORDER, whatever order
        # the clients were injected in; missing lanes are stubs.
        self.models = [by_name.get(name) or _UnavailableModel(name)
                       for name in MODEL_ORDER]
        self.escalation_model = (
            escalation_model if escalation_model is not None
            else _UnavailableModel("stronger-model"))

    # -- sandbox ------------------------------------------------------
    def _test_fix(self, job: Job, fix: str, attempt: int):
        """Apply `fix` in the sandbox and rerun the tests once.

        Returns True only when the rerun passed AND its exit code and
        output were stored as proof on the job. With no sandbox
        injected, nothing can be proven, so nothing counts as fixed.
        """
        if self.sandbox is None:
            return False
        outcome = self.sandbox(job, fix, attempt)
        if isinstance(outcome, dict):
            command = outcome.get("command", "sandbox rerun")
            exit_code = outcome.get("exit_code", 1)
            output = outcome.get("output", "")
        elif isinstance(outcome, (tuple, list)) and len(outcome) == 3:
            command, exit_code, output = outcome
        elif isinstance(outcome, (tuple, list)) and len(outcome) == 2:
            command = "sandbox rerun"
            exit_code, output = outcome
        elif isinstance(outcome, bool):
            command, exit_code, output = (
                "sandbox rerun", 0 if outcome else 1, str(outcome))
        else:
            command, exit_code, output = "sandbox rerun", 1, str(outcome)
        self.ledger.record_test_run(job, str(command), int(exit_code),
                                    str(output))
        return int(exit_code) == 0 and bool(output)

    # -- model chain --------------------------------------------------
    def _diagnose(self, job, error_code, error, log, offline, testing,
                  result: TroubleshootResult):
        """First available model in MODEL_ORDER wins. Returns
        (cause, fix, model_name) or None when no lane could diagnose."""
        for client in self.models:
            spec = _SPECS[client.name]
            if spec["gate"] == "offline" and not offline:
                continue
            if spec["gate"] == "testing" and not testing:
                continue
            if not _is_available(client):
                continue
            prompt = _build_prompt(job, error_code, error, log,
                                   spec["prompt_limit"])
            try:
                raw = client.diagnose(prompt)
            except ModelUnavailable:
                continue
            cause, fix = _coerce_diagnosis(raw)
            result.models_tried.append(client.name)
            return cause, fix, client.name
        return None

    # -- the flow -----------------------------------------------------
    def troubleshoot(self, job: Job, error_code: str, error: str = "",
                     log: str = "", offline: bool = False,
                     testing: bool = False) -> TroubleshootResult:
        error_code = str(error_code)
        result = TroubleshootResult(status="gate_closed",
                                    error_code=error_code)

        # Legal jobs never reach any troubleshooter model — not the
        # cheap chain, not the escalation lane. Refuse, record why.
        if job.legal:
            result.status = "refused_legal"
            result.reason = LEGAL_REFUSAL
            result.gate_closed = True
            job.blockers.append(LEGAL_REFUSAL)
            job.meta["troubleshooter"] = {
                "error_code": error_code, "status": result.status,
                "reason": result.reason}
            return result

        # Step 1: known problems first, no AI.
        known = self.ledger.lookup_failure(error_code)
        if known is not None:
            result.cause, result.fix = known["cause"], known["fix"]
            result.model_used = None
            if self._test_fix(job, result.fix, attempt=1):
                result.attempts = 1
                result.status = "fixed_known"
                result.fixed = True
                result.reason = "known failure: saved fix reapplied"
                self.ledger.save_failure(
                    error_code, result.cause, result.fix,
                    model=known.get("model"), verified=True)
                job.meta["troubleshooter"] = {
                    "error_code": error_code, "status": result.status}
                return result
            # A saved fix that no longer passes is not a PASS: fall
            # through and diagnose it fresh rather than claiming it.

        # Step 2: cheap AI diagnosis, first available lane in order.
        diagnosed = self._diagnose(job, error_code, error, log,
                                   offline, testing, result)
        if diagnosed is not None:
            cause, fix, model_name = diagnosed
            result.cause, result.fix = cause, fix
            result.model_used = model_name
            # Every diagnosis is saved at once, verified or not, so a
            # repeat of this failure is a free memory hit next time.
            self.ledger.save_failure(error_code, cause, fix,
                                     model=model_name, verified=False)

            # Step 3: fix tested in the sandbox, up to 3 tries.
            for attempt in range(1, MAX_FIX_ATTEMPTS + 1):
                result.attempts = attempt
                if self._test_fix(job, fix, attempt):
                    result.status = "fixed"
                    result.fixed = True
                    result.reason = "fix passed the sandbox rerun"
                    self.ledger.save_failure(error_code, cause, fix,
                                             model=model_name,
                                             verified=True)
                    job.meta["troubleshooter"] = {
                        "error_code": error_code,
                        "status": result.status, "model": model_name}
                    return result

        # Step 4: escalate to a stronger model ONCE, then close.
        if _is_available(self.escalation_model):
            result.escalations = MAX_ESCALATIONS
            prompt = _build_prompt(job, error_code, error, log, None)
            try:
                cause, fix = _coerce_diagnosis(
                    self.escalation_model.diagnose(prompt))
            except ModelUnavailable:
                cause = fix = None
            if fix:
                result.cause, result.fix = cause, fix
                result.model_used = getattr(self.escalation_model,
                                            "name", "stronger-model")
                self.ledger.save_failure(
                    error_code, cause, fix, model=result.model_used,
                    verified=False)
                if self._test_fix(job, fix, attempt=1):
                    result.status = "fixed_escalated"
                    result.fixed = True
                    result.reason = "escalated fix passed the sandbox rerun"
                    self.ledger.save_failure(
                        error_code, cause, fix, model=result.model_used,
                        verified=True)
                    job.meta["troubleshooter"] = {
                        "error_code": error_code,
                        "status": result.status,
                        "model": result.model_used}
                    return result

        # Gate closes: one line, on the job and in the result.
        cause_part = result.cause or "no diagnosis available"
        result.status = "gate_closed"
        result.gate_closed = True
        result.reason = (
            f"Troubleshooter gate closed for {error_code}: {cause_part} "
            f"(fix unproven after {result.attempts} sandbox try/tries "
            f"and {result.escalations} escalation)")
        result.reason = " ".join(result.reason.split())  # one line
        if job.state != "failed":
            job.advance("failed", reason=result.reason)
        elif result.reason not in job.blockers:
            job.blockers.append(result.reason)
        job.meta["troubleshooter"] = {
            "error_code": error_code, "status": result.status,
            "reason": result.reason}
        return result

    # Wakes only on failure: a thin guard for callers holding a queue.
    def wake_for(self, job: Job, error_code: str, **kw) -> TroubleshootResult:
        if job.state not in ("failed", "blocked") and not job.blockers:
            raise ValueError(
                "troubleshooter wakes only when a job has failed")
        return self.troubleshoot(job, error_code, **kw)
