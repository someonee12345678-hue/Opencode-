"""The seven-step case-law engine.

Every step is one function, and every model-backed step logs the model,
the tokens in and out, the time it took and an error code. The steps are:

1. understand  - the scenario becomes issues, facts and legal tests;
2. queries     - the query builder writes A2AJ searches;
3. search      - at most twelve polite A2AJ searches;
4. keep        - a model keeps the five best hits;
5. read        - one model call per judgment, pulling exact quotes;
6. answer      - an answer written only from those quotes;
7. verify      - code checks every quote, then a critic on the other lane.

Only free lanes are used. Only the scenario and A2AJ text reach a model.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

import a2aj
import cost
import errors
import llm
import models
import prompts
import queries
import report
import verify

MAX_INPUT_CHARS = 20000
MAX_KEEP = 5
MAX_REDOS = 1
DEFAULT_PROVIDER_ORDER = ("nvidia", "groq")

_HERE = Path(__file__).resolve().parent
_COST_FILE = _HERE.parents[1] / "tools" / "CASELAW_COST_2026-12.md"
_FIXTURES = _HERE / "fixtures"


@dataclass
class StepLog:
    step: str
    provider: str = ""
    model: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    seconds: float = 0.0
    error_code: str = ""
    note: str = ""


@dataclass
class Understanding:
    issues: list = field(default_factory=list)
    key_facts: list = field(default_factory=list)
    legal_tests: list = field(default_factory=list)


@dataclass
class Quote:
    citation: str
    name: str
    court: str
    year: str
    paragraph: str
    text: str
    issue: str = ""


@dataclass
class Answer:
    text: str
    citations: list = field(default_factory=list)
    provider: str = ""
    model: str = ""


@dataclass
class Verification:
    ok: bool = False
    checked: int = 0
    dropped: list = field(default_factory=list)
    error_codes: list = field(default_factory=list)
    critic_provider: str = ""
    critic_model: str = ""
    unsupported: list = field(default_factory=list)


class Context:
    """Everything one run needs: clients, logs and the artifacts between steps."""

    def __init__(self, llm_client=None, a2aj_client=None, **aliases):
        llm_client = llm_client or aliases.get("llm")
        a2aj_client = a2aj_client or aliases.get("a2aj")
        self.llm = llm_client or llm.LLMClient()
        self.a2aj = a2aj_client or a2aj.A2ajClient()
        self.logs = []
        self.scenario = ""
        self.answer_attempts = 0
        self.answer_provider = ""
        self.answer_model = ""
        self.final_answer = None
        self.verification = None
        self.understanding = None
        self.query_list = []
        self.hits = []
        self.kept = []
        self.quotes = []
        self.judgments = []
        self.estimate = {}


def _log_error(ctx, step, error, note=""):
    ctx.logs.append(StepLog(step, error_code=error.code,
                            note=note or error.message))


def _log_skipped_candidates(ctx):
    """Put candidate models skipped for this run into the Steps table."""
    skipped = getattr(ctx.llm, "skipped", None)
    if not skipped:
        return
    for step, provider, model, why in skipped:
        ctx.logs.append(StepLog(step, provider, model, note=why))
    del skipped[:]


def _model_call(ctx, step, prompt, note="",
                provider_order=DEFAULT_PROVIDER_ORDER):
    """Call one model step, log it, and return (result, parsed JSON)."""
    try:
        result = ctx.llm.call(step, prompt, provider_order=provider_order,
                              accept=llm.is_json_object)
    except errors.PipelineError as exc:
        _log_skipped_candidates(ctx)
        _log_error(ctx, step, exc, note)
        raise
    _log_skipped_candidates(ctx)
    try:
        data = llm.parse_json_object(result.content)
    except errors.PipelineError as exc:
        ctx.logs.append(StepLog(
            step, result.provider, result.model, result.tokens_in,
            result.tokens_out, result.seconds, exc.code, note))
        raise
    ctx.logs.append(StepLog(
        step, result.provider, result.model, result.tokens_in,
        result.tokens_out, result.seconds, "", note))
    return result, data


def step_understand(scenario, ctx):
    """Step 1: issues, key facts and legal tests from the scenario."""
    _, data = _model_call(ctx, "understand",
                          prompts.understand_prompt(scenario))
    understanding = Understanding(
        issues=[str(item) for item in data.get("issues") or []],
        key_facts=[str(item) for item in data.get("key_facts") or []],
        legal_tests=[str(item) for item in data.get("legal_tests") or []],
    )
    ctx.understanding = understanding
    return understanding


def step_queries(scenario, understanding, ctx):
    """Step 2: the query builder writes the A2AJ searches."""
    _, data = _model_call(ctx, "queries",
                          prompts.queries_prompt(scenario))
    proposed = data.get("queries") or data.get("search_terms") or []
    if not proposed and understanding.issues:
        proposed = [{"issue": issue, "terms": [issue]}
                    for issue in understanding.issues]
    built = queries.build_queries(proposed)
    ctx.query_list = built
    return built


def step_search(query_list, ctx):
    """Step 3: up to twelve polite A2AJ searches, then the hits."""
    hits = []
    seen = set()
    requests = 0
    error_code = ""
    for query in query_list:
        # Reserve a fetch for each usable hit, up to the keep limit.
        reserve = min(len(hits), MAX_KEEP, a2aj.MAX_FETCH_REQUESTS)
        used = ctx.a2aj.search_count + ctx.a2aj.fetch_count
        if reserve and used >= a2aj.MAX_REQUESTS - reserve:
            break
        if used >= a2aj.MAX_REQUESTS:
            error_code = errors.UC_S2
            break
        try:
            payload = ctx.a2aj.search(a2aj.search_params(query.text))
        except errors.PipelineError as exc:
            error_code = exc.code
            break
        requests += 1
        for hit in a2aj.parse_hits(payload):
            key = hit.citation or hit.url
            if key in seen:
                continue
            seen.add(key)
            hits.append(hit)
    ctx.logs.append(StepLog(
        "search", "a2aj", "search", error_code=error_code,
        note=f"{requests} search request(s)"))
    ctx.hits = hits
    return hits


def step_keep(hits, ctx):
    """Step 4: keep the five best hits from their titles and snippets."""
    if not hits:
        error = errors.PipelineError(errors.UC_S1, "search returned no hits")
        _log_error(ctx, "keep", error)
        raise error
    _, data = _model_call(ctx, "keep", prompts.keep_prompt(hits))
    keep = data.get("keep") or data.get("citations") or []
    by_citation = {hit.citation: hit for hit in hits}
    kept = []
    seen = set()
    for citation in keep:
        hit = by_citation.get(str(citation))
        if hit is None or hit.citation in seen:
            continue
        seen.add(hit.citation)
        kept.append(hit)
    if not kept:
        kept = sorted(hits, key=lambda hit: hit.score, reverse=True)
    ctx.kept = kept[:MAX_KEEP]
    return ctx.kept


def step_read(kept, ctx):
    """Step 5: fetch each kept judgment and pull quotes, one call each."""
    scenario = ctx.scenario
    quotes = []
    judgments = []
    for hit in kept[:a2aj.MAX_FETCH_REQUESTS]:
        try:
            judgment = a2aj.parse_judgment(ctx.a2aj.fetch(hit.citation))
        except errors.PipelineError as exc:
            _log_error(ctx, "read", exc, hit.citation)
            continue
        judgments.append(judgment)
        _, data = _model_call(
            ctx, "read", prompts.read_prompt(scenario, judgment.text),
            note=judgment.citation)
        for item in data.get("quotes") or []:
            if not isinstance(item, dict):
                continue
            text = (item.get("text") or "").strip()
            if not text:
                continue
            paragraph = (item.get("paragraph") or "").strip()
            if not paragraph:
                paragraph = verify.paragraph_for(text, judgment.text)
            quotes.append(Quote(
                citation=judgment.citation,
                name=judgment.name,
                court=judgment.court,
                year=(judgment.date or "")[:4],
                paragraph=paragraph,
                text=text,
            ))
    if not quotes:
        error = errors.PipelineError(errors.UC_J1,
                                     "no quotation could be read")
        _log_error(ctx, "read", error)
        raise error
    ctx.quotes = quotes
    ctx.judgments = judgments
    return quotes


def step_answer(scenario, quotes, ctx):
    """Step 6: write the answer from the verified quotes only."""
    result, data = _model_call(
        ctx, "answer", prompts.answer_prompt(scenario, quotes))
    ctx.answer_attempts += 1
    ctx.answer_provider = result.provider
    ctx.answer_model = result.model
    answer = Answer(
        text=str(data.get("answer") or ""),
        citations=[str(item) for item in data.get("citations") or []],
        provider=result.provider,
        model=result.model,
    )
    ctx.final_answer = answer
    return answer


def step_verify(answer, quotes, judgments, ctx):
    """Step 7: code-check every quote, then a critic on the other lane."""
    by_citation = {judgment.citation: judgment for judgment in judgments}
    bad = []
    for quote in quotes:
        judgment = by_citation.get(quote.citation)
        if judgment is None or not verify.quote_in_text(quote.text,
                                                        judgment.text):
            bad.append(quote)

    error_codes = []
    dropped = [quote.text for quote in bad]
    good = [quote for quote in quotes if quote not in bad]
    unhandled = False
    final = answer

    if bad:
        error_codes.append(errors.UC_Q1)
        ctx.logs.append(StepLog(
            "verify", error_code=errors.UC_Q1,
            note=f"dropped {len(bad)} quote(s) not found in the judgment"))
        if not good:
            unhandled = True
        elif ctx.answer_attempts <= MAX_REDOS:
            final = step_answer(ctx.scenario, good, ctx)
        else:
            unhandled = True

    quotes_used = good
    critic_provider = (models.other_provider(final.provider)
                       if final.provider else "groq")
    critic_model = ""
    unsupported = []
    critic_ok = True
    try:
        result, data = _model_call(
            ctx, "critic",
            prompts.critic_prompt(final.text, quotes_used),
            provider_order=(critic_provider,))
        critic_provider = result.provider
        critic_model = result.model
        unsupported = [str(item) for item in data.get("unsupported") or []]
    except errors.PipelineError as exc:
        error_codes.append(exc.code)
        critic_ok = False

    if unsupported:
        error_codes.append(errors.UC_C1)

    verification = Verification(
        ok=bool(critic_ok and not unsupported and not unhandled),
        checked=len(quotes_used),
        dropped=dropped,
        error_codes=error_codes,
        critic_provider=critic_provider,
        critic_model=critic_model,
        unsupported=unsupported,
    )
    ctx.verification = verification
    ctx.final_answer = final
    ctx.quotes = quotes_used
    return verification


def _load_prices():
    try:
        return cost.parse_prices(_COST_FILE.read_text(encoding="utf-8"))
    except OSError:
        return {}


def run(scenario, ctx=None):
    """Run the seven steps and return the Markdown report."""
    scenario = scenario or ""
    if len(scenario) > MAX_INPUT_CHARS:
        raise errors.PipelineError(
            errors.UC_U1,
            f"the scenario is {len(scenario)} characters; the limit is "
            f"{MAX_INPUT_CHARS}")
    ctx = ctx or Context()
    ctx.scenario = scenario

    try:
        understanding = step_understand(scenario, ctx)
        query_list = step_queries(scenario, understanding, ctx)
        hits = step_search(query_list, ctx)
        kept = step_keep(hits, ctx)
        quotes = step_read(kept, ctx)
        answer = step_answer(scenario, quotes, ctx)
        step_verify(answer, quotes, ctx.judgments, ctx)
    except errors.PipelineError as exc:
        # The steps run so far go with the error, so a failed run still shows
        # which step and which model stopped it (cli.py prints them).
        exc.logs = list(ctx.logs)
        raise

    estimate = cost.estimate(ctx.logs, _load_prices())
    ctx.estimate = estimate
    return report.build_report(
        scenario=scenario,
        answer=ctx.final_answer,
        quotes=ctx.quotes,
        cases=ctx.judgments,
        logs=ctx.logs,
        verification=ctx.verification,
        estimate=estimate,
    )


class FixtureLLM:
    """A model stand-in that replays the recorded responses in `fixtures/`."""

    def __init__(self, fixture_dir=None):
        self.fixture_dir = Path(fixture_dir or _FIXTURES)
        self.calls = []
        self.prompts = []
        self.requested_orders = []
        self._counts = {}

    def _fixture_name(self, step, index):
        if step == "read":
            return f"model_read_{index + 1}"
        if step == "answer":
            return "model_answer" if index == 0 else "model_answer_redo"
        return f"model_{step}"

    def call(self, step, prompt, provider_order=DEFAULT_PROVIDER_ORDER,
             **_):
        self.calls.append(step)
        self.prompts.append(prompt)
        self.requested_orders.append((step, tuple(provider_order)))
        index = self._counts.get(step, 0)
        self._counts[step] = index + 1
        path = self.fixture_dir / (self._fixture_name(step, index) + ".json")
        payload = json.loads(path.read_text(encoding="utf-8"))
        recorded = payload.get("_recorded") or {}
        usage = payload.get("usage") or {}
        choices = payload.get("choices") or [{}]
        message = choices[0].get("message") or {}
        provider = recorded.get("provider", "nvidia")
        order = tuple(provider_order or ())
        if order and provider not in order:
            # A recorded reply stands in for whichever provider the engine asked
            # for, so the tests check the engine's choice, not the fixture's label.
            provider = order[0]
        return llm.ModelResult(
            provider=provider,
            model=recorded.get("model", "fixture-model"),
            tier=recorded.get("tier", "cheap"),
            content=message.get("content") or "",
            tokens_in=int(usage.get("prompt_tokens") or 0),
            tokens_out=int(usage.get("completion_tokens") or 0),
            seconds=0.0,
        )


_FETCH_FIXTURES = {
    "2020 BCCA 001": "a2aj_fetch_1.json",
    "2021 BCSC 002": "a2aj_fetch_2.json",
    "2022 BCCA 003": "a2aj_fetch_3.json",
}


def _fixture_transport(fixture_dir):
    def transport(url, params):
        if url == a2aj.SEARCH_URL:
            path = fixture_dir / "a2aj_search_1.json"
            if not path.exists():
                path = fixture_dir / "a2aj_search_2.json"
            return 200, json.loads(path.read_text(encoding="utf-8"))
        if url == a2aj.FETCH_URL:
            citation = (params or {}).get("citation")
            name = _FETCH_FIXTURES.get(citation)
            if not name:
                return 404, None
            path = fixture_dir / name
            return 200, json.loads(path.read_text(encoding="utf-8"))
        return 404, None
    return transport


def run_offline(scenario, fixture_dir=None):
    """Run the whole pipeline from recorded fixtures; no network."""
    fixture_dir = Path(fixture_dir or _FIXTURES)
    ctx = Context(
        llm_client=FixtureLLM(fixture_dir),
        a2aj_client=a2aj.A2ajClient(
            transport=_fixture_transport(fixture_dir),
            sleep=lambda seconds: None,
            min_interval=0,
            max_retries=0),
    )
    return run(scenario, ctx), ctx
