"""Offline tests for critic.py. No key, no network."""
from __future__ import annotations

import io
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import critic  # noqa: E402
import spend  # noqa: E402
import harness.cli  # noqa: E402
import harness.verify  # noqa: E402
from harness.errors import QuotaExhausted  # noqa: E402
from harness.verify import Fetched, _pdf  # noqa: E402
from test_harness import make, ok  # noqa: E402

A, B = "https://example.org/a", "https://example.org/b"
PAGE = "Start. " + "x " * 4000 + "A dissent is not\n a precedent, except rarely. " + "y " * 4000 + "End."


def entry(i, link=A, words="a dissent is not a precedent"):
    return {"id": f"E{i}", "link": link, "words": words, "if": ["it is a dissent"], "then": "it isn't a precedent",
            "unless": [], "answer": "NO"}


def verdicts(*pairs):
    return ok(json.dumps({"verdicts": [{"id": i, "verdict": v, "reason": "r", "source_words": w} for i, v, w in pairs]}))


def run(tmp, entries, script, labels=""):
    h, t, _ = make(tmp, script)
    harness.cli._harness = lambda cfg: h
    harness.verify.http_fetch = lambda u, *a: Fetched(u, 200, PAGE) if u == A else Fetched(u, 403, "no")
    (tmp / "body.md").write_text(critic.MARK + "\n```json\n" + json.dumps(entries) + "\n```\n")
    out = tmp / "out.md"
    code = critic.main(["--issue", "1", "--body-file", str(tmp / "body.md"), "--labels", labels, "--out", str(out)])
    return code, out, t


def saved(out):
    return {v["id"]: v for v in json.loads(out.read_text().split("```json")[1].split("```")[0])}


def test_verdict_and_words_checked_on_the_page(tmp_path):
    code, out, t = run(tmp_path, [entry(1), entry(2)], {"gemini-3.8-flash": [
        verdicts(("E1", "MISSING A PIECE", "except rarely"), ("E2", "WRONG", "made up words"))]})
    v = saved(out)
    assert code == 0 and len(t.calls) == 1
    assert v["E1"]["words_found"] and not v["E2"]["words_found"]


def test_only_the_text_around_the_words_is_sent(tmp_path):
    _, _, t = run(tmp_path, [entry(1), entry(2)], {"gemini-3.8-flash": [verdicts(("E1", "RIGHT", ""), ("E2", "RIGHT", ""))]})
    p = t.calls[0].prompt
    assert "Start." not in p and "End." not in p and p.count("except rarely") == 1


def test_refused_page_or_missing_words_never_reach_gemini(tmp_path):
    code, out, t = run(tmp_path, [entry(1, B), entry(2, words="not there at all")], {})
    v = saved(out)
    assert t.calls == [] and {x["verdict"] for x in v.values()} == {"CAN'T TELL"} and "403" in v["E1"]["reason"]


def test_skipped_entry_is_cant_tell(tmp_path):
    code, out, _ = run(tmp_path, [entry(1), entry(2)], {"gemini-3.8-flash": [verdicts(("E1", "RIGHT", ""))]})
    assert code == 2 and saved(out)["E2"]["verdict"] == "CAN'T TELL"


def test_quota_keeps_what_is_done(tmp_path):
    es = [entry(i) for i in range(1, 11)]
    first = verdicts(*[(f"E{i}", "RIGHT", "") for i in range(1, 9)])
    code, out, _ = run(tmp_path, es, {"gemini-3.8-flash": [first, QuotaExhausted("rpd")]})
    assert code == 3 and len(saved(out)) == 8


def test_private_and_bad_lists_are_refused(tmp_path):
    assert run(tmp_path, [entry(1)], {}, labels="private")[0] == 5
    assert run(tmp_path, [entry(1), entry(1)], {})[0] == 6


def brake(tmp, reply):
    from harness import load_config
    from harness.transport import Request

    class T:
        calls = 0

        def generate(self, req):
            T.calls += 1
            if isinstance(reply, Exception):
                raise reply
            return reply
    b = spend.Brake(T(), load_config(ROOT / "config.neon.toml"), tmp / "s.json")
    return b, T, Request(model="gemini-4-neon", prompt="x" * 4000, max_output_tokens=16000)


def total(tmp):
    return sum(json.loads((tmp / "s.json").read_text()).values())


def test_brake_books_the_real_cost(tmp_path):
    b, _, req = brake(tmp_path, ok("{}", usage={"prompt_tokens": 1000, "output_tokens": 100, "thought_tokens": 900}))
    b.generate(req)
    assert abs(total(tmp_path) - 0.018) < 1e-6


def test_brake_stops_before_the_limit_even_when_calls_time_out(tmp_path):
    from harness.errors import BudgetExceeded
    from harness.transport import ApiError
    b, t, req = brake(tmp_path, ApiError(504, "T", "timeout"))
    for _ in range(20):
        try:
            b.generate(req)
        except (ApiError, BudgetExceeded):
            pass
    assert t.calls < 5 and total(tmp_path) <= spend.DAY_USD


def test_refused_call_costs_nothing_and_damaged_file_stops(tmp_path):
    from harness.transport import ApiError
    b, t, req = brake(tmp_path, ApiError(400, "BAD", "no"))
    try:
        b.generate(req)
    except ApiError:
        pass
    assert total(tmp_path) == 0
    (tmp_path / "s.json").write_text("broken")
    try:
        b.generate(req)
        assert False
    except ValueError:
        assert t.calls == 1


