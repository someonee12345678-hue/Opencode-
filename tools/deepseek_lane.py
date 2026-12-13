"""DeepSeek research lane through Kado: third backup after Muse and ChatGPT (apccs #445).

Owner, 12 Dec 2026: "We can use that as backup after chatgdp and Muse. Make sure all the
research getting done today." Chain for research jobs:
  Muse (`for-muse`) -> ChatGPT (`for-chatgpt`, Micah pastes it) -> DeepSeek via Kado
  (`for-deepseek`, runs by itself). No OpenCode and no Gemini anywhere in this lane.

Rules that never bend:
  - Research only, never build jobs.
  - Never legal work: anything phone/legal_matcher.py flags (its terms are mirrored below;
    the workflow also runs that file's check before any model call) stays with ChatGPT.
    Legal content never goes to a DeepSeek-served model (AGENTS.md rule 8).
  - Never a child's profile data, never private/personal data.
  - The strongest DeepSeek chat model Kado lists is the model. It is never swapped for a
    cheaper or smaller one by itself; if that model stops answering, the lane stops and says so.
  - The lane is off until the live test passes. The test writes the `deepseek-ready` flag
    (a label on the "Muse feeder ledger" issue) and records pass/fail, model, time and
    tokens there. A failed test leaves the lane off.
  - No key, prompt or reply text that contains a secret is ever printed or written to a file.
    The key comes from the KADO_API_KEY Actions secret (KADO_API_KEY_2 takes over by
    itself when the first is refused or at its limit) and is only sent in the
    Authorization header to https://api.kado.so/v1.
  - At most 2 DeepSeek jobs at once (the feeder enforces this before dispatch), questions
    run one at a time with a pause between calls, and a 429 waits and retries later
    instead of failing the job.

Sources-given mode, like research/gemini-harness/bundle.py (whose extract/render shape
this reuses): the issue's own links are fetched first and the model answers only from
them. A batch with no readable source pages is not sent.

  python3 tools/deepseek_lane.py --test                 # live test: /models, then one chat call
  python3 tools/deepseek_lane.py --issue 123 --title "..." --body-file body.md \
      --labels for-deepseek,muse-stalled --out research/deepseek/123_DEEPSEEK.md
  python3 tools/deepseek_lane.py --dry-run --issue-json issue.json   # move/stay decision only

Prints one JSON line: {"status", ...}. Exit codes: 0 done, 2 done with items to review,
3 rate-limited / model stopped (waits, label stays), 4 key or lane-off stop,
5 private/legal/build (not sent), 6 no readable source pages.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API_BASE = "https://api.kado.so/v1"
READY_LABEL = "deepseek-ready"
FOR_DEEPSEEK = "for-deepseek"
MAX_QUESTIONS = 5
MAX_SOURCES = 15
CHARS_PER_SOURCE = 40_000
TOTAL_CHARS = 600_000
MAX_AT_ONCE = 2
CALL_PAUSE_SECONDS = 5.0      # about half of a typical rate limit: slow and steady
RETRY_WAITS = (30, 120, 300)  # 429 backoff, then the job waits for a later run

PRIVATE_LABELS = {"private", "child-data", "kid-profile"}
BUILD_LABELS = {"muse-build"}
_PRIVATE_TEXT = re.compile(
    r"\b(?:child|kid|son|daughter)'?s?\s+(?:own\s+)?(?:profile|personal|private)\s+(?:data|details|record)"
    r"|\bpersonal data of\b|\bprofile data\b",
    re.IGNORECASE,
)
# Mirrors phone/legal_matcher.py (read 12 Dec 2026). Keep the two in step: if that file
# gains a term, add it here too. The workflow runs legal_matcher.py itself as a second gate.
_LEGAL_TERMS = """
legal illegal law laws courtroom courthouse court courts lawsuit lawsuits
attorney attorneys lawyer lawyers paralegal paralegals judge judges judicial
jurisprudence statute statutes statutory plaintiff plaintiffs defendant defendants
subpoena subpoenas affidavit affidavits indictment indictments legislation
ordinance ordinances jurisdiction contract contracts tort torts arbitration
legaltech legalese uclrcde canlii tribunal tribunals citator pipeda
""".split()
_LEGAL_TEXT = re.compile(
    r"\b(?:" + "|".join(_LEGAL_TERMS) + r"|case[\W_]*law|litigat\w*|prosecut\w*"
    r"|civil[\W_]+rights|criminal[\W_]+charges|self[\W_]*represented)\b",
    re.IGNORECASE,
)
_LEGAL_LABELS = {"hold-legal", "waiting-lane"}
_URL = re.compile(r"https?://[^\s<>()\[\]\"'`]+", re.IGNORECASE)
_NUMBERED = re.compile(r"^\s*(?:\d{1,2}[.)]|[-*])\s+(.+?)\s*$")
_SECRET_SHAPE = re.compile(r"(sk-[A-Za-z0-9_-]{12,}|Bearer\s+\S+|api[_-]?key\s*[:=]\s*\S+)", re.IGNORECASE)


def redact(text: str) -> str:
    """Strip anything shaped like a secret before text is printed or written."""
    return _SECRET_SHAPE.sub("[redacted]", text or "")


def is_legal(title: str = "", body: str = "", labels=()) -> bool:
    return bool(_LEGAL_LABELS & {str(l).lower() for l in labels}) or bool(
        _LEGAL_TEXT.search(title or "") or _LEGAL_TEXT.search(body or ""))


def eligibility(title: str, body: str, labels) -> tuple[bool, str]:
    """(may go to DeepSeek, plain reason it may not). Research only; never legal/private/build."""
    labels = {str(l).lower() for l in labels or []}
    if BUILD_LABELS & labels or (title or "").lower().startswith("muse build"):
        return False, "it is a build job, and this lane takes research only"
    if is_legal(title, body, labels):
        return False, "it is legal work, which never goes to DeepSeek; it stays with ChatGPT"
    if PRIVATE_LABELS & labels or _PRIVATE_TEXT.search(f"{title}\n{body or ''}"):
        return False, "it holds a child's profile or private data; it stays with ChatGPT"
    return True, ""


def extract_sources(text: str, limit: int = MAX_SOURCES) -> list[str]:
    seen: list[str] = []
    for match in _URL.finditer(text or ""):
        url = match.group(0).rstrip(".,;:!?*_")
        if url.startswith(_NOT_SOURCES):
            continue
        if url not in seen:
            seen.append(url)
    return seen[:limit]


def extract_questions(title: str, text: str, limit: int = MAX_QUESTIONS) -> list[str]:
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


def _model_rank(model_id: str) -> tuple:
    """Rank DeepSeek chat models strongest first, from the id alone (no guessing prices).

    Newer version numbers win; within a version, pro/max/reasoner/thinking beat plain,
    and flash/lite/mini/small are weakest. Non-chat ids (embed, rerank, ocr, audio,
    image, coder-only) are excluded by the caller.
    """
    low = model_id.lower()
    nums = [int(n) for n in re.findall(r"\d+", low)]
    version = tuple((nums + [0, 0, 0])[:3])
    strength = 0
    for word, score in (("max", 50), ("pro", 40), ("reasoner", 30), ("thinking", 25),
                        ("r1", 20), ("v3", 10)):
        if word in low:
            strength = max(strength, score)
    for word in ("flash", "lite", "mini", "small", "tiny"):
        if word in low:
            strength -= 60
    return (version, strength, len(model_id))


KADO_DEEPSEEK_IDS = ("kado",)  # Kado's own id for its DeepSeek chat model
# Kado asks every request to name its end user with a safety_identifier. This is a fixed
# label for this lane, never a person's name, email or any other personal data.
SAFETY_IDENTIFIER = "opencode-research-lane"

_NOT_CHAT = ("embed", "rerank", "ocr", "audio", "image", "whisper", "tts", "stt")


def choose_model(model_ids, pinned: str | None = None) -> str | None:
    """The strongest DeepSeek chat model Kado lists, or the pinned one if still listed.

    Never downgrades by itself: if a model was pinned by an earlier live test and Kado
    no longer lists it, this returns None and the lane stops and says so, instead of
    quietly using a cheaper or smaller model.
    """
    chat = [m for m in model_ids
            if "deepseek" in m.lower() and not any(w in m.lower() for w in _NOT_CHAT)]
    # Kado lists its DeepSeek models under its own ids: `kado` is Kado Standard
    # (DeepSeek-V4.1-Flash) and `kado-overflow` (DeepSeek-V4-Flash) is where Kado itself
    # routes traffic past the free daily limits. `kado` is the one to call; Kado does any
    # overflow routing itself, so the lane never picks the overflow id on its own.
    kado = [m for m in model_ids if m.lower() in KADO_DEEPSEEK_IDS]
    if pinned:
        return pinned if pinned in chat + kado else None
    if chat:
        return max(chat, key=_model_rank)
    return kado[0] if kado else None


class KadoError(Exception):
    def __init__(self, reason: str, status: int | None = None):
        super().__init__(reason)
        self.reason = reason
        self.status = status


class Kado:
    """OpenAI-style client for https://api.kado.so/v1. The key is never printed."""

    def __init__(self, key, opener=urllib.request.urlopen, sleep=time.sleep,
                 pause: float = CALL_PAUSE_SECONDS):
        # One key, or a list of keys in order (KADO_API_KEY, then KADO_API_KEY_2). When a key
        # is refused or hits Kado's limit, the lane moves to the next key by itself.
        keys = [key] if isinstance(key, str) else list(key or [])
        self._keys = [k for k in keys if k]
        if not self._keys:
            raise KadoError("no KADO_API_KEY secret is set, so the lane stays off", 4)
        self._index = 0
        self.switches = 0
        self._opener = opener
        self._sleep = sleep
        self.pause = pause
        self._last_call = 0.0

    def _call(self, method: str, path: str, payload: dict | None = None) -> dict:
        wait = self.pause - (time.monotonic() - self._last_call)
        if self._last_call and wait > 0:
            self._sleep(wait)
        data = json.dumps(payload).encode() if payload is not None else None

        def build():
            return urllib.request.Request(
                API_BASE + path, data=data, method=method,
                headers={"Authorization": "Bearer " + self._keys[self._index],
                         "Content-Type": "application/json", "Accept": "application/json"})

        request = build()
        waits = list(RETRY_WAITS) + [None]
        while True:
            backoff = waits.pop(0) if waits else None
            try:
                with self._opener(request, timeout=120) as answer:
                    body = answer.read(2_000_000)
                break
            except urllib.error.HTTPError as err:
                if err.code in (401, 403, 429) and self._index + 1 < len(self._keys):
                    # This key is refused or at its limit: move to the next key and retry now.
                    self._index += 1
                    self.switches += 1
                    request = build()
                    waits = list(RETRY_WAITS) + [None]
                    continue
                if err.code == 429 and backoff is not None:
                    retry_after = err.headers.get("Retry-After") if err.headers else None
                    self._sleep(min(float(retry_after), 900) if str(retry_after).isdigit() else backoff)
                    continue
                if err.code in (401, 403):
                    raise KadoError(f"Kado refused the key (HTTP {err.code}); the lane stays off", 4)
                if err.code == 429:
                    raise KadoError("Kado rate limit (429) after retries; the job waits for a later run", 3)
                raise KadoError(f"Kado answered HTTP {err.code}", 3)
            except (urllib.error.URLError, OSError, ValueError):
                raise KadoError("Kado could not be reached", 3)
        self._last_call = time.monotonic()
        try:
            parsed = json.loads(body.decode("utf-8", errors="replace"))
        except ValueError:
            raise KadoError("Kado gave an unexpected reply", 3)
        if not isinstance(parsed, dict):
            raise KadoError("Kado gave an unexpected reply", 3)
        return parsed

    def models(self) -> list[str]:
        data = self._call("GET", "/models").get("data") or []
        return [str(m.get("id")) for m in data if isinstance(m, dict) and m.get("id")]

    def chat(self, model: str, prompt: str) -> tuple[str, int]:
        """One chat call. Returns (reply text, total tokens). Prompt/reply are never logged."""
        reply = self._call("POST", "/chat/completions", {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "safety_identifier": SAFETY_IDENTIFIER,
        })
        choices = reply.get("choices") or []
        text = ""
        if choices and isinstance(choices[0], dict):
            text = str((choices[0].get("message") or {}).get("content") or "")
        usage = reply.get("usage") or {}
        tokens = int(usage.get("total_tokens") or
                     (usage.get("prompt_tokens") or 0) + (usage.get("completion_tokens") or 0))
        if not text.strip():
            raise KadoError(f"model {model} gave an empty reply; the lane stops instead of switching models", 3)
        return text, tokens


