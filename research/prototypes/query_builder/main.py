#!/usr/bin/env python3
"""Command line entry point for the query-builder prototype.

Offline is the default: it uses fixtures/offline_results.json and makes no
network call. Add --live to send only the A2AJ queries to the real API.
"""

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from ai_lane import OpenAICompatibleClient
from documents import load_documents, verify_quote
from extract_terms import extract_terms
from model import FetchResponse
from query_writer import build_queries
from report import build_payload, write_outputs
from runner import a2aj_fetch, run_queries


QB_DIR = Path(__file__).resolve().parent


class OfflineA2ajClient:
    """Read made-up API responses from a fixture. No network."""

    def __init__(self, path):
        self.results = json.loads(Path(path).read_text(encoding="utf-8"))

    def __call__(self, query):
        if not self.results:
            return FetchResponse(200, {"results": []})
        size = min(4, len(self.results))
        start = (query.rank * 3) % len(self.results)
        chosen = [
            self.results[(start + index) % len(self.results)]
            for index in range(size)
        ]
        return FetchResponse(200, {"results": chosen})


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Build, route and report family-law search terms.",
    )
    parser.add_argument("--docs", default=str(QB_DIR / "documents"),
                        help="folder of made-up .txt documents")
    parser.add_argument("--out", default=str(QB_DIR / "example_output"),
                        help="folder for report.md and report.json")
    parser.add_argument("--fixtures", default=str(QB_DIR / "fixtures" / "offline_results.json"),
                        help="fake A2AJ responses for the default offline run")
    parser.add_argument("--generated-at", default=dt.date.today().isoformat())
    parser.add_argument("--max-total", type=int, default=36)
    parser.add_argument("--live", action="store_true",
                        help="send the A2AJ queries to api.a2aj.ca")
    parser.add_argument("--ai", action="store_true",
                        help="add a verified AI term pull (off by default)")
    parser.add_argument("--ai-base-url", default="")
    parser.add_argument("--ai-model", default="")
    parser.add_argument("--ai-key-env", default="OPENCODE_API_KEY",
                        help="environment variable holding the key; empty for local")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    docs = load_documents(args.docs)
    if not docs:
        print(f"no .txt documents found in {args.docs}", file=sys.stderr)
        return 2

    ai_client = None
    if args.ai:
        if not args.ai_base_url or not args.ai_model:
            print("--ai needs --ai-base-url and --ai-model", file=sys.stderr)
            return 2
        ai_client = OpenAICompatibleClient(
            args.ai_base_url, args.ai_model, args.ai_key_env,
        )

    terms = []
    for doc in docs:
        try:
            terms.extend(extract_terms(doc, ai_client=ai_client))
        except Exception as exc:  # noqa: BLE001 - keep the no-AI lane usable
            if ai_client is None:
                raise
            print(f"AI lane failed for {doc.doc_id} ({exc}); "
                  "using the no-AI fallback", file=sys.stderr)
            terms.extend(extract_terms(doc))

    by_id = {doc.doc_id: doc for doc in docs}
    checked = []
    for term in terms:
        if verify_quote(by_id[term.source_doc].text, term.offset, term.quote):
            checked.append(term)
    terms = checked

    queries = build_queries(terms, max_total=args.max_total)
    fetch = a2aj_fetch if args.live else OfflineA2ajClient(args.fixtures)
    runs = run_queries(queries, fetch=fetch)

    payload = build_payload(
        docs, terms, queries, runs, generated_at=args.generated_at,
    )
    md_path, json_path = write_outputs(args.out, payload)
    mode = "live A2AJ" if args.live else "offline fixtures"
    print(f"{mode}: {len(terms)} terms, {len(queries)} queries, "
          f"{len(payload['kept'])} kept, {len(payload['dropped'])} dropped")
    print(f"wrote {md_path}")
    print(f"wrote {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
