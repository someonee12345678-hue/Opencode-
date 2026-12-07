"""Error codes for the UCLRCDE Certified standard.

Every failure the pipeline can produce has one code. The code says what
happened, whether retrying it can help, and which step it belongs to.

Codes are the ones named in the issue, refined:

* UC-Q1 quote is not verbatim in the source judgment.
* UC-C1 a citation does not resolve to a judgment the engine holds.
* UC-J1 the answer applies the law of the wrong jurisdiction.
* UC-S1 the answer states a claim the supplied quotes do not support.
* UC-F1 the output does not match the format the step requires.
* UC-T1 the provider timed out, rate limited, returned an error, or dropped the
  model.
* UC-R1 the output was empty, refused, or cut off mid-answer.
* UC-D1 a live metric crossed its control limit: the model has drifted.

Only UC-T1 and UC-R1 are transient. A quote that is not verbatim stays not
verbatim, so retrying it changes nothing; UC-T1 and UC-R1 can clear by
themselves, so they are worth one retry before the engine spends money on a
better model.
"""

ERROR_CODES = {
    "UC-Q1": {
        "name": "quote not verbatim",
        "trigger": (
            "A quote taken from a judgment is not an exact substring of the "
            "judgment text after whitespace and quote-mark normalisation."
        ),
        "transient": False,
        "steps": (5, 6, 7),
        "detected_by": "code",
    },
    "UC-C1": {
        "name": "citation not found",
        "trigger": (
            "A citation in the answer names a judgment or paragraph the engine "
            "does not hold, so the citation cannot be checked against a source."
        ),
        "transient": False,
        "steps": (5, 6, 7),
        "detected_by": "code",
    },
    "UC-J1": {
        "name": "jurisdiction wrong",
        "trigger": (
            "The answer applies, or names, the law of a jurisdiction other than "
            "the one the question is about."
        ),
        "transient": False,
        "steps": (1, 6, 7),
        "detected_by": "code",
    },
    "UC-S1": {
        "name": "unsupported claim",
        "trigger": (
            "The answer states a claim that the supplied quotes do not support, "
            "or the answer says nothing when the evidence is too thin to support "
            "anything."
        ),
        "transient": False,
        "steps": (6, 7),
        "detected_by": "code",
    },
    "UC-F1": {
        "name": "format invalid",
        "trigger": (
            "The output is missing a required field, has a field of the wrong "
            "type, or cannot be parsed into the step's output shape."
        ),
        "transient": False,
        "steps": (1, 2, 3, 4, 5, 6, 7),
        "detected_by": "code",
    },
    "UC-T1": {
        "name": "timeout or provider failure",
        "trigger": (
            "The provider timed out, returned a rate limit or a server error, "
            "or the model has been deprecated or withdrawn from the provider's "
            "catalog. A deprecated model is treated as a provider failure: the "
            "engine moves to the next certified provider at the same tier."
        ),
        "transient": True,
        "steps": (1, 2, 3, 4, 5, 6, 7),
        "detected_by": "code",
    },
    "UC-R1": {
        "name": "empty, refused or truncated output",
        "trigger": (
            "The provider returned an empty answer, refused the request, or cut "
            "the answer off mid-sentence. A truncated answer is worse than a "
            "short one: the tail may hold the qualification."
        ),
        "transient": True,
        "steps": (1, 2, 3, 4, 5, 6, 7),
        "detected_by": "code",
    },
    "UC-D1": {
        "name": "drift canary failed",
        "trigger": (
            "A live metric for a model at a step crossed its control limit, or "
            "a daily canary question failed its expected answer. This is a "
            "signal about the model, not about one request."
        ),
        "transient": False,
        "steps": (1, 2, 3, 4, 5, 6, 7),
        "detected_by": "monitor",
    },
}


def get(code):
    """Return the registry entry for one error code."""
    return ERROR_CODES[code]


def is_transient(code):
    """Return True when retrying the same model can clear the failure."""
    return bool(ERROR_CODES[code]["transient"])


def codes_for_step(step):
    """Return the codes that can be raised at one pipeline step."""
    return [code for code, spec in ERROR_CODES.items() if step in spec["steps"]]


def transient_codes():
    """Return the codes worth retrying."""
    return [code for code, spec in ERROR_CODES.items() if spec["transient"]]
