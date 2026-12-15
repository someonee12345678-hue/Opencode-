#!/usr/bin/env python3
"""Build one Markdown report plus a JSON payload.

The report shows terms and their source sentences, the queries, kept results,
the dropped list, and the tap-to-search links. It never copies judgment text.
"""

import json
from pathlib import Path

from relevance import assess


RULES = [
    {
        "source": "A2AJ Canadian Legal Data API",
        "decision": "automatic search allowed",
        "note": ("Public search API, no key, 1,000 requests/hour and "
                 "5,000 requests/day per IP. Bulk work goes to HuggingFace."),
        "link": "https://api.a2aj.ca/docs",
    },
    {
        "source": "bccourts.ca judgment search",
        "decision": "tap-to-search link only",
        "note": ("No public API; POST/ASP.NET form with no GET shortcut. The "
                 "Court blocks search-engine indexing and gives no permission "
                 "for automated searches."),
        "link": "https://www.bccourts.ca/search_judgments.aspx",
    },
    {
        "source": "CanLII",
        "decision": "tap-to-search link only; API not used",
        "note": ("Terms prohibit systematic downloading, including by program. "
                 "The API is read-only metadata and has no keyword-search "
                 "endpoint."),
        "link": "https://www.canlii.org/en/info/terms.html",
    },
]


def _entry(result, assessment, query):
    return {
        "query_rank": query.rank,
        "query_source": query.source,
        "query_text": query.text,
        "result": result.to_dict(),
        "assessment": assessment.to_dict(),
    }


def build_payload(documents, terms, queries, runs, generated_at, rules=None):
    payload = {
        "generated_at": generated_at,
        "rules": rules or RULES,
        "documents": [
            {"doc_id": doc.doc_id, "title": doc.title}
            for doc in documents
        ],
        "terms": [term.to_dict() for term in terms],
        "queries": [query.to_dict() for query in queries],
        "runs": [],
        "kept": [],
        "dropped": [],
    }

    for run in runs:
        run_data = {
            "query": run.query.to_dict(),
            "mode": run.mode,
            "tap_url": run.tap_url,
            "tap_note": run.tap_note,
            "error": run.error,
            "response_status": run.response_status,
            "results": [],
        }
        for result in run.results:
            assessment = assess(result, run.query)
            entry = _entry(result, assessment, run.query)
            run_data["results"].append(entry)
            if assessment.keep:
                payload["kept"].append(entry)
            else:
                payload["dropped"].append(entry)
        payload["runs"].append(run_data)

    payload["kept"] = _dedupe(payload["kept"])
    kept_keys = {_key(item) for item in payload["kept"]}
    payload["dropped"] = [
        item for item in _dedupe(payload["dropped"])
        if _key(item) not in kept_keys
    ]
    payload["kept"].sort(
        key=lambda item: (-item["assessment"]["score"],
                          item["result"]["citation"])
    )
    payload["dropped"].sort(
        key=lambda item: (item["query_rank"], item["result"]["citation"])
    )
    return payload


def _key(entry):
    result = entry["result"]
    return result.get("citation") or result.get("url") or result.get("title")


def _dedupe(entries):
    """One row per citation; keep the first and the best score."""
    by_key = {}
    for entry in entries:
        key = _key(entry)
        current = by_key.get(key)
        if current is None:
            by_key[key] = entry
        elif entry["assessment"]["score"] > current["assessment"]["score"]:
            by_key[key] = entry
    return list(by_key.values())


def _cell(text):
    return str(text or "").replace("|", "\\|").replace("\n", " ")


def _quote(text):
    return " ".join(str(text or "").split())


