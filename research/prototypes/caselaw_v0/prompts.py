"""The prompts the engine sends to a model.

Every prompt is a fixed instruction plus text that is already allowed to
leave the machine: the scenario the user typed, text fetched from A2AJ,
and the short artifacts this pipeline derives from them (issues, query
terms, hit lists, quotes, the draft answer). Nothing else is sent: no
files, no paths, no environment, no keys.
"""

BANNER = "Made-up test facts only. Not legal advice."

_RULES = (
    "All the facts below are invented for a test. Do not give legal advice. "
    "Reply with one JSON object and nothing else."
)


def understand_prompt(scenario):
    """Step 1: turn the scenario into issues, facts and legal tests."""
    return (
        _RULES + "\n\n"
        "Scenario:\n" + scenario + "\n\n"
        "Reply with this JSON shape:\n"
        '{"issues": ["..."], "key_facts": ["..."], "legal_tests": ["..."]}\n\n'
        "- issues: the legal questions the facts raise, one short phrase each.\n"
        "- key_facts: the facts that matter, as short phrases.\n"
        "- legal_tests: the legal tests or doctrines a court would apply.\n"
    )


def queries_prompt(scenario):
    """Step 2: propose search terms, one group per issue."""
    return (
        _RULES + "\n\n"
        "Scenario:\n" + scenario + "\n\n"
        "Propose search terms for a case-law search.\n"
        "Reply with this JSON shape:\n"
        '{"queries": [{"issue": "...", "terms": ["...", "..."]}]}\n\n'
        "Rules for the terms:\n"
        "- keep every term with its own issue; never mix issues;\n"
        "- never put a date, an age, a section number or any other number in "
        "a term;\n"
        "- use words a judgment would contain, two to five words each;\n"
        "- give at most three terms per issue and at most four issues.\n"
    )


def keep_prompt(hits):
    """Step 4: rank the hits on their titles and snippets."""
    lines = []
    for hit in hits:
        lines.append(
            "- citation: " + hit.citation
            + " | case: " + hit.name
            + " | court: " + hit.court
            + " | snippet: " + hit.snippet
        )
    return (
        _RULES + "\n\n"
        "Search results:\n" + "\n".join(lines) + "\n\n"
        "Rank the results by how likely they are to answer the question. "
        "Reply with this JSON shape:\n"
        '{"keep": ["citation", "..."], "reasons": {"citation": "why"}}\n\n'
        "List at most five citations, best first. Leave out the rest.\n"
    )


def read_prompt(scenario, judgment_text):
    """Step 5: pull exact quotations out of one judgment."""
    return (
        _RULES + "\n\n"
        "Scenario:\n" + scenario + "\n\n"
        "Judgment:\n" + judgment_text + "\n\n"
        "Pull the exact sentences from this judgment that answer the "
        "scenario. Copy every quotation word for word from the judgment "
        "text. Reply with this JSON shape:\n"
        '{"quotes": [{"text": "...", "paragraph": "..."}]}\n\n'
        "- text: the quotation, copied word for word, with no ellipsis.\n"
        "- paragraph: the paragraph number in square brackets, if the "
        "judgment has one; otherwise an empty string.\n"
        "- give at most three quotations.\n"
    )


def answer_prompt(scenario, quotes):
    """Step 6: write the answer from the quotations only."""
    lines = []
    for quote in quotes:
        lines.append(
            "- " + quote.citation + " | " + quote.name + " | " + quote.court
            + " | " + quote.year + " | paragraph " + (quote.paragraph or "unknown")
            + " | " + quote.text
        )
    return (
        _RULES + "\n\n"
        "Scenario:\n" + scenario + "\n\n"
        "Verified quotations:\n" + "\n".join(lines) + "\n\n"
        "Write the answer using only these quotations. Do not add any fact, "
        "rule or case that is not in them. Cite each quotation you use as "
        "case name, court, year, and paragraph when the paragraph is known. "
        "Reply with this JSON shape:\n"
        '{"answer": "markdown text", "citations": ["2020 BCCA 001"]}\n'
    )


def critic_prompt(answer_text, quotes):
    """Step 7: check every claim in the answer against the quotations."""
    lines = []
    for quote in quotes:
        lines.append("- " + quote.citation + " | " + quote.text)
    return (
        _RULES + "\n\n"
        "Draft answer:\n" + answer_text + "\n\n"
        "Quotations:\n" + "\n".join(lines) + "\n\n"
        "Check every claim in the draft answer against the quotations. "
        "Reply with this JSON shape:\n"
        '{"unsupported": ["claim that no quotation supports"], "notes": "..."}\n\n'
        "List a claim only when no quotation supports it. If every claim is "
        "supported, return an empty list.\n"
    )
