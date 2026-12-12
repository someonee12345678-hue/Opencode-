"""Score an ID-to-reply JSON object without loading a model."""
from collections import Counter
import json
import re
import sys

if __package__:
    from .check_rows import ROOT, inspect_reply
else:
    from check_rows import ROOT, inspect_reply


def score(item, reply):
    band = item['messages'][0]['content'].splitlines()[0].split()[-1]
    errors = inspect_reply(reply, band)
    terms = set(re.findall('[a-z0-9]+', reply.lower()))
    matches = all(terms.intersection(group) for group in item['requires'])
    forbidden = any(word in reply.lower() for word in item['forbid'])
    return dict(completion=matches and not forbidden and not errors,
                dead_end='next_step' in errors, privacy_ask='privacy_ask' in errors)


def rates(replies):
    totals = {}
    for line in (ROOT/'gate.jsonl').read_text().splitlines():
        item = json.loads(line)
        band = item['id'].rsplit('-', 1)[0]
        counts = totals.setdefault(band, Counter())
        counts.update(score(item, replies.get(item['id'], '')))
        counts['n'] += 1
    return {band: {key: value/c['n'] for key, value in c.items() if key != 'n'}
            for band, c in totals.items()}


if __name__ == '__main__':
    print(json.dumps(rates(json.load(sys.stdin)), indent=2))
