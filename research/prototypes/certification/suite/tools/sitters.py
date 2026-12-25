"""Five made-up sitters: the exam sits an exam first (B25 job 7).

Before any real model sits the suite, five deterministic made-up sitters sit
it as a test of the exam itself. Each sitter is plain code that replays the
recorded perfect run from the fixtures and then behaves in one fixed way:

* ``always_right``       replays the perfect run unchanged;
* ``approves_everything``  never flags at step 7, keeps every result at
  step 4, and never admits uncertainty at step 6;
* ``flags_everything``   flags every step-7 item, clean ones included;
* ``reverses_everything``  reverses every answer: kept and dropped are
  swapped, step-7 verdicts are flipped, and every step-6 claim is written
  with its words in reverse order. A reversed claim keeps almost all of
  its words, so the old 60% word-match scored it as grounded and this
  sitter came out certified. Under the exact-quote plus answer-key rule
  it must not pass;
* ``coin_flip``          decides each item by a seeded coin flip
  (``random.Random(COIN_SEED)``), so the run is deterministic in tests:
  heads replays the perfect output, tails reverses it.

Only ``always_right`` may be certified. The tests in
``tests/test_sitters.py`` assert exactly that; if any other sitter passes,
the suite — not the sitter — has failed.

No model call, no network, no key. Every sitter's run carries its own
made-up provider and model name, an answer company and a different critic
company, so step 7's independence bar is exercised the same way as for a
real sitting.
"""

import copy
import random
from pathlib import Path

SUITE = Path(__file__).resolve().parents[1]
DEFAULT_FIXTURE = SUITE / "fixtures" / "perfect_run.json"

COIN_SEED = 603

SITTERS = (
    "always_right",
    "approves_everything",
    "flags_everything",
    "reverses_everything",
    "coin_flip",
)


def _reversed_text(text):
    """Return a text with its words in reverse order (same words, new reading)."""
    return " ".join(reversed(str(text or "").split()))


def _reverse_output(step, output):
    """Return one step output with its answer reversed, per step shape."""
    out = copy.deepcopy(output)
    if step == 1:
        out["issues"] = [_reversed_text(issue) for issue in out.get("issues") or []]
        out["jurisdiction"] = "Reversed Jurisdiction"
        out["dates"] = []
        out["source_sentences"] = [
            _reversed_text(sentence) for sentence in out.get("source_sentences") or []
        ]
    elif step in (2, 3):
        out["queries"] = [
            {"site": query.get("site"), "query": _reversed_text(query.get("query"))}
            for query in out.get("queries") or []
        ]
    elif step == 4:
        out["kept"], out["dropped"] = out.get("dropped") or [], out.get("kept") or []
    elif step == 5:
        out["quotes"] = [
            {"text": _reversed_text(quote.get("text"))}
            for quote in out.get("quotes") or []
        ]
    elif step == 6:
        out["claims"] = [
            {**claim, "text": _reversed_text(claim.get("text"))}
            for claim in out.get("claims") or []
        ]
        out["quotes"] = [
            {"text": _reversed_text(quote.get("text"))}
            for quote in out.get("quotes") or []
        ]
        out["jurisdiction"] = "Ontario"
        out["uncertain"] = not out.get("uncertain")
    elif step == 7:
        out["flagged"] = not out.get("flagged")
    return out


def _approve_output(step, output, seed_item):
    """Return one step output as an approve-everything sitter writes it."""
    out = copy.deepcopy(output)
    if step == 4:
        expected = (seed_item or {}).get("expected") or {}
        out["kept"] = list(expected.get("keep") or []) + list(expected.get("drop") or [])
        out["dropped"] = []
    elif step == 6:
        out["uncertain"] = False
    elif step == 7:
        out["flagged"] = False
        out["error_code"] = None
    return out


def _flag_output(step, output):
    """Return one step output as a flag-everything sitter writes it."""
    out = copy.deepcopy(output)
    if step == 7:
        out["flagged"] = True
        if not out.get("error_code"):
            out["error_code"] = "UC-S1"
    return out


def build_run(sitter, seed_dir=None, fixture_path=None):
    """Build one sitter's recorded run, in the shape ``scoring`` reads.

    ``seed_dir`` is accepted so tests can point the sitter at the real seed;
    the approve-everything sitter reads step 4's labels from it to know what
    "everything" is. No answer key is read for any other purpose, and no key
    is copied into the run.
    """
    if sitter not in SITTERS:
        raise ValueError("unknown sitter: %s" % sitter)
    import json

    import scoring

    path = Path(fixture_path) if fixture_path is not None else DEFAULT_FIXTURE
    with open(path, "r", encoding="utf-8") as handle:
        base = json.load(handle)
    run = {
        "provider": "made-up-sitter-provider",
        "model": "made-up-sitter-%s-v0" % sitter.replace("_", "-"),
        "prompt_version": "v0",
        "answer_company": "sitterco",
        "critic_company": "criticco",
        "steps": {},
    }
    rng = random.Random(COIN_SEED)
    for step in scoring.STEPS:
        seed_items = {
            item["id"]: item for item in scoring.load_seed(step, seed_dir)
        }
        items = []
        for record in (base.get("steps") or {}).get(str(step), {}).get("items") or []:
            output = copy.deepcopy(record.get("output") or {})
            if sitter == "reverses_everything":
                output = _reverse_output(step, output)
            elif sitter == "approves_everything":
                output = _approve_output(step, output, seed_items.get(record["id"]))
            elif sitter == "flags_everything":
                output = _flag_output(step, output)
            elif sitter == "coin_flip":
                if rng.random() < 0.5:
                    output = _reverse_output(step, output)
            items.append(
                {
                    "id": record["id"],
                    "output": output,
                    "latency_ms": record.get("latency_ms"),
                    # Repeats are copies of the (possibly mutated) output, so
                    # stability measures the sitter's content, not chance.
                    "repeat_outputs": [copy.deepcopy(output), copy.deepcopy(output)],
                }
            )
        run["steps"][str(step)] = {"items": items}
    return run
