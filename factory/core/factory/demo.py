"""Full-loop demo: intake -> plan -> generate -> cheap checks -> model
escalation on real errors -> proof -> polish -> packaged artifact —
including a self-repair scenario where the first failing attempt updates
the fingerprint record and the retry consults it. Never stops blocked.
"""

import json
import argparse
import os

from .adapters.chatbot import chatbot_from_config
from .adapters.storage import Fingerprints, Ledger
from .pipeline import Pipeline
from .queue import JobQueue


def main():
    parser = argparse.ArgumentParser(
        description="Run the software-factory offline demo",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Reset demo ledger and fingerprints before running",
    )
    args = parser.parse_args()

    os.makedirs("data", exist_ok=True)
    if args.reset:
        for stale in (
            "data/ledger.jsonl",
            "data/fingerprints.json",
        ):
            if os.path.exists(stale):
                os.remove(stale)

    with open("config.json") as handle:
        config = json.load(handle)
    ledger = Ledger("data/ledger.jsonl")
    fingerprints = Fingerprints("data/fingerprints.json")
    chatbot = chatbot_from_config(config)
    queue = JobQueue()
    pipeline = Pipeline(
        config,
        chatbot,
        ledger,
        fingerprints,
    )

    print(
        "== intake: two jobs enter the single gate, "
        "both get tickets ==",
    )
    for text in (
        "build a quote checker",
        "fix the flaky parser",
    ):
        job = {
            "id": "demo-" + text.split()[1],
            "text": text,
        }
        ticket = queue.enqueue(job)
        print(
            "  ticket: %r -> position %d, ETA %.1fs"
            % (
                ticket["id"],
                ticket["position"],
                ticket["eta_seconds"],
            )
        )

    print(
        "== pipeline runs each job; "
        "lanes: mock-primary -> fingerprint-aware fallback ==",
    )
    while queue.depth():
        job = queue.pop()
        result = pipeline.run(job)
        print(
            "  job %-12s -> %s (%s)"
            % (
                result["id"],
                result["status"],
                result.get("reason", "policy green"),
            )
        )

    print("== ledger (append-only, every state change) ==")
    with open("data/ledger.jsonl") as handle:
        for line in handle:
            entry = json.loads(line)
            print(
                "  %s %-12s %s"
                % (
                    entry["at"],
                    entry["job"],
                    entry["state"],
                )
            )

    print(
        "== fingerprints "
        "(failure memory consulted on retry) ==",
    )
    with open("data/fingerprints.json") as handle:
        for key, value in json.load(handle).items():
            print(
                "  %s -> error: %s | fix kept"
                % (key, value["error"])
            )
    print("Demo complete: nothing waited on a human.")


if __name__ == "__main__":
    main()
