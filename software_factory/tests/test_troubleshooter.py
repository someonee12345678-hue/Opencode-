"""Tests for the troubleshooter (DESIGN section 12).

Cheap, wakes only on failure: known problems first (no AI), then the
model-order chain, sandbox fix attempts (max 3), one escalation, then
the gate closes with a one-line reason. Every diagnosis and fix is
saved to failure memory so a repeat failure costs no tokens twice.

Zero credentials, zero network, made-up errors only, stub models only.
Stdlib only.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from software_factory.core import CLAUDE_LANE as CLAUDE, Job, Ledger  # noqa: E402
from software_factory.troubleshooter import (  # noqa: E402
    GROQ_PROMPT_LIMIT, MODEL_ORDER, Troubleshooter,
)


def make_job(**kw):
    base = dict(id="job-ts-1", goal="Build a made-up widget", lane=CLAUDE)
    base.update(kw)
    return Job(**base)


class StubModel:
    """Injectable model client: no credentials, no network, records calls."""

    def __init__(self, name, cause="made-up cause", fix="made-up fix",
                 available=True):
        self.name = name
        self.available = available
        self._cause = cause
        self._fix = fix
        self.prompts = []

    @property
    def calls(self):
        return len(self.prompts)

    def diagnose(self, prompt):
        self.prompts.append(prompt)
        return {"cause": self._cause, "fix": self._fix}


class StubSandbox:
    """Fix tester: fails `failures` times, then passes. Records attempts."""

    def __init__(self, failures=0):
        self.failures = failures
        self.attempts = []

    def __call__(self, job, fix, attempt):
        self.attempts.append((fix, attempt))
        if len(self.attempts) <= self.failures:
            return ("python -m unittest", 1, "FAILED (made-up)")
        return ("python -m unittest", 0, "OK (made-up)")


def chain(**overrides):
    """A full model-order chain of stubs, keyed by the design names."""
    models = {name: StubModel(name) for name in MODEL_ORDER}
    models.update(overrides)
    return [models[name] for name in MODEL_ORDER]


class TestKnownFailureFirst(unittest.TestCase):
    def test_known_failure_applies_saved_fix_with_zero_model_calls(self):
        ledger = Ledger()
        ledger.save_failure("E-MADEUP-1", cause="widget bolt loose",
                            fix="tighten the made-up bolt",
                            model="zai-flash", verified=True)
        models = chain()
        sandbox = StubSandbox(failures=0)
        ts = Troubleshooter(models=models, ledger=ledger, sandbox=sandbox)
        job = make_job()
        result = ts.troubleshoot(job, error_code="E-MADEUP-1",
                                 error="bolt loose", log="made-up log")
        self.assertEqual(result.status, "fixed_known")
        self.assertTrue(result.fixed)
        self.assertEqual(sum(m.calls for m in models), 0)
        self.assertEqual(sandbox.attempts[0][0], "tighten the made-up bolt")
        # The fix only counts because a real rerun's proof was stored.
        self.assertTrue(ledger.is_tested(job))
        self.assertEqual(job.proofs[-1]["exit_code"], 0)

    def test_saved_diagnosis_reused_on_repeat_failure(self):
        ledger = Ledger()
        models = chain()
        ts = Troubleshooter(models=models, ledger=ledger,
                            sandbox=StubSandbox(failures=0))
        first = ts.troubleshoot(make_job(id="j1"), error_code="E-REPEAT",
                                error="boom", log="log")
        self.assertEqual(first.status, "fixed")
        calls_after_first = sum(m.calls for m in models)
        self.assertEqual(calls_after_first, 1)
        second = ts.troubleshoot(make_job(id="j2"), error_code="E-REPEAT",
                                 error="boom again", log="log2")
        self.assertEqual(second.status, "fixed_known")
        self.assertEqual(sum(m.calls for m in models), calls_after_first)


class TestModelOrderChain(unittest.TestCase):
    def test_new_failure_goes_to_first_model_in_order(self):
        ledger = Ledger()
        models = chain()
        ts = Troubleshooter(models=models, ledger=ledger,
                            sandbox=StubSandbox(failures=0))
        result = ts.troubleshoot(make_job(), error_code="E-NEW",
                                 error="new boom", log="log")
        self.assertEqual(result.status, "fixed")
        self.assertEqual(result.model_used, "zai-flash")
        self.assertEqual(models[0].calls, 1)
        self.assertTrue(all(m.calls == 0 for m in models[1:]))
        # Diagnosis + fix saved to failure memory.
        entry = ledger.lookup_failure("E-NEW")
        self.assertIsNotNone(entry)
        self.assertTrue(entry["verified"])
        self.assertEqual(entry["fix"], "made-up fix")

    def test_flash_unavailable_falls_back_to_groq_with_small_prompt(self):
        ledger = Ledger()
        flash = StubModel("zai-flash", available=False)
        groq = StubModel("groq", cause="groq cause", fix="groq fix")
        models = chain(**{"zai-flash": flash, "groq": groq})
        ts = Troubleshooter(models=models, ledger=ledger,
                            sandbox=StubSandbox(failures=0))
        big_log = "x" * (GROQ_PROMPT_LIMIT * 4)
        result = ts.troubleshoot(make_job(), error_code="E-FALLBACK",
                                 error="boom", log=big_log)
        self.assertEqual(result.status, "fixed")
        self.assertEqual(result.model_used, "groq")
        self.assertEqual(flash.calls, 0)
        self.assertEqual(groq.calls, 1)
        self.assertLessEqual(len(groq.prompts[0]), GROQ_PROMPT_LIMIT)

    def test_nvidia_is_testing_only_and_skipped_for_normal_jobs(self):
        ledger = Ledger()
        models = chain(**{
            "zai-flash": StubModel("zai-flash", available=False),
            "groq": StubModel("groq", available=False),
            "qwen4-on-demand": StubModel("qwen4-on-demand", available=False),
            "nvidia-free": StubModel("nvidia-free"),
        })
        strong = StubModel("stronger-model", available=False)
        ts = Troubleshooter(models=models, ledger=ledger,
                            sandbox=StubSandbox(failures=0),
                            escalation_model=strong)
        result = ts.troubleshoot(make_job(), error_code="E-NVIDIA",
                                 error="boom", log="log")
        self.assertEqual(models[3].calls, 0)  # nvidia-free never called
        self.assertFalse(result.fixed)
        self.assertTrue(result.gate_closed)

    def test_qwen4_used_when_phone_offline_and_earlier_lanes_down(self):
        ledger = Ledger()
        qwen = StubModel("qwen4-on-demand", cause="q cause", fix="q fix")
        models = chain(**{
            "zai-flash": StubModel("zai-flash", available=False),
            "groq": StubModel("groq", available=False),
            "qwen4-on-demand": qwen,
        })
        ts = Troubleshooter(models=models, ledger=ledger,
                            sandbox=StubSandbox(failures=0))
        result = ts.troubleshoot(make_job(), error_code="E-OFFLINE",
                                 error="boom", log="log", offline=True)
        self.assertEqual(result.model_used, "qwen4-on-demand")
        self.assertEqual(qwen.calls, 1)


class TestLegalRefusal(unittest.TestCase):
    def test_legal_job_refused_for_every_model(self):
        ledger = Ledger()
        models = chain()
        strong = StubModel("stronger-model")
        ts = Troubleshooter(models=models, ledger=ledger,
                            sandbox=StubSandbox(failures=0),
                            escalation_model=strong)
        job = make_job(legal=True)
        result = ts.troubleshoot(job, error_code="E-LEGAL",
                                 error="contract boom", log="legal log",
                                 offline=True, testing=True)
        self.assertEqual(result.status, "refused_legal")
        self.assertFalse(result.fixed)
        self.assertEqual(sum(m.calls for m in models), 0)
        self.assertEqual(strong.calls, 0)
        self.assertIn("legal", result.reason.lower())
        self.assertTrue(any("legal" in b.lower() for b in job.blockers))


class TestFixLoopAndEscalation(unittest.TestCase):
    def test_fix_loop_stops_at_three_tries(self):
        ledger = Ledger()
        models = chain()
        sandbox = StubSandbox(failures=99)  # never passes
        strong = StubModel("stronger-model", available=False)
        ts = Troubleshooter(models=models, ledger=ledger, sandbox=sandbox,
                            escalation_model=strong)
        result = ts.troubleshoot(make_job(), error_code="E-LOOP",
                                 error="boom", log="log")
        # 3 cheap-fix attempts, then exactly 1 escalation attempt at most.
        cheap_attempts = [a for a in sandbox.attempts
                          if a[0] == "made-up fix"]
        self.assertEqual(len(cheap_attempts), 3)
        self.assertEqual(result.attempts, 3)
        self.assertFalse(result.fixed)

    def test_escalation_exactly_once_then_gate_closes_one_line(self):
        ledger = Ledger()
        models = chain()
        sandbox = StubSandbox(failures=99)
        strong = StubModel("stronger-model", cause="deep cause",
                           fix="strong fix")
        ts = Troubleshooter(models=models, ledger=ledger, sandbox=sandbox,
                            escalation_model=strong)
        job = make_job()
        result = ts.troubleshoot(job, error_code="E-ESC",
                                 error="boom", log="log")
        self.assertEqual(strong.calls, 1)
        self.assertEqual(result.escalations, 1)
        self.assertTrue(result.gate_closed)
        self.assertEqual(result.status, "gate_closed")
        self.assertEqual(job.state, "failed")
        # One line only, recorded on the job.
        self.assertNotIn("\n", result.reason)
        self.assertIn(result.reason, job.blockers)
        # The escalation diagnosis was saved too.
        self.assertIsNotNone(ledger.lookup_failure("E-ESC"))

    def test_escalation_fix_can_still_save_the_job(self):
        ledger = Ledger()
        models = chain()
        # Cheap fix fails its 3 tries; the stronger fix passes first try.
        calls = {"n": 0}

        def sandbox(job, fix, attempt):
            calls["n"] += 1
            if fix == "strong fix":
                return ("python -m unittest", 0, "OK (made-up)")
            return ("python -m unittest", 1, "FAILED (made-up)")

        strong = StubModel("stronger-model", cause="deep cause",
                           fix="strong fix")
        ts = Troubleshooter(models=models, ledger=ledger, sandbox=sandbox,
                            escalation_model=strong)
        result = ts.troubleshoot(make_job(), error_code="E-SAVED",
                                 error="boom", log="log")
        self.assertEqual(result.status, "fixed_escalated")
        self.assertTrue(result.fixed)
        self.assertEqual(result.escalations, 1)
        self.assertFalse(result.gate_closed)
        entry = ledger.lookup_failure("E-SAVED")
        self.assertEqual(entry["fix"], "strong fix")
        self.assertTrue(entry["verified"])


class TestNoCredentialsNeeded(unittest.TestCase):
    def test_default_troubleshooter_reaches_no_live_model(self):
        # With nothing injected, every model is an unavailable stub:
        # no network, no keys, and the gate closes honestly.
        ts = Troubleshooter(ledger=Ledger(), sandbox=StubSandbox())
        result = ts.troubleshoot(make_job(), error_code="E-NONE",
                                 error="boom", log="log")
        self.assertEqual(result.models_tried, [])
        self.assertTrue(result.gate_closed)
        self.assertFalse(result.fixed)


if __name__ == "__main__":
    unittest.main()
