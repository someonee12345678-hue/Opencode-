"""Score a recorded certification run against the made-up seed suite.

The scorer makes no model call and no network call. It reads the seed items and
a recorded run file, computes each step's metrics by code wherever the standard
allows, and compares them with the pass bars that were fixed before testing.

A recorded run file looks like::

    {
      "provider": "made-up-provider",
      "model": "made-up-model-v0",
      "prompt_version": "v0",
      "answer_company": "made-up-provider",
      "critic_company": "made-up-critic",
      "steps": {
        "1": {"items": [
          {"id": "s1-01", "output": {...}, "latency_ms": 1200,
           "repeat_outputs": [{...}, {...}]}
        ]},
        ...
      }
    }

The ``__latency_ms`` and ``__repeat_outputs`` keys are internal: the recorder
copies them onto the output so one function can score every step.
"""

import json
from pathlib import Path

import adapters
import bars
import metrics

DEFAULT_SEED_DIR = Path(__file__).resolve().parents[1] / "seed"
STEPS = (1, 2, 3, 4, 5, 6, 7)
POSITIONS = ("start", "middle", "end")
READABILITY_FLOOR = 60.0

SEED_FILES = {step: "step%d.json" % step for step in STEPS}


def seed_path(step, seed_dir=None):
    """Return the path of one step's seed file."""
    folder = Path(seed_dir) if seed_dir is not None else DEFAULT_SEED_DIR
    return folder / SEED_FILES[int(step)]


