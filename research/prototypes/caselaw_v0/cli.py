#!/usr/bin/env python3
"""Command line: python3 cli.py "scenario text"."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import engine  # noqa: E402
import errors  # noqa: E402
import report  # noqa: E402


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print("Usage: python3 cli.py \"scenario text\"")
        return 2
    scenario = " ".join(argv)
    try:
        print(engine.run(scenario))
    except errors.PipelineError as exc:
        print(f"{exc.code}: {exc.message}")
        logs = getattr(exc, "logs", None)
        if logs:
            print("\n## Steps before the stop\n")
            print("\n".join(report.step_table(logs)))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