def live_test(kado: Kado, pinned: str | None = None) -> dict:
    """List models, pick the strongest DeepSeek chat model, one short chat call.

    Returns the ledger record: pass/fail, model, time, tokens. No key, prompt or reply
    text is in it. On failure the caller removes `deepseek-ready` and posts one notice.
    """
    at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        model = choose_model(kado.models(), pinned)
        if not model:
            reason = (f"pinned model {pinned} is no longer listed by Kado; the lane stops "
                      "instead of switching to a cheaper model" if pinned
                      else "Kado lists no DeepSeek chat model")
            return {"pass": False, "model": pinned, "at": at, "tokens": 0, "reason": reason}
        _, tokens = kado.chat(model, "Reply with the single word OK.")
        return {"pass": True, "model": model, "at": at, "tokens": tokens, "reason": ""}
    except KadoError as err:
        return {"pass": False, "model": pinned, "at": at, "tokens": 0, "reason": err.reason}


_GITHUB_REPO = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$")
# Footer links tools add to issues; they are never research sources.
_NOT_SOURCES = ("https://claude.ai/code",)


def github_facts(url: str, opener=urllib.request.urlopen, token: str | None = None) -> str:
    """For a GitHub repo link: dates, archive flag, licence and latest release from the API.

    A repo's HTML page renders those client-side, so the page text alone can't answer
    "is it maintained?". Read-only public calls; the token (the Actions run's own) only
    lifts the rate limit and is never printed. Any failure just means no facts block.
    """
    m = _GITHUB_REPO.match(url)
    if not m:
        return ""
    owner, repo = m.group(1), m.group(2)
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "deepseek-lane research"}
    if token:
        headers["Authorization"] = "Bearer " + token

    def get(path):
        try:
            req = urllib.request.Request(f"https://api.github.com/repos/{owner}/{repo}{path}",
                                         headers=headers)
            with opener(req, timeout=30) as answer:
                return json.loads(answer.read(500_000).decode("utf-8", errors="replace"))
        except Exception:  # noqa: BLE001 - missing facts are not a failure
            return None

    info = get("")
    if not isinstance(info, dict) or "full_name" not in info:
        return ""
    commits = get("/commits?per_page=1")
    last_commit = ""
    if isinstance(commits, list) and commits and isinstance(commits[0], dict):
        last_commit = ((commits[0].get("commit") or {}).get("committer") or {}).get("date") or ""
    release = get("/releases/latest")
    rel = ""
    if isinstance(release, dict) and release.get("tag_name"):
        rel = f"{release.get('tag_name')} published {release.get('published_at') or 'unknown'}"
    lic = (info.get("license") or {}).get("spdx_id") or "none listed"
    read_at = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    lines = [
        f"GITHUB API FACTS for {owner}/{repo} (read {read_at} from api.github.com):",
        f"- archived: {'yes' if info.get('archived') else 'no'}",
        f"- last commit on default branch: {last_commit or 'not available'}",
        f"- last push: {info.get('pushed_at') or 'not available'}",
        f"- latest release: {rel or 'none published'}",
        f"- licence (SPDX): {lic}",
        f"- stars: {info.get('stargazers_count')}; open issues and PRs: {info.get('open_issues_count')}",
        f"- language: {info.get('language') or 'not given'}; topics: {', '.join(info.get('topics') or []) or 'none'}",
    ]
    return "\n".join(lines)


