"""B30 reruns: reuse a step's stored result only when its input hash still
matches and its checks passed; record time/tokens saved on the ledger.
"""

from factory.step_cache import (
    StepResultCache,
    build_step_inputs,
    estimate_tokens,
    step_input_hash,
)


def _inputs(**overrides):
    base = dict(
        job={"text": "job", "spec": {"goal": "g"},
             "files_in_scope": ["a.py"]},
        step="one", step_number=1, code_before="", lane="primary",
        step_checks=[], best_of_n=1, platform="linux",
    )
    base.update(overrides)
    return build_step_inputs(**base)


def test_input_hash_is_stable_and_covers_every_input():
    assert step_input_hash(_inputs()) == step_input_hash(_inputs())
    variants = [
        _inputs(job={"text": "other", "spec": {"goal": "g"},
                     "files_in_scope": ["a.py"]}),
        _inputs(job={"text": "job", "spec": {"goal": "changed"},
                     "files_in_scope": ["a.py"]}),
        _inputs(job={"text": "job", "spec": {"goal": "g"},
                     "files_in_scope": ["b.py"]}),
        _inputs(step="two"),
        _inputs(code_before="def solved():\n    return 1\n"),
        _inputs(lane="other-lane"),
        _inputs(step_checks=[["python", "-c", "pass"]]),
        _inputs(best_of_n=2),
        _inputs(platform="windows"),
    ]
    base = step_input_hash(_inputs())
    assert all(step_input_hash(variant) != base for variant in variants)


def test_estimate_tokens_is_deterministic():
    assert estimate_tokens("") == 0
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("abcde", "abc") == 2


def test_cache_stores_only_passing_results():
    cache = StepResultCache()
    assert cache.put("h1", code="x = 1\n", checks={"ok": False, "error": "boom"},
                     seconds=1.0, tokens=10) is False
    assert cache.get("h1") is None
    assert cache.put("h1", code="x = 1\n", checks={"ok": True},
                     seconds=1.5, tokens=10) is True
    entry = cache.get("h1")
    assert entry["code"] == "x = 1\n"
    assert entry["seconds"] == 1.5 and entry["tokens"] == 10


def test_cache_never_reuses_a_failed_entry_written_by_hand():
    cache = StepResultCache()
    cache._memory["h2"] = {
        "code": "x = 2\n", "checks": {"ok": False, "error": "boom"},
        "passed": False, "seconds": 1.0, "tokens": 5,
    }
    assert cache.get("h2") is None


def test_file_backed_cache_survives_a_new_instance(tmp_path):
    path = str(tmp_path / "step-results.json")
    StepResultCache(path).put(
        "h3", code="x = 3\n", checks={"ok": True}, seconds=2.0, tokens=7)
    assert StepResultCache(path).get("h3")["code"] == "x = 3\n"


class CountingBot:
    def __init__(self):
        self.step_prompts = []
        self.plan_calls = 0

    def complete(self, prompt):
        if prompt.startswith("Plan only"):
            self.plan_calls += 1
            return "plan"
        if prompt.startswith("Fix this"):
            return "fix"
        self.step_prompts.append(prompt)
        return "def solved():\n    return 42"


def test_rerun_reuses_unchanged_steps_and_ledgers_savings(pipeline):
    bot = CountingBot()
    pipeline._chatbot = bot
    job = {"id": "rerun1", "text": "job", "steps": ["one", "two"]}
    first = pipeline.run(job)
    assert first["status"] == "packaged"
    assert len(bot.step_prompts) == 2
    assert first["rerun_savings"]["steps_reused"] == 0

    second = pipeline.run(dict(job))
    assert second["status"] == "packaged"
    assert len(bot.step_prompts) == 2, "no step should have rerun"
    assert second["artifact"]["code.py"] == first["artifact"]["code.py"]
    assert second["rerun_savings"]["steps_reused"] == 2
    assert second["rerun_savings"]["tokens_saved"] > 0
    assert second["proof"]["rerun_savings"] == second["rerun_savings"]
    states = pipeline._ledger.states("rerun1")
    assert states.count("step-reused") == 2
    savings = [entry["detail"] for entry in pipeline._ledger.entries("rerun1")
               if entry["state"] == "rerun-savings"]
    assert savings and "steps_reused=2" in savings[-1]
    assert "tokens_saved=" in savings[-1]
    assert "time_saved_s=" in savings[-1]
    reused = [proof for proof in second["proof"]["steps"] if proof.get("reused")]
    assert len(reused) == 2 and all(proof["input_hash"] for proof in reused)


def test_rerun_reruns_only_the_changed_step(pipeline):
    bot = CountingBot()
    pipeline._chatbot = bot
    pipeline.run({"id": "rerun2", "text": "job", "steps": ["one", "two"]})
    assert len(bot.step_prompts) == 2

    result = pipeline.run(
        {"id": "rerun2", "text": "job", "steps": ["one", "two changed"]})
    assert result["status"] == "packaged"
    assert len(bot.step_prompts) == 3, "only the changed step reruns"
    assert "Step 2:" in bot.step_prompts[-1]
    assert result["rerun_savings"]["steps_reused"] == 1


def test_changed_spec_or_lane_reruns_the_step(pipeline):
    bot = CountingBot()
    pipeline._chatbot = bot
    base = {"id": "rerun3", "text": "job", "steps": ["one"],
            "spec": {"goal": "alpha"},
            "result_report": {"changed": [], "skipped": []}}
    assert pipeline.run(dict(base))["status"] == "packaged"
    assert pipeline.run(dict(base))["rerun_savings"]["steps_reused"] == 1
    calls = len(bot.step_prompts)

    changed_spec = dict(base, spec={"goal": "beta"})
    assert pipeline.run(changed_spec)["rerun_savings"]["steps_reused"] == 0
    assert len(bot.step_prompts) == calls + 1

    changed_lane = dict(base, lane="other-lane")
    assert pipeline.run(changed_lane)["rerun_savings"]["steps_reused"] == 0
    assert len(bot.step_prompts) == calls + 2


def test_failed_step_is_never_cached_and_always_reruns(pipeline):
    class AlwaysFails:
        def __init__(self):
            self.calls = 0

        def complete(self, prompt):
            if prompt.startswith("Plan only"):
                return "plan"
            if prompt.startswith("Fix this"):
                return "fix"
            self.calls += 1
            return ("```python\ndef solved():\n"
                    "    raise RuntimeError('boom')\n```\n")

    bot = AlwaysFails()
    pipeline._chatbot = bot
    job = {"id": "rerun-fail", "text": "job", "steps": ["one"]}
    assert pipeline.run(dict(job))["status"] == "failed"
    first_calls = bot.calls
    assert first_calls > 0
    assert pipeline.run(dict(job))["status"] == "failed"
    assert bot.calls > first_calls, "a failed step must rerun, never reuse"
    assert "step-reused" not in pipeline._ledger.states("rerun-fail")
    assert pipeline._step_cache.snapshot() == {}