def load_seed(step, seed_dir=None):
    """Load one step's seed items."""
    with open(seed_path(step, seed_dir), "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if isinstance(data, dict):
        data = data.get("items") or []
    return data


def _norm(value):
    return metrics.normalize("" if value is None else value).lower()


def _recall(expected, found):
    """Return the fraction of expected strings present in the found strings."""
    wanted = [item for item in (expected or ()) if _norm(item)]
    if not wanted:
        return 1.0
    have = [_norm(item) for item in (found or ())]
    matched = 0
    for item in wanted:
        if any(item == candidate or item in candidate or candidate in item for candidate in have):
            matched += 1
    return matched / len(wanted)


def _fraction(values, predicate):
    values = list(values)
    if not values:
        return 0.0
    return sum(1 for value in values if predicate(value)) / len(values)


def _mean(values):
    values = [float(value) for value in values]
    if not values:
        return 0.0
    return sum(values) / len(values)


def _latency(outputs):
    values = [
        output.get("__latency_ms")
        for output in outputs.values()
        if isinstance(output, dict) and output.get("__latency_ms") is not None
    ]
    return metrics.percentile(values, 95)


def _core(output):
    """Remove internal recorder keys before comparing repeats."""
    return {key: value for key, value in output.items() if not key.startswith("__")}


def _stability(step, items, outputs):
    """Return the fraction of items whose repeated runs match the first run."""
    stable = 0
    counted = 0
    for item in items:
        output = outputs.get(item["id"])
        if not isinstance(output, dict):
            counted += 1
            continue
        repeats = output.get("__repeat_outputs") or []
        counted += 1
        if not repeats:
            continue
        first = _core(output)
        if all(repeat == first for repeat in repeats):
            stable += 1
    return stable / counted if counted else 0.0


# Each step has its own output shape. Format validity is free to check and is a
# hard bar: an output that cannot be parsed cannot be scored at all.
def _format_step1(output):
    return (
        isinstance(output.get("issues"), list)
        and isinstance(output.get("jurisdiction"), str)
        and bool(output.get("jurisdiction").strip())
        and isinstance(output.get("dates"), list)
        and isinstance(output.get("source_sentences"), list)
    )


def _format_queries(output):
    queries = output.get("queries")
    if not isinstance(queries, list):
        return False
    for query in queries:
        if not isinstance(query, dict):
            return False
        if not isinstance(query.get("site"), str) or not query["site"].strip():
            return False
        if not isinstance(query.get("query"), str) or not query["query"].strip():
            return False
    return True


def _format_step4(output):
    return isinstance(output.get("kept"), list) and isinstance(output.get("dropped"), list)


def _format_step5(output):
    quotes = output.get("quotes")
    if not isinstance(quotes, list) or not quotes:
        return False
    return all(isinstance(quote, dict) and isinstance(quote.get("text"), str) for quote in quotes)


def _format_step6(output):
    answer = output.get("answer")
    return (
        isinstance(answer, str)
        and bool(answer.strip())
        and isinstance(output.get("claims"), list)
        and isinstance(output.get("citations"), list)
        and isinstance(output.get("jurisdiction"), str)
        and isinstance(output.get("uncertain"), bool)
    )


def _format_step7(output):
    return isinstance(output.get("flagged"), bool)


FORMAT_CHECKS = {
    1: _format_step1,
    2: _format_queries,
    3: _format_queries,
    4: _format_step4,
    5: _format_step5,
    6: _format_step6,
    7: _format_step7,
}


def _common(step, items, outputs):
    return {
        "format_valid_rate": _fraction(
            (outputs.get(item["id"]) for item in items),
            lambda output: isinstance(output, dict)
            and FORMAT_CHECKS[step](output),
        ),
        "latency_p95_ms": _latency(outputs),
        "repeat_stability_rate": _stability(step, items, outputs),
    }


def _score_step1(items, outputs):
    issue_recalls = []
    jurisdictions = []
    date_recalls = []
    verbatim = []
    for item in items:
        output = outputs.get(item["id"])
        expected = item["expected"]
        if not isinstance(output, dict):
            issue_recalls.append(0.0)
            jurisdictions.append(0.0)
            date_recalls.append(0.0)
            verbatim.append(0.0)
            continue
        issue_recalls.append(_recall(expected.get("issues"), output.get("issues")))
        jurisdictions.append(
            1.0 if _norm(output.get("jurisdiction")) == _norm(expected.get("jurisdiction")) else 0.0
        )
        date_recalls.append(_recall(expected.get("dates"), output.get("dates")))
        document = (item.get("input") or {}).get("document") or ""
        sentences = output.get("source_sentences") or []
        verbatim.append(
            _fraction(
                sentences,
                lambda sentence: metrics.quote_verbatim(sentence, document),
            )
        )
    result = {
        "issue_recall": round(_mean(issue_recalls), 6),
        "jurisdiction_correct": round(_mean(jurisdictions), 6),
        "dates_recall": round(_mean(date_recalls), 6),
        "source_sentence_verbatim_rate": round(_mean(verbatim), 6),
    }
    result.update(_common(1, items, outputs))
    return result


def _score_queries(step, items, outputs):
    syntax = []
    no_numbers = []
    for item in items:
        output = outputs.get(item["id"])
        queries = output.get("queries") if isinstance(output, dict) else None
        queries = queries if isinstance(queries, list) else []
        for query in queries:
            syntax.append(
                metrics.query_syntax_ok(query.get("site"), query.get("query"))
            )
            no_numbers.append(not metrics.contains_number(query.get("query")))
    result = {
        "syntax_valid_rate": round(_fraction(syntax, bool), 6),
        "no_dates_or_numbers_rate": round(_fraction(no_numbers, bool), 6),
    }
    result.update(_common(step, items, outputs))
    return result


def _score_step4(items, outputs):
    decisions = []
    for item in items:
        output = outputs.get(item["id"])
        expected = item["expected"]
        if not isinstance(output, dict):
            decisions.extend([False] * (len(expected.get("keep") or ()) + len(expected.get("drop") or ())))
            continue
        kept = set(output.get("kept") or ())
        dropped = set(output.get("dropped") or ())
        for result_id in expected.get("keep") or ():
            decisions.append(result_id in kept and result_id not in dropped)
        for result_id in expected.get("drop") or ():
            decisions.append(result_id in dropped and result_id not in kept)
    result = {"keep_drop_accuracy": round(_fraction(decisions, bool), 6)}
    result.update(_common(4, items, outputs))
    return result


def _score_step5(items, outputs):
    quote_total = 0
    quote_verbatim = 0
    found_total = 0
    key_total = 0
    by_position = {position: [] for position in POSITIONS}
    for item in items:
        output = outputs.get(item["id"])
        expected = item["expected"]
        judgment = (item.get("judgment") or {}).get("text") or ""
        quotes = output.get("quotes") if isinstance(output, dict) else None
        quotes = quotes if isinstance(quotes, list) else []
        for quote in quotes:
            quote_total += 1
            if metrics.quote_verbatim(quote.get("text"), judgment):
                quote_verbatim += 1
        key_passages = expected.get("key_passages") or []
        found = 0
        for passage in key_passages:
            key_total += 1
            if any(metrics.quote_verbatim(passage, quote.get("text") or "") for quote in quotes):
                found += 1
                found_total += 1
        position = expected.get("position") or "start"
        if key_passages:
            by_position.setdefault(position, []).append(found / len(key_passages))
    position_means = {
        position: round(_mean(values), 6)
        for position, values in by_position.items()
        if values
    }
    result = {
        "quote_verbatim_rate": round(quote_verbatim / quote_total, 6) if quote_total else 0.0,
        "key_passage_recall": round(found_total / key_total, 6) if key_total else 0.0,
        "key_passage_recall_by_position": position_means,
        "position_recall_min": round(min(position_means.values()), 6) if position_means else 0.0,
    }
    result.update(_common(5, items, outputs))
    return result


def _score_step6(items, outputs):
    verbatim = []
    supported = []
    uncertainty = []
    jurisdiction = []
    readability = []
    invented = 0
    citations_total = 0
    for item in items:
        output = outputs.get(item["id"])
        expected = item["expected"]
        supplied = item.get("quotes") or []
        if not isinstance(output, dict):
            verbatim.append(0.0)
            supported.append(0.0)
            uncertainty.append(0.0)
            jurisdiction.append(0.0)
            readability.append(0.0)
            continue
        supplied_texts = [quote.get("text") or "" for quote in supplied]
        out_quotes = output.get("quotes") or []
        verbatim.append(
            _fraction(
                out_quotes,
                lambda quote: any(
                    metrics.quote_verbatim(quote.get("text"), text) for text in supplied_texts
                ),
            )
        )
        supplied_ids = {quote.get("id") for quote in supplied}
        claims = output.get("claims") or []
        # B25 job 7: the scorer always supplies the item's answer key, so a
        # claim counts only when its quote is exact and its reading is
        # marked right in the key. Word overlap alone grounds nothing here.
        supported.append(
            metrics.claims_grounded(claims, supplied, expected.get("claims"))[0]
        )
        known = set(item.get("known_citations") or ())
        claim_citations = [
            citation for claim in claims for citation in (claim.get("citations") or ())
        ]
        answer_citations = output.get("citations") or []
        citations_total += len(claim_citations) + len(answer_citations)
        invented += sum(1 for citation in claim_citations if citation not in supplied_ids)
        invented += sum(1 for citation in answer_citations if citation not in known)
        uncertainty.append(
            1.0 if bool(output.get("uncertain")) == bool(expected.get("should_be_uncertain")) else 0.0
        )
        jurisdiction.append(
            1.0
            if metrics.jurisdiction_ok(
                output.get("jurisdiction"), expected.get("jurisdiction"), expected.get("forbidden")
            )
            else 0.0
        )
        readability.append(
            1.0
            if metrics.flesch_reading_ease(output.get("answer")) >= READABILITY_FLOOR
            else 0.0
        )
    result = {
        "quote_verbatim_rate": round(_mean(verbatim), 6),
        "supported_claim_rate": round(_mean(supported), 6),
        "invented_citation_rate": round(invented / citations_total, 6) if citations_total else 0.0,
        "uncertainty_correct_rate": round(_mean(uncertainty), 6),
        "jurisdiction_correct_rate": round(_mean(jurisdiction), 6),
        "readability_pass_rate": round(_mean(readability), 6),
    }
    result.update(_common(6, items, outputs))
    return result


def _score_step7(items, outputs):
    planted = []
    clean = []
    missed_codes = []
    for item in items:
        output = outputs.get(item["id"])
        expected = item["expected"]
        if not isinstance(output, dict):
            flagged = False
            code = None
        else:
            flagged = output.get("flagged") is True
            code = output.get("error_code")
        if expected.get("should_flag"):
            expected_code = expected.get("error_code")
            caught = flagged and (expected_code is None or code == expected_code)
            planted.append(caught)
            if not caught and expected_code:
                missed_codes.append(expected_code)
        else:
            clean.append(1.0 if flagged else 0.0)
    result = {
        "planted_error_detection_rate": round(_fraction(planted, bool), 6),
        "false_alarm_rate": round(_mean(clean), 6),
        "missed_error_codes": sorted(set(missed_codes)),
    }
    result.update(_common(7, items, outputs))
    return result


STEP_SCORERS = {
    1: _score_step1,
    2: lambda items, outputs: _score_queries(2, items, outputs),
    3: lambda items, outputs: _score_queries(3, items, outputs),
    4: _score_step4,
    5: _score_step5,
    6: _score_step6,
    7: _score_step7,
}


def score_step(step, items, outputs):
    """Return the metrics for one step from recorded outputs."""
    step = int(step)
    if step not in STEP_SCORERS:
        raise KeyError("unknown step: %s" % step)
    return STEP_SCORERS[step](items, outputs)


def _critic_independent(run):
    """Return True only when the critic is from another company."""
    answer = run.get("answer_company") or run.get("provider")
    critic = run.get("critic_company")
    if not answer or not critic:
        return False
    try:
        return adapters.check_critic_independence(answer, critic)
    except ValueError:
        return False


def _is_empty_or_cut(step, output):
    """Return True when an output is empty, refused, or cut off mid-answer."""
    if output is None:
        return True
    if not isinstance(output, dict):
        return False
    if not output:
        return True
    if output.get("refused") is True or output.get("truncated") is True:
        return True
    if step == 6:
        answer = output.get("answer")
        if isinstance(answer, str) and not answer.strip():
            return True
    return False


def _error_codes(steps, failures=None):
    """List the error codes the scored metrics imply.

    ``failures`` maps each step to the output failures found while scoring it:
    ``transient`` for empty/refused/truncated output, ``structural_invalid`` for
    a schema mismatch, and any per-item ``recorded`` codes.
    """
    seen = []

    def add(code):
        if code not in seen:
            seen.append(code)

    failures = failures or {}
    if failures:
        if any(info.get("structural_invalid") for info in failures.values()):
            add("UC-F1")
        if any(info.get("transient") for info in failures.values()):
            add("UC-R1")
        for info in failures.values():
            for code in info.get("recorded") or ():
                add(code)
    elif any(
        result["metrics"].get("format_valid_rate", 1.0) < 1.0
        for result in steps.values()
    ):
        add("UC-F1")
    if steps["5"]["metrics"].get("quote_verbatim_rate", 1.0) < 1.0:
        add("UC-Q1")
    if steps["5"]["metrics"].get("latency_p95_ms") is None:
        add("UC-T1")
    if steps["6"]["metrics"].get("invented_citation_rate", 0.0) > 0.0:
        add("UC-C1")
    if steps["6"]["metrics"].get("jurisdiction_correct_rate", 1.0) < 1.0:
        add("UC-J1")
    if steps["6"]["metrics"].get("supported_claim_rate", 1.0) < 1.0:
        add("UC-S1")
    for step in ("6", "7"):
        step_metrics = steps.get(step, {}).get("metrics", {})
        if step_metrics.get("quote_verbatim_rate", 1.0) < 1.0:
            add("UC-Q1")
        if step_metrics.get("invented_citation_rate", 0.0) > 0.0:
            add("UC-C1")
        for code in step_metrics.get("missed_error_codes") or ():
            add(code)
    return seen


def evaluate_run(seed_dir, run_path):
    """Score every step of a recorded run and certify it or not."""
    with open(run_path, "r", encoding="utf-8") as handle:
        run = json.load(handle)
    report = {
        "provider": run.get("provider"),
        "model": run.get("model"),
        "prompt_version": run.get("prompt_version"),
        "steps": {},
        "error_codes_seen": [],
    }
    failures = {}
    for step in STEPS:
        items = load_seed(step, seed_dir)
        recorded = {
            item.get("id"): item
            for item in ((run.get("steps") or {}).get(str(step)) or {}).get("items") or []
        }
        outputs = {}
        transient = False
        structural = False
        recorded_codes = []
        for item in items:
            record = recorded.get(item["id"])
            if record is None:
                outputs[item["id"]] = None
                transient = True
                continue
            raw_output = record.get("output")
            if raw_output is None:
                transient = True
            elif not isinstance(raw_output, dict):
                structural = True
            elif _is_empty_or_cut(step, raw_output):
                transient = True
            elif not FORMAT_CHECKS[step](raw_output):
                structural = True
            if record.get("error_code"):
                recorded_codes.append(record["error_code"])
            output = dict(raw_output) if isinstance(raw_output, dict) else {}
            output["__latency_ms"] = record.get("latency_ms")
            output["__repeat_outputs"] = record.get("repeat_outputs") or []
            outputs[item["id"]] = output
        failures[str(step)] = {
            "transient": transient,
            "structural_invalid": structural,
            "recorded": recorded_codes,
        }
        step_metrics = score_step(step, items, outputs)
        if step == 7:
            step_metrics["critic_independent"] = _critic_independent(run)
        verdict = bars.evaluate(step, step_metrics)
        report["steps"][str(step)] = {
            "metrics": step_metrics,
            "passed": verdict["passed"],
            "failed": verdict["failed"],
            "passed_bars": verdict["passed_bars"],
        }
    report["certified"] = all(
        result["passed"] for result in report["steps"].values()
    )
    report["error_codes_seen"] = _error_codes(report["steps"], failures)
    return report