def render_markdown(payload):
    lines = [
        "# UCLRCDE search-term builder — prototype report",
        "",
        f"Generated: {payload['generated_at']}",
        "",
        "This is an AI-assisted search-term builder, not AI research and not a "
        "scraper. It reads made-up documents, writes each source's own query "
        "syntax, auto-searches only A2AJ, and gives normal browser links for "
        "the other sources.",
        "",
        "## Rules used",
        "",
        "| Source | Decision | Why | Link |",
        "| --- | --- | --- | --- |",
    ]
    for rule in payload["rules"]:
        lines.append(
            f"| {_cell(rule['source'])} | {_cell(rule['decision'])} | "
            f"{_cell(rule['note'])} | {_cell(rule['link'])} |"
        )

    lines += [
        "",
        "## 1. Terms with source sentences",
        "",
        "Every quote below is checked against the document text at the recorded "
        "offset. A term whose quote is not verbatim is not allowed through.",
        "",
    ]
    docs = {doc["doc_id"]: doc["title"] for doc in payload["documents"]}
    current_doc = None
    for term in payload["terms"]:
        if term["source_doc"] != current_doc:
            current_doc = term["source_doc"]
            lines += [
                f"### {current_doc}",
                "",
                f"Document title: {_cell(docs.get(current_doc, ''))}",
                "",
            ]
        lines.append(
            f"- **{term['term']}** ({term['kind']}) — "
            f"{term['source_doc']}, offset {term['offset']}"
        )
        lines.append(f"  > {_quote(term['quote'])}")

    mode_by_rank = {
        run["query"]["rank"]: run["mode"] for run in payload["runs"]
    }

    lines += [
        "",
        "## 2. Queries (broad to narrow)",
        "",
        "| Rank | Source | Narrowness | Mode | Label | Query / A2AJ fields |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for query in payload["queries"]:
        mode = mode_by_rank.get(query["rank"], "unknown")
        detail = query["text"]
        if query["source"] == "a2aj":
            params = query.get("params", {})
            extra = ", ".join(
                f"{key}={value}" for key, value in params.items()
                if key != "query" and value not in (None, "")
            )
            detail = f"{detail}  [{extra}]"
        lines.append(
            f"| {query['rank']} | {_cell(query['source'])} | "
            f"{query['narrowness']} | {_cell(mode)} | {_cell(query['label'])} | "
            f"`{_cell(detail)}` |"
        )

    lines += [
        "",
        "## 3. Kept results",
        "",
    ]
    if not payload["kept"]:
        lines.append("_No kept results._")
    for entry in payload["kept"]:
        result = entry["result"]
        assessment = entry["assessment"]
        lines += [
            f"- **{_cell(result['citation'])}** — "
            f"{_cell(result['court'])}, {_cell(result['date'])}. "
            f"{_cell(result['title'])}",
            f"  - Query: #{entry['query_rank']} ({entry['query_source']})",
            f"  - Reason: {_cell(assessment['reason'])}",
        ]
        if result.get("snippet"):
            lines.append(f"  - Snippet: {_quote(result['snippet'])}")
        if result.get("url"):
            lines.append(f"  - Link: {result['url']}")

    lines += [
        "",
        "## 4. Dropped results",
        "",
        "The dropped list is deliberately shown so the cut is visible.",
        "",
        "| Query | Citation | Court | Date | Title | Reason |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    if not payload["dropped"]:
        lines.append("| — | _None_ | — | — | — | — |")
    for entry in payload["dropped"]:
        result = entry["result"]
        assessment = entry["assessment"]
        lines.append(
            f"| {entry['query_rank']} | {_cell(result['citation'])} | "
            f"{_cell(result['court'])} | {_cell(result['date'])} | "
            f"{_cell(result['title'])} | {_cell(assessment['reason'])} |"
        )

    lines += [
        "",
        "## 5. Tap-to-search links",
        "",
        "One tap opens a normal search page in the browser. These sources are "
        "not called by the runner.",
        "",
    ]
    tap_runs = [run for run in payload["runs"] if run["mode"] == "tap"]
    if not tap_runs:
        lines.append("_No tap-only queries in this run._")
    seen = set()
    for run in tap_runs:
        query = run["query"]
        key = (query["source"], query["text"])
        if key in seen:
            continue
        seen.add(key)
        lines.append(f"- **{_cell(query['source'])}** — "
                     f"[`{_cell(query['text'])}`]({run['tap_url']})")
        if run.get("tap_note"):
            lines.append(f"  - {_cell(run['tap_note'])}")
        if query["source"] == "bccourts":
            lines.append(f"  - Paste into **Full Text**: `{query['text']}`")

    lines += [
        "",
        "## 6. Automatic A2AJ runs",
        "",
        "| Rank | Query | Status | Results |",
        "| --- | --- | --- | --- |",
    ]
    auto_runs = [run for run in payload["runs"] if run["mode"] == "auto"]
    if not auto_runs:
        lines.append("| — | _None_ | — | — |")
    for run in auto_runs:
        status = run["response_status"] or "error"
        lines.append(
            f"| {run['query']['rank']} | `{_cell(run['query']['text'])}` | "
            f"{_cell(status)} | {len(run['results'])} |"
        )
        if run.get("error"):
            lines.append(f"| | | error: {_cell(run['error'])} | |")

    lines += [
        "",
        "## Notes",
        "",
        "- Source rules and quotes: `RULES.md` in this directory.",
        "- The prototype sends no request to CanLII or bccourts.ca.",
        "- A2AJ results are metadata, citation, snippet and URL only.",
        "- No real case file is included; all three documents are invented.",
        "",
    ]
    return "\n".join(lines)


def write_outputs(out_dir, payload):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / "report.md"
    json_path = out_dir / "report.json"
    md_path.write_text(render_markdown(payload), encoding="utf-8")
    json_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return str(md_path), str(json_path)