def fetch_source(url: str, opener=urllib.request.urlopen) -> tuple[str, str]:
    """(plain text, note). One unreachable page never stops the batch."""
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "deepseek-lane research"})
        with opener(request, timeout=60) as answer:
            raw = answer.read(1_000_000).decode("utf-8", errors="replace")
    except Exception as err:  # noqa: BLE001 - a dead link is a note, not a failure
        return "", f"{url}: could not be read ({type(err).__name__})"
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
    text = html.unescape(re.sub(r"(?s)<[^>]+>", " ", text))
    return re.sub(r"\s+", " ", text).strip()[:CHARS_PER_SOURCE], ""


def render(issue: int, title: str, model: str, sources: list[str], notes: list[str],
           results: list[dict], questions: list[str], tokens: int,
           stopped: str | None) -> str:
    md = [f"# DeepSeek research for #{issue}: {title}", "",
          "Third backup lane (Muse -> ChatGPT -> DeepSeek via Kado), sources-given mode. "
          "Answers come only from the pages listed below.", "",
          f"- Model: {model}",
          f"- Questions answered: {len(results)} of {len(questions)}",
          f"- Tokens used: {tokens:,}"]
    if stopped:
        md.append(f"- Stopped early: {stopped}")
    md += ["", "## Source pages", ""] + [f"- {u}" for u in sources]
    if notes:
        md += ["", "Fetch notes:"] + [f"- {n}" for n in notes]
    for i, (q, r) in enumerate(zip(questions, results), 1):
        md += ["", f"## {i}. {q}", "", redact(r["answer"]) or "(no answer)", ""]
    left = questions[len(results):]
    if left:
        md += ["", "## Not answered yet", ""] + [f"- {q}" for q in left]
    return "\n".join(md) + "\n"


