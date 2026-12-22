"""Isolated subprocess entrypoint for one bounded phone scrape."""

import json
import sys

from phone.node.scraper import scrape


def main():
    try:
        request = json.load(sys.stdin)
        result = scrape(request["url"], sites=request["sites"])
        json.dump(result, sys.stdout, ensure_ascii=True, allow_nan=False)
        return 0
    except Exception:
        return 1


if __name__ == "__main__":
    sys.exit(main())
