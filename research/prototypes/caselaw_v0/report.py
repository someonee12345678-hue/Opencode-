"""Render one run as the Markdown report the issue asks for.

The report always opens with the banner, then the answer, the cases used,
one row per step, the paid-model cost estimate and the verification
result. Nothing here touches the network.
"""

from prompts import BANNER


def _get(item, name, default=""):
    if isinstance(item, dict):
        return item.get(name, default)
    return getattr(item, name, default)


def _quote_block(quote):
    where = _get(quote, "name")
    court = _get(quote, "court")
    year = _get(quote, "year")
    paragraph = _get(quote, "paragraph")
    citation = _get(quote, "citation")
    place = ", ".join(part for part in (where, court, year) if part)
    if paragraph:
        place += f", para {paragraph}"
    if citation:
        place += f" ({citation})"
    return f'- "{_get(quote, "text")}"\n  - {place}'


def _case_line(case):
    name = _get(case, "name") or "Unnamed made-up case"
    court = _get(case, "court")
    year = _get(case, "year")
    citation = _get(case, "citation")
    url = _get(case, "url")
    if not year:
        date = _get(case, "date")
        year = date[:4] if date else ""
    bits = [part for part in (court, year) if part]
    line = f"- **{name}**"
    if bits:
        line += " — " + ", ".join(bits)
    if citation:
        line += f" — {citation}"
    if url:
        line += f" — <{url}>"
    return line


def step_table(logs):
    """The Steps table: one row per model or search step."""
    lines = [
        "| Step | Model | Tokens in | Tokens out | Seconds | Error | Note |",
        "|---|---|---:|---:|---:|---|---|",
    ]
    for log in logs:
        model = _get(log, "model") or "—"
        provider = _get(log, "provider")
        label = f"{provider}/{model}" if provider else model
        note = _get(log, "note") or "—"
        lines.append(
            f"| {_get(log, 'step')} | {label} | {_get(log, 'tokens_in', 0)} "
            f"| {_get(log, 'tokens_out', 0)} "
            f"| {float(_get(log, 'seconds', 0.0)):.2f} "
            f"| {_get(log, 'error_code') or '—'} | {note} |")
    return lines


def build_report(scenario, answer, quotes, cases, logs, verification,
                 estimate):
    """Return the full Markdown report for this run."""
    lines = [
        "# Case-law engine report",
        "",
        f"> {BANNER}",
        "",
    ]

    lines += ["## Answer", "", _get(answer, "text") or "_No answer produced._", ""]
    if quotes:
        lines += ["### Quoted support", ""]
        lines += [_quote_block(quote) for quote in quotes]
        lines.append("")

    lines += ["## Cases used", ""]
    if cases:
        lines += [_case_line(case) for case in cases]
    else:
        lines.append("_No cases were used._")
    lines.append("")

    lines += ["## Steps", ""] + step_table(logs) + [""]

    lines += ["## Estimated cost if paid models had been used", ""]
    total = estimate.get("total", 0.0)
    cheapest = estimate.get("total_provider") or ""
    if cheapest:
        lines.append(
            f"Cheapest **Best** set-up: **${total:.4f}** ({cheapest}).")
    else:
        lines.append("No prices were available, so the estimate is $0.00.")
    providers = estimate.get("providers") or {}
    if providers:
        lines += [
            "",
            "| Provider | Balanced | Best |",
            "|---|---:|---:|",
        ]
        for name, values in sorted(providers.items()):
            lines.append(
                f"| {name} | ${values.get('balanced', 0.0):.4f} "
                f"| ${values.get('best', 0.0):.4f} |")
        lines.append("")
        lines.append(
            "Measured tokens from this run, priced from "
            "`research/tools/CASELAW_COST_2026-12.md` §4b.")
    lines.append("")

    lines += ["## Verification", ""]
    result = "PASS" if _get(verification, "ok") else "FAIL"
    lines.append(f"- Result: **{result}**")
    lines.append(f"- Quotes checked: {_get(verification, 'checked', 0)}")
    dropped = _get(verification, "dropped") or []
    if dropped:
        lines.append(f"- Dropped quotes: {len(dropped)}")
        for text in dropped:
            lines.append(f'  - "{text}"')
    else:
        lines.append("- Dropped quotes: none")
    codes = _get(verification, "error_codes") or []
    lines.append(f"- Error codes: {', '.join(codes) if codes else 'none'}")
    critic_provider = _get(verification, "critic_provider")
    critic_model = _get(verification, "critic_model")
    if critic_provider or critic_model:
        lines.append(
            f"- Critic: {critic_provider}/{critic_model}".rstrip("/"))
    unsupported = _get(verification, "unsupported") or []
    if unsupported:
        lines.append("- Unsupported claims:")
        lines += [f"  - {claim}" for claim in unsupported]
    else:
        lines.append("- Unsupported claims: none")
    lines.append("")

    if scenario:
        lines += ["## Scenario (made up)", "", scenario, ""]

    return "\n".join(lines).rstrip() + "\n"
