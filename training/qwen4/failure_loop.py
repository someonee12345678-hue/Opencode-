"""Turn failed exam items into tomorrow's training rows (issue #717, Part 5).

Each morning this reads the newest adapter exam results (the JSON the
phone exam writes next to its #468 report), collects the items the
adapter failed, and opens ONE GitHub issue labelled `chatgpt-job` asking
for those items to be rewritten into corrected rows. The corrected rows
come back as a task file (name, prompt, code, tests) and join the next
night's dataset only through dataset_builder.py, which keeps a task row
only after its code runs and its tests pass — nothing joins unverified.

No bot or automation wording is used in the issue text (the issue's
handoff rule). Only fictional coding tasks are ever included: the exam
and the holdout contain no legal or kid material by construction, and
this script refuses any item whose text looks legal.
"""
import json
from pathlib import Path
import subprocess

import dataset_builder

TITLE = "Rewrite these failed exam items into corrected training rows"
LABEL = "chatgpt-job"


def failed_items(results):
    """Items the adapter failed, from an adapter_eval results dict."""
    items = []
    runs = results.get("runs", [])
    adapter_runs = [run for run in runs if run.get("label") == "adapter"] or runs
    for run in adapter_runs:
        for task in run.get("tasks", []):
            if not task.get("passed"):
                items.append({"name": task.get("task", "task"),
                                "prompt": task.get("prompt", ""),
                                "answer": task.get("answer", "")})
    return items


def build_body(items):
    lines = [
        "These coding exam items were answered wrongly. Rewrite each one into a",
        "corrected training row: the same task, a correct worked answer, and the",
        "tests that prove it. Reply with one JSONL file where each line is",
        '{"name": ..., "prompt": ..., "code": ..., "tests": [[[args], expected], ...]}.',
        "Made-up data only; nothing legal, nothing about real people.",
        "",
    ]
    for item in items:
        lines.append(f"## {item['name']}")
        lines.append(item["prompt"] or "(prompt not recorded)")
        if item["answer"]:
            lines.append("")
            lines.append("The wrong answer was:")
            lines.append("```")
            lines.append(item["answer"][:2000])
            lines.append("```")
        lines.append("")
    return "\n".join(lines)


def open_issue(items, gh, repo):
    """Create the issue; returns its URL. Raises on a legal-looking item."""
    for item in items:
        if dataset_builder.is_legal(f"{item['prompt']}\n{item['answer']}"):
            raise ValueError(f"Refusing to send a legal-looking item: {item['name']}")
    body = build_body(items)
    result = gh(["issue", "create", "--repo", repo, "--title", TITLE,
                 "--label", LABEL, "--body", body])
    return result.stdout.strip()


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, help="adapter exam results JSON")
    parser.add_argument("--repo", default="someonee12345678-hue/Opencode-")
    args = parser.parse_args(argv)
    results = json.loads(args.results.read_text())
    items = failed_items(results)
    if not items:
        print("No failed exam items; nothing to send.")
        return 0

    def gh(arguments):
        return subprocess.run(["gh", *arguments], text=True, capture_output=True, check=True)

    print(open_issue(items, gh, args.repo))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