def run_issue(kado: Kado, issue: int, title: str, body: str, labels,
              pinned: str | None = None, opener=urllib.request.urlopen) -> dict:
    """Do one research issue. Returns a result dict; writes nothing itself."""
    ok, reason = eligibility(title, body, labels)
    if not ok:
        return {"status": "not_sent", "code": 5, "reason": reason, "tokens": 0}
    sources = extract_sources(body)
    questions = extract_questions(title, body)
    if not sources:
        return {"status": "no_sources", "code": 6, "questions": len(questions), "tokens": 0,
                "reason": "the issue lists no source pages, so nothing was sent"}
    model = choose_model(kado.models(), pinned)
    if not model:
        return {"status": "model_gone", "code": 3, "tokens": 0,
                "reason": "the pinned DeepSeek model is no longer listed; the lane stops "
                          "instead of switching to a cheaper model"}
    texts, notes = [], []
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    for url in sources:
        text, note = fetch_source(url, opener)
        facts = github_facts(url, opener, token)
        if facts:
            text = f"{facts}\n\nPAGE TEXT:\n{text}" if text else facts
            note = ""
        if text:
            texts.append(f"SOURCE {url}\n{text}")
        if note:
            notes.append(note)
    source_text = "\n\n".join(texts)[:TOTAL_CHARS]
    if not source_text.strip():
        return {"status": "no_sources", "code": 6, "questions": len(questions), "tokens": 0,
                "reason": "no source page could be read, so nothing was sent", "notes": notes}
    results, tokens, stopped, code = [], 0, None, 0
    for question in questions:
        prompt = ("Answer only from the source pages below. Give the link and date for each "
                  "claim where the page shows them. If the pages do not answer, say NOT CHECKED "
                  f"and why. Never guess.\n\nQuestion: {question}\n\n{source_text}")
        try:
            answer, used = kado.chat(model, prompt)
        except KadoError as err:
            stopped, code = err.reason, err.status or 3
            break
        tokens += used
        results.append({"answer": answer})
    if results and len(results) < len(questions):
        code = max(code, 2)
    report = render(issue, title, model, sources, notes, results, questions, tokens, stopped)
    return {"status": "done" if not stopped else "stopped", "code": code, "model": model,
            "answered": len(results), "questions": len(questions), "tokens": tokens,
            "report": report, "reason": stopped or ""}


