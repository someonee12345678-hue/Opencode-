#!/usr/bin/env python3
"""Print canary drift and position summaries."""

import argparse
import json
import sys

import drift
import position


def _read_jsonl(path):
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                yield json.loads(line)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("results")
    parser.add_argument("--position", dest="position_path")
    parser.add_argument("--min-per-bucket", type=int, default=20)
    args = parser.parse_args(argv)

    monitor = drift.DriftMonitor()
    for row in _read_jsonl(args.results):
        monitor.record(
            row["model"],
            row["key"],
            bool(row["failed"]),
            tags=row.get("tags", ()),
            day=row.get("day"),
        )

    models = sorted(monitor.models())
    statuses = {model: monitor.status(model) for model in models}
    any_alarm = False

    for model in models:
        status = statuses[model]
        if status["state"] == "alarm":
            any_alarm = True

        parts = [
            model,
            status["state"],
            "score=%.2f" % status["score"],
            "answers=%d" % status["answers"],
        ]
        if status["code"]:
            parts.append(status["code"])
        if status["rebaseline_needed"]:
            parts.append("REBASELINE")

        tag_bits = [
            "%s=%s" % (tag, state)
            for tag, state in sorted(status["tags"].items())
            if state in ("watch", "alarm")
        ]
        if tag_bits:
            parts.append("tags=" + ",".join(tag_bits))
        print(" ".join(parts))

    if args.position_path:
        rows_by_model = {}
        for row in _read_jsonl(args.position_path):
            rows_by_model.setdefault(row["model"], []).append(row)

        for model in models:
            curve = position.position_curve(
                rows_by_model.get(model, []), args.min_per_bucket
            )
            bits = []
            for name in position.BUCKETS:
                accuracy = curve["buckets"][name]["accuracy"]
                bits.append(
                    "%s=%s"
                    % (name, "None" if accuracy is None else accuracy)
                )
            middle_gap = curve["middle_gap"]
            pull = curve["pull"]
            bits.append(
                "middle_gap=%s"
                % ("None" if middle_gap is None else middle_gap)
            )
            bits.append("pull=%s" % ("None" if pull is None else pull))
            line = "position %s %s" % (model, " ".join(bits))
            if not curve["complete"]:
                line += " NOT CERTIFIABLE (positions missing)"
            print(line)

    return 2 if any_alarm else 0


if __name__ == "__main__":
    sys.exit(main())
