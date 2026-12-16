"""Offline tests for bundle.py (a GitHub issue run through the harness). No key, no network."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import bundle  # noqa: E402
import harness.cli  # noqa: E402
import harness.verify  # noqa: E402
from harness.errors import QuotaExhausted  # noqa: E402
from harness.verify import Fetched  # noqa: E402
from test_harness import make, ok  # noqa: E402

BODY = """Job for Muse: bundle B9.

## Items
1. **Free agents**: which ones run with no prompts? See https://example.org/agents and https://example.org/limits.
2. **Pages**: how do others read script-heavy pages?
- just a bullet

## Sites
- https://example.org/agents
"""


def answer(text):
    return ok(json.dumps({"question": "q", "answer": text, "gaps": ["one gap"], "findings": [
        {"claim": "c", "source_url": "https://example.org/agents", "quote": "agents run unattended",
         "jurisdiction": "none", "confidence": "high"}]}))


def run_main(tmp, script, labels="", fail_fetch=False):
    h, t, _ = make(tmp, script)
    pages = {"https://example.org/agents": Fetched("https://example.org/agents", 200, "Most agents run unattended today."),
             "https://example.org/limits": Fetched("https://example.org/limits", 200, "Limits are 5 a minute.")}
    harness.cli._harness = lambda cfg: h
    harness.verify.http_fetch = (lambda u, *a: (_ for _ in ()).throw(OSError("down"))) if fail_fetch \
        else (lambda u, *a: pages[u])
    (tmp / "body.md").write_text(BODY)
    out = tmp / "out" / "9_GEMINI.md"
    code = bundle.main(["--issue", "9", "--title", "Muse bundle B9", "--body-file", str(tmp / "body.md"),
                        "--labels", labels, "--out", str(out)])
    return code, out, t


def test_extract_sources_dedupes_and_trims():
    assert bundle.extract_sources(BODY) == ["https://example.org/agents", "https://example.org/limits"]


def test_extract_questions_prefers_numbered_items():
    qs = bundle.extract_questions("Muse bundle B9", BODY)
    assert len(qs) == 2 and qs[0].startswith("Free agents")


def test_title_is_the_question_when_no_items():
    assert bundle.extract_questions("Research R30: free OCR tools", "see https://x.org") == ["free OCR tools"]


def test_private_data_is_never_sent(tmp_path):
    code, out, t = run_main(tmp_path, {}, labels="child-data")
    assert code == 5 and not out.exists() and t.calls == []


def test_two_questions_answered_with_tokens(tmp_path):
    code, out, t = run_main(tmp_path, {"gemini-3.8-flash": [answer("first"), answer("second")]})
    text = out.read_text()
    assert code == 2, code  # example.org is not on the trusted list, so the quotes need a person's look
    assert "needs_human_review" in text
    assert "Questions answered: 2 of 2" in text and "Tokens used: 300" in text
    assert "first" in text and "second" in text and "https://example.org/limits" in text
    assert all(c.use_search is False for c in t.calls)


def test_quota_stops_with_what_is_done(tmp_path):
    script = {"gemini-3.8-flash": [answer("first"), QuotaExhausted("rpd")]}
    code, out, _ = run_main(tmp_path, script)
    text = out.read_text()
    assert code == 3
    assert "Questions answered: 1 of 2" in text and "Not answered yet" in text and "midnight Pacific" in text


def test_no_readable_source_pages(tmp_path):
    code, out, t = run_main(tmp_path, {}, fail_fetch=True)
    assert code == 6 and t.calls == []


if __name__ == "__main__":
    import inspect
    failed = 0
    for name, fn in list(globals().items()):
        if not name.startswith("test_"):
            continue
        try:
            if "tmp_path" in inspect.signature(fn).parameters:
                with tempfile.TemporaryDirectory() as d:
                    fn(Path(d))
            else:
                fn()
            print(f"ok   {name}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"FAIL {name}: {type(e).__name__}: {e}")
    sys.exit(1 if failed else 0)
