"""Local command-line tools for scrubbing, restoring and forgetting a matter."""

import argparse
import json
import sys
from pathlib import Path

from scrub import Matter, leak_check, restore, scrub


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    scrub_args = commands.add_parser("scrub")
    scrub_args.add_argument("--people", type=Path, required=True)
    restore_args = commands.add_parser("restore")
    forget_args = commands.add_parser("forget")
    for command in (scrub_args, restore_args, forget_args):
        command.add_argument("--matter", type=Path, required=True)
    for command in (scrub_args, restore_args):
        command.add_argument("input", type=Path)
    args = parser.parse_args()

    try:
        if args.command == "forget":
            Matter.forget(args.matter)
            return 0
        if args.command == "restore":
            matter = Matter.load(args.matter)
            sys.stdout.write(restore(args.input.read_text(encoding="utf-8"), matter))
            return 0
        if args.matter.exists():
            matter = Matter.load(args.matter)
        else:
            matter = Matter.from_people(json.loads(args.people.read_text(encoding="utf-8")))
        result = scrub(args.input.read_text(encoding="utf-8"), matter)
        matter.save(args.matter)
        if leak_check(result["text"], matter):
            print("Known values remain in the scrubbed text.", file=sys.stderr)
            return 1
        sys.stdout.write(result["text"])
        print(json.dumps(result["receipt"]), file=sys.stderr)
        return 0
    except Exception:
        print("Local matter operation failed.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
