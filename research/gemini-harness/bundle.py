"""Run one GitHub issue (a research batch or bundle) through the Gemini harness.

The Gemini lane is the backup for Muse: the Muse feeder labels a stalled or overflow batch
`for-gemini` and starts `gemini-research.yml`, which calls this file.

Free tier rules (aistudio.google.com/docs/pricing, read 12 Dec 2026): no Google Search grounding,
so this runs in sources-given mode only. The batch's own links are the sources; the harness fetches
them and Gemini answers only from them. A batch with no links, or one that holds a child's profile
data (AGENTS.md rule 9), is not sent.

  python bundle.py --issue 465 --title "..." --body-file body.md --out ../gemini/465_GEMINI.md

Prints one JSON line: {"status", "answered", "questions", "tokens", "model", "out"}.
Exit codes: 0 done, 2 done with items to review, 3 Gemini daily quota used up (waits for the
reset at midnight Pacific), 4 key, budget or billing stop, 5 private data (not sent),
6 no readable source pages.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

MAX_QUESTIONS = 5
MAX_SOURCES = 15
CHARS_PER_SOURCE = 40_000
TOTAL_CHARS = 600_000  # about 150k tokens: one request stays under the free tier's 250k input tokens a minute

PRIVATE_LABELS = {"private", "child-data", "kid-profile"}
_PRIVATE_TEXT = re.compile(
    r"\b(?:child|kid|son|daughter)'?s?\s+(?:own\s+)?(?:profile|personal|private)\s+(?:data|details|record)"
    r"|\bpersonal data of\b|\bprofile data\b",
    re.IGNORECASE,
)
_URL = re.compile(r"https?://[^\s<>()\[\]\"'`]+", re.IGNORECASE)
_NUMBERED = re.compile(r"^\s*(?:\d{1,2}[.)]|[-*])\s+(.+?)\s*$")


def extract_sources(text: str, limit: int = MAX_SOURCES) -> list[str]:
    seen: list[str] = []
    for match in _URL.finditer(text or ""):
        url = match.group(0).rstrip(".,;:!?*_")
        if url not in seen:
            seen.append(url)
    return seen[:limit]


def extract_questions(title: str, text: str, limit: int = MAX_QUESTIONS) -> list[str]:
    """Numbered items first, then bullets that end in '?', else the title."""
    numbered, asked = [], []
    for line in (text or "").splitlines():
        m = _NUMBERED.match(line)
        if not m:
            continue
        item = re.sub(r"\*\*|`", "", m.group(1)).strip()
        if len(item) < 12:
            continue
        if re.match(r"^\s*\d", line):
            numbered.append(item)
        elif item.endswith("?"):
            asked.append(item)
    picked = numbered or asked or [re.sub(r"^[^:]{0,40}:\s*", "", title or "").strip() or title]
    return [q for q in picked if q][:limit]


def is_private(labels: list[str], text: str) -> bool:
    return bool(PRIVATE_LABELS & {l.lower() for l in labels}) or bool(_PRIVATE_TEXT.search(text or ""))


def tokens_for(ledger_path: Path, job_ids: list[str]) -> int:
    if not job_ids or not ledger_path.exists():
        return 0
    marks = ",".join("?" * len(job_ids))
    with sqlite3.connect(ledger_path) as db:
        row = db.execute(
            "SELECT COALESCE(SUM(COALESCE(prompt_tokens,0)+COALESCE(output_tokens,0)"
            f"+COALESCE(thought_tokens,0)+COALESCE(tool_tokens,0)),0) FROM attempts WHERE job_id IN ({marks})",
            job_ids,
        ).fetchone()
    return int(row[0] or 0)


def render(issue: int, title: str, sources: list[str], notes: list[str], results: list[dict],
           questions: list[str], tokens: int, stopped: str | None) -> str:
    md = [f"# Gemini research for #{issue}: {title}", "",
          "Backup lane for Muse (Gemini API harness, free tier, sources-given mode). "
          "Answers come only from the pages listed below.", "",
          f"- Questions answered: {len(results)} of {len(questions)}",
          f"- Tokens used: {tokens:,}"]
    if stopped:
        md.append(f"- Stopped early: {stopped}")
    md += ["", "## Source pages", ""] + [f"- {u}" for u in sources]
    if notes:
        md += ["", "Fetch notes:"] + [f"- {n}" for n in notes]
    for i, (q, r) in enumerate(zip(questions, results), 1):
        md += ["", f"## {i}. {q}", "", f"Status: **{r['status']}** (model {r['model']})", "", r["answer"] or "(no answer)", ""]
        if r["citations"]:
            md += ["| Quote check | Source | Claim |", "|---|---|---|"]
            for c in r["citations"]:
                claim = (c.get("claim") or "").replace("|", "/").replace("\n", " ")
                md.append(f"| {c.get('status')} | {c.get('final_url') or c.get('url')} | {claim} |")
        if r["gaps"]:
            md += ["", "Gaps:"] + [f"- {g}" for g in r["gaps"]]
    left = questions[len(results):]
    if left:
        md += ["", "## Not answered yet", ""] + [f"- {q}" for q in left]
    return "\n".join(md) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--issue", type=int, required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--body-file", required=True)
    ap.add_argument("--labels", default="", help="comma-separated issue labels")
    ap.add_argument("--out", required=True)
    ap.add_argument("--config", default=str(Path(__file__).with_name("config.toml")))
    args = ap.parse_args(argv)

    body = Path(args.body_file).read_text(encoding="utf-8")
    labels = [l for l in args.labels.split(",") if l]
    out = Path(args.out)

    def finish(status: str, code: int, **extra) -> int:
        print(json.dumps({"status": status, "out": str(out), **extra}))
        return code

    if is_private(labels, f"{args.title}\n{body}"):
        return finish("private", 5)
    sources = extract_sources(body)
    questions = extract_questions(args.title, body)
    if not sources:
        return finish("no_sources", 6, questions=len(questions))

    from harness.cli import _harness  # imported late: the checks above need no SDK
    from harness.errors import BudgetExceeded, QuotaExhausted
    from harness.client import StopAll
    from harness.research import gather_sources, research
    from harness.verify import Fetched, http_fetch

    h = _harness(args.config)

    def fetch(url):  # one unreachable page never stops the batch
        try:
            return http_fetch(url, h.cfg.fetch_timeout_s, h.cfg.user_agent)
        except Exception as err:  # noqa: BLE001
            return Fetched(url, 0, "", error=f"{type(err).__name__}: {err}"[:200])
    text, notes = gather_sources(sources, fetch, max_chars_per_source=CHARS_PER_SOURCE)
    text = text[:TOTAL_CHARS]
    if not text.strip():
        return finish("no_sources", 6, notes=notes)

    results, job_ids, stopped, code = [], [], None, 0
    for q in questions:
        try:
            rep = research(h, q, source_text=text, use_search=False, data_class="public",
                           support_check=False, fetch=fetch)
        except QuotaExhausted as e:
            stopped, code = f"Gemini daily quota used up ({e}); the rest waits for the reset at midnight Pacific", 3
            break
        except (BudgetExceeded, StopAll) as e:
            stopped, code = f"Gemini stopped: {e}", 4
            break
        results.append(rep)
        job_ids.append(rep["job_id"])
        if rep["status"] != "checked":
            code = max(code, 2)

    tokens = tokens_for(h.cfg.ledger_path, job_ids)
    if results:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render(args.issue, args.title, sources, notes, results, questions, tokens, stopped),
                       encoding="utf-8")
    status = {0: "done", 2: "review", 3: "quota", 4: "stopped"}[code]
    return finish(status, code, answered=len(results), questions=len(questions), tokens=tokens,
                  model=results[-1]["model"] if results else None, wrote=bool(results))


if __name__ == "__main__":
    sys.exit(main())