def test_only_the_owners_issues_cost_money():
    import neon_lane
    issue = lambda n, who, **k: {"number": n, "user": {"login": who}, **k}  # noqa: E731
    got = neon_lane.waiting([issue(3, "me"), issue(1, "stranger"), issue(2, "me", pull_request={})], "me")
    assert [i["number"] for i in got] == [3]


def test_made_cases_keep_only_words_that_are_on_the_page(tmp_path):
    import cases
    one = {"kind": "TRAP", "pair": "", "facts": "f", "changed_fact": "", "law": "l", "order": "FINAL", "answer": "NO",
           "reason": "r", "mistake": "m", "source": 1, "place": "s. 1", "words": "except rarely"}
    h, t, _ = make(tmp_path, {"gemini-3.8-flash": [ok(json.dumps(
        {"cases": [one, {**one, "words": "words I made up"}], "not_covered": []}))]})
    harness.cli._harness = lambda cfg: h
    harness.verify.http_fetch = lambda u, *a: Fetched(u, 200, PAGE)
    job = {"question": "q", "count": 2, "sources": [{"link": A, "near": ["a dissent is not a precedent"]}]}
    (tmp_path / "b.md").write_text(cases.MARK + "\n```json\n" + json.dumps(job) + "\n```")
    out = tmp_path / "o.md"
    assert cases.main(["--issue", "1", "--body-file", str(tmp_path / "b.md"), "--out", str(out)]) == 0
    got = json.loads(out.read_text().split("```json")[1].split("```")[0])["cases"]
    assert [c["words_found"] for c in got] == [True, False] and "Start." not in t.calls[0].prompt


HOME = "<p>" + "Welcome to the board. " * 20 + """</p><a href="/login">Appeal login</a><a href="https://other.org/act">Act</a>
<a href="/time-limits">Deadlines</a><a href="/about">About</a><a href="/file-a-complaint#top">File a complaint: steps</a>"""


class FakeWeb:
    pages = {"https://b.ca": HOME, "https://b.ca/time-limits": "<p>" + "Pad words. " * 30 + "You must appeal within 30 days of the decision.</p>",
             "https://b.ca/file-a-complaint": "<p>" + "Use the form to start. " * 20 + "</p>"}

    def __init__(self, *a, **k):
        self.opened = []

    def open(self, url):
        self.opened.append(url)
        raw = self.pages.get(url)
        return (url, harness.verify.html_to_text(raw), raw, "") if raw else (url, "", "", "HTTP 403")


def test_reader_looks_inside_the_site_and_checks_the_words(tmp_path):
    import reader
    rule = {"page": 2, "rule": "r", "words": "must appeal within 30 days", "section": "NOT SAID", "date": "NOT SAID"}
    entry1 = {"id": "1", "who": "w", "kind": "TRIBUNAL", "place": "BC", "rules": [
        rule, {**rule, "words": "must appeal within 60 days"}, {**rule, "page": 9}]}
    h, t, _ = make(tmp_path, {"gemini-3.8-flash": [ok(json.dumps({"links": [entry1]}))]})
    harness.cli._harness = lambda cfg: h
    reader.Web = FakeWeb
    items = [{"id": "1", "link": "https://b.ca"}, {"id": "2", "link": "https://closed.ca"}]
    (tmp_path / "b.md").write_text(reader.MARK + "\n```json\n" + json.dumps(items) + "\n```")
    out = tmp_path / "o.md"
    assert reader.main(["--issue", "1", "--body-file", str(tmp_path / "b.md"), "--out", str(out)]) == 0
    one, two = json.loads(out.read_text().split("```json")[1].split("```")[0])
    assert one["read"] == ["https://b.ca", "https://b.ca/time-limits", "https://b.ca/file-a-complaint"]
    assert [r["words_found"] for r in one["rules"]] == [True, False, False]
    assert not two["opened"] and two["problem"] == "HTTP 403" and "LINK 2" not in t.calls[0].prompt


def test_reader_forgives_code_marks_around_a_link():
    import reader
    got = reader.read_list('```json\n[{"id": "1",\n"link": "`` https://b.ca/x" ``\n}]\n```')
    assert got == [{"id": "1", "link": "https://b.ca/x"}]


def test_reader_asks_robots_first():
    import reader
    from importlib import reload
    web = reload(reader).Web(5, "research-harness/0.1", wait=0)
    asked = []

    class R:
        status_code, text = 200, "User-agent: *\nDisallow: /private"
    web._get = lambda url: asked.append(url) or R()
    assert web.open("https://c.ca/private/x")[3] == "the site's robots.txt says no" and asked == ["https://c.ca/robots.txt"]


def test_the_right_program_for_each_issue():
    from github_lane import program_for
    assert program_for({"body": "<!-- site-reader -->"}) == "reader.py"
    assert program_for({"body": "<!-- case-maker -->"}) == "cases.py" and program_for({"body": None}) == "bundle.py"


def test_pdf_that_cannot_be_read_says_so():
    from pypdf import PdfWriter
    w, buf = PdfWriter(), io.BytesIO()
    w.add_blank_page(100, 100)
    w.write(buf)
    assert "no text" in _pdf(A, 200, buf.getvalue()).error and "PDF not read" in _pdf(A, 200, b"zzz").error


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