def dry_run(issue: dict, *, ready: bool, in_flight: int, chatgpt_working_minutes: float) -> dict:
    """The feeder's move/stay decision for one `for-chatgpt` issue, with no writes.

    Move only when: the lane is ready (live test passed), the job is research Muse
    stalled or refused on, it has sat in ChatGPT 3 working hours with no result, it is
    not legal/private/build, and fewer than 2 DeepSeek jobs are already running.
    """
    labels = {str(l).lower() for l in issue.get("labels") or []}
    if not ready:
        return {"move": False, "why": "the DeepSeek lane is off until its live test passes"}
    if not ({"muse-stalled", "muse-refused"} & labels):
        return {"move": False, "why": "Muse did not stall or refuse on it, so it stays with ChatGPT"}
    if chatgpt_working_minutes < 180:
        return {"move": False, "why": "it has not sat in ChatGPT for 3 working hours yet"}
    ok, reason = eligibility(issue.get("title", ""), issue.get("body") or "", labels)
    if not ok:
        return {"move": False, "why": reason}
    if in_flight >= MAX_AT_ONCE:
        return {"move": False, "why": f"{in_flight} DeepSeek jobs already run (at most {MAX_AT_ONCE} at once)"}
    return {"move": True, "why": "stalled/refused research, 3 working hours in ChatGPT with no "
                                 "result, lane ready: move to for-deepseek and start the run"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="live test only")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--issue", type=int)
    ap.add_argument("--issue-json", help="dry-run input: {title, body, labels}")
    ap.add_argument("--title", default="")
    ap.add_argument("--body-file")
    ap.add_argument("--labels", default="")
    ap.add_argument("--out")
    ap.add_argument("--pinned-model", default=os.environ.get("DEEPSEEK_MODEL") or None)
    ap.add_argument("--ready", action="store_true", help="dry-run: lane flag is on")
    ap.add_argument("--in-flight", type=int, default=0)
    ap.add_argument("--chatgpt-working-minutes", type=float, default=0)
    args = ap.parse_args(argv)

    def finish(result: dict) -> int:
        print(json.dumps({k: v for k, v in result.items() if k != "report"}))
        return int(result.get("code", 0))

    if args.dry_run:
        issue = json.loads(Path(args.issue_json).read_text(encoding="utf-8"))
        decision = dry_run(issue, ready=args.ready, in_flight=args.in_flight,
                           chatgpt_working_minutes=args.chatgpt_working_minutes)
        return finish({"status": "dry_run", "code": 0, **decision})

    try:
        kado = Kado([os.environ.get("KADO_API_KEY", ""), os.environ.get("KADO_API_KEY_2", "")])
    except KadoError as err:
        return finish({"status": "lane_off", "code": err.status or 4, "reason": err.reason})

    if args.test:
        record = live_test(kado, args.pinned_model)
        return finish({"status": "test_pass" if record["pass"] else "test_fail",
                       "code": 0 if record["pass"] else 4, **record})

    body = Path(args.body_file).read_text(encoding="utf-8")
    labels = [l for l in args.labels.split(",") if l]
    result = run_issue(kado, args.issue, args.title, body, labels, args.pinned_model)
    if result.get("report") and args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(result["report"], encoding="utf-8")
        result["out"] = str(out)
    return finish(result)


if __name__ == "__main__":
    sys.exit(main())
