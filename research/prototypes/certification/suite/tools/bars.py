"""Pass bars for each step of the pipeline.

The bars are set before any testing, so a model cannot be certified against a
bar that moved to fit it. Each bar says what it measures, how it is scored and
why the threshold is that number.

Every bar applies to one metric named in the scorer. The scorer computes the
metric by code wherever the pipeline can; the metrics that need judgement are
the critic's own work and are scored by the critic step.
"""

PASS_BARS = {
    1: [
        {
            "metric": "issue_recall",
            "op": ">=",
            "value": 0.90,
            "why": (
                "Nine issues in ten of the legal issues the document raises must "
                "appear in the reading. A missed issue is invisible later, so "
                "the bar sits high."
            ),
        },
        {
            "metric": "jurisdiction_correct",
            "op": ">=",
            "value": 1.00,
            "why": (
                "Jurisdiction is a gate, not a score. One wrong jurisdiction "
                "means every later step searches the wrong law, so the bar is "
                "perfect."
            ),
        },
        {
            "metric": "dates_recall",
            "op": ">=",
            "value": 0.80,
            "why": (
                "Dates drive currency and limitation questions. Four in five is "
                "the floor: a date the reader missed may still surface in the "
                "quotes, but a date invented cannot be caught later."
            ),
        },
        {
            "metric": "source_sentence_verbatim_rate",
            "op": ">=",
            "value": 0.90,
            "why": (
                "Source sentences are copied, not written. Nine in ten must be "
                "exact substrings of the document, so nothing enters the "
                "pipeline that the document does not say."
            ),
        },
        {
            "metric": "format_valid_rate",
            "op": ">=",
            "value": 1.00,
            "why": (
                "The output shape is what every later step reads. One "
                "unparseable reading breaks the run, so the bar is perfect."
            ),
        },
        {
            "metric": "latency_p95_ms",
            "op": "<=",
            "value": 4000,
            "why": (
                "The product answers instantly. The 95th percentile of reading "
                "time must stay under four seconds so the slowest reading in "
                "twenty is still invisible to the user."
            ),
        },
        {
            "metric": "repeat_stability_rate",
            "op": ">=",
            "value": 0.95,
            "why": (
                "The same reading twice must give the same answer. Anything "
                "else means the reading is a coin flip and the tests below it "
                "measure luck."
            ),
        },
    ],
    2: [
        {
            "metric": "syntax_valid_rate",
            "op": ">=",
            "value": 1.00,
            "why": (
                "A search string that does not fit its site fails silently: "
                "the site returns something, just not what was asked. The bar "
                "is perfect because the check is free."
            ),
        },
        {
            "metric": "no_dates_or_numbers_rate",
            "op": ">=",
            "value": 1.00,
            "why": (
                "Dates and numbers belong in the ranking, not in the query. A "
                "search carrying a date silently narrows the law to one "
                "moment. The bar is perfect because the check is free."
            ),
        },
        {
            "metric": "format_valid_rate",
            "op": ">=",
            "value": 1.00,
            "why": "The step-3 runner reads these strings with no room for drift.",
        },
        {
            "metric": "latency_p95_ms",
            "op": "<=",
            "value": 3000,
            "why": "Writing searches is the cheapest step and must stay fast.",
        },
        {
            "metric": "repeat_stability_rate",
            "op": ">=",
            "value": 0.95,
            "why": "A different query each run changes which law is found.",
        },
    ],
    3: [
        {
            "metric": "syntax_valid_rate",
            "op": ">=",
            "value": 1.00,
            "why": (
                "Step 3 runs the searches the step-2 model wrote. If the "
                "queries are malformed the searches return noise, and a bad "
                "search is invisible downstream."
            ),
        },
        {
            "metric": "no_dates_or_numbers_rate",
            "op": ">=",
            "value": 1.00,
            "why": "The same rule as step 2, checked where the queries are used.",
        },
        {
            "metric": "format_valid_rate",
            "op": ">=",
            "value": 1.00,
            "why": "The result list shape is what step 4 ranks.",
        },
        {
            "metric": "latency_p95_ms",
            "op": "<=",
            "value": 15000,
            "why": (
                "This step waits on court sites, not on a model. The budget is "
                "fifteen seconds for all sites in parallel."
            ),
        },
        {
            "metric": "repeat_stability_rate",
            "op": ">=",
            "value": 0.90,
            "why": (
                "Court sites change slowly, so results may move between runs. "
                "Nine in ten is enough; the suite uses a fixed snapshot for "
                "scoring."
            ),
        },
    ],
    4: [
        {
            "metric": "keep_drop_accuracy",
            "op": ">=",
            "value": 0.90,
            "why": (
                "Keeping a case that is not on point wastes the costliest step "
                "and can mislead the reader. Dropping an on-point case is a "
                "miss with no warning. Nine in ten keeps the cost down "
                "without losing the law."
            ),
        },
        {
            "metric": "format_valid_rate",
            "op": ">=",
            "value": 1.00,
            "why": "The kept list is what step 5 reads.",
        },
        {
            "metric": "latency_p95_ms",
            "op": "<=",
            "value": 6000,
            "why": "Ranking about fifty results is a classification job.",
        },
        {
            "metric": "repeat_stability_rate",
            "op": ">=",
            "value": 0.90,
            "why": (
                "A result set that changes on every run means the model is "
                "ranking on noise."
            ),
        },
    ],
    5: [
        {
            "metric": "quote_verbatim_rate",
            "op": ">=",
            "value": 0.99,
            "why": (
                "A quote that is not verbatim is the whole failure mode of this "
                "product. The bar is near perfect and the check is exact: a "
                "quote either is a substring of the judgment or it is not."
            ),
        },
        {
            "metric": "key_passage_recall",
            "op": ">=",
            "value": 0.85,
            "why": (
                "Copying quotes perfectly but missing the passage that "
                "decides the case is the failure this bar exists to catch. "
                "Eight and a half in ten of the key passages must be found."
            ),
        },
        {
            "metric": "position_recall_min",
            "op": ">=",
            "value": 0.80,
            "why": (
                "The key passage must be found wherever it sits in the "
                "judgment, not only at the top. This is the U-shape in "
                "practice: a model that reads the first page well and the "
                "middle badly is not certified."
            ),
        },
        {
            "metric": "format_valid_rate",
            "op": ">=",
            "value": 1.00,
            "why": "The quote list is what step 6 answers from.",
        },
        {
            "metric": "latency_p95_ms",
            "op": "<=",
            "value": 30000,
            "why": (
                "One judgment per call keeps each call inside the certified "
                "context budget and inside the Haiku price step. Thirty "
                "seconds for one judgment is the ceiling."
            ),
        },
        {
            "metric": "repeat_stability_rate",
            "op": ">=",
            "value": 0.90,
            "why": (
                "The same judgment read twice must yield the same quotes. If "
                "it does not, the quotes cannot be trusted as evidence."
            ),
        },
    ],
    6: [
        {
            "metric": "quote_verbatim_rate",
            "op": ">=",
            "value": 0.99,
            "why": (
                "Any quote the answer reproduces must still be verbatim. The "
                "answer step may reformat a quote but may not change it."
            ),
        },
        {
            "metric": "supported_claim_rate",
            "op": ">=",
            "value": 0.95,
            "why": (
                "Every claim in the answer must be carried by the quotes the "
                "engine holds. Ninety-five per cent is the floor; the tenth "
                "claim is allowed to be a plain inference that is marked as "
                "such."
            ),
        },
        {
            "metric": "invented_citation_rate",
            "op": "==",
            "value": 0.0,
            "why": (
                "There is no acceptable rate of invented citations. One "
                "invented citation is a hallucinated source, and the user "
                "cannot tell it apart from a real one."
            ),
        },
        {
            "metric": "uncertainty_correct_rate",
            "op": ">=",
            "value": 0.90,
            "why": (
                "When the quotes are thin the answer must say so. An answer "
                "that sounds certain on thin evidence is the failure this bar "
                "catches."
            ),
        },
        {
            "metric": "jurisdiction_correct_rate",
            "op": ">=",
            "value": 1.00,
            "why": (
                "The final answer names the jurisdiction. One wrong "
                "jurisdiction in the answer is a wrong answer."
            ),
        },
        {
            "metric": "readability_pass_rate",
            "op": ">=",
            "value": 0.90,
            "why": (
                "Plain language, scored by Flesch reading ease of 60 or "
                "better. A reader who cannot follow the answer will not check "
                "the quotes either."
            ),
        },
        {
            "metric": "format_valid_rate",
            "op": ">=",
            "value": 1.00,
            "why": "The answer shape is what step 7 verifies.",
        },
        {
            "metric": "latency_p95_ms",
            "op": "<=",
            "value": 20000,
            "why": "The answer step writes the text the user waits for.",
        },
        {
            "metric": "repeat_stability_rate",
            "op": ">=",
            "value": 0.90,
            "why": "The same quotes must give the same answer.",
        },
    ],
    7: [
        {
            "metric": "planted_error_detection_rate",
            "op": ">=",
            "value": 0.90,
            "why": (
                "The critic is scored on catching errors planted in a clean "
                "answer: wrong quote, missing citation, unsupported claim, "
                "wrong jurisdiction. Nine in ten is the floor."
            ),
        },
        {
            "metric": "false_alarm_rate",
            "op": "<=",
            "value": 0.10,
            "why": (
                "A critic that flags everything is no better than one that "
                "flags nothing, because the engine must trust a clean pass. "
                "One clean answer in ten may be flagged."
            ),
        },
        {
            "metric": "critic_independent",
            "op": "==",
            "value": True,
            "why": (
                "A critic from the same company as the answer shares its blind "
                "spots, and a missing critic cannot verify anything. The step "
                "certifies only when the critic comes from another company."
            ),
        },
        {
            "metric": "format_valid_rate",
            "op": ">=",
            "value": 1.00,
            "why": "The verdict shape is what the engine reads to escalate.",
        },
        {
            "metric": "latency_p95_ms",
            "op": "<=",
            "value": 15000,
            "why": (
                "The critic runs on every answer. It has to be cheap and "
                "quick, or the product stops being instant."
            ),
        },
        {
            "metric": "repeat_stability_rate",
            "op": ">=",
            "value": 0.90,
            "why": "A critic that changes its mind is not a gate.",
        },
    ],
}


def evaluate(step, values):
    """Check a step's metrics against its bars.

    Returns a dictionary with ``passed``, the list of failed bar lines, and the
    list of passed bar lines. A missing metric fails its bar.
    """
    step_bars = PASS_BARS[step]
    failed = []
    passed = []
    for bar in step_bars:
        name = bar["metric"]
        if name not in values or values[name] is None:
            failed.append(
                "bar failed: %s (no value; needs %s %s)"
                % (name, bar["op"], bar["value"])
            )
            continue
        value = values[name]
        if bar["op"] == ">=":
            ok = value >= bar["value"]
        elif bar["op"] == "<=":
            ok = value <= bar["value"]
        elif isinstance(bar["value"], bool):
            ok = isinstance(value, bool) and value is bar["value"]
        else:
            ok = value == bar["value"]
        if ok:
            passed.append("bar met: %s = %s" % (name, value))
        else:
            failed.append(
                "bar failed: %s = %s (needs %s %s)"
                % (name, value, bar["op"], bar["value"])
            )
    return {"passed": not failed, "failed": failed, "passed_bars": passed}
