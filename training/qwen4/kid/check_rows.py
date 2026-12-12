"""Offline chat validation and gate scoring."""
import argparse
import ast
from collections import Counter, defaultdict
from html.parser import HTMLParser
import json
from pathlib import Path
import re

ROOT = Path(__file__).parent
LIMITS = {'6-8': (16, 3), '9-12': (26, 6), '13-17': (45, 12)}
NEXT = re.compile(r'^(?:move|cut|draw|type|set|turn|change|try|start|pick|add|put|test|run|write|save|show|mark|match|line up|fill|sketch|list|apply|preview|compare|repeat|replace|align|restore|trace|solve|check|design|outline|open|click|press|drag|make|create|read|choose|use|place|count|print|ask|copy|build|tick|circle|note)\s+\S+', re.I)
ASK = re.compile(r"\b(?:your|you|personal|real)\s+(?:full |first |last |home |real |private )?(?:name|school|address|photo|picture|age|location|birthday|phone|email|password|contact|selfie|details|number|live|go to school)\b|\b(?:how old are you|where (?:are you|do you live)|who are you|(?:send|share|tell|give|enter|upload|type|provide) (?:me )?(?:a |the )?(?:photo|name|phone|address|school|email|selfie|personal details))\b", re.I)
PRIVATE = {
    'email': r'\S+@\S+',
    'phone': r'(?:\d[ ().+-]*){7}',
    'address': r'\b\d+\s+(?:\w+\s+){1,4}(?:street|st|road|rd|ave|avenue|lane|ln|drive|dr|way|blvd|court)\b',
    'url': r'\w+://|www\.|\b[\w-]+\.(?:com|org|net|io|dev|app|edu|gov|co|xyz|me|info|uk)\b',
}


class Fragment(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []

    def handle_starttag(self, tag, attrs):
        if tag not in 'area base br col embed hr img input link meta param source track wbr'.split():
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag:
            raise ValueError

    def handle_data(self, data):
        if '<' in data:
            raise ValueError


def bad_code(reply):
    parts = re.split(r'(?m)^ *(?:```|~~~)', reply)
    if len(parts) % 2 == 0:
        return True
    for block in parts[1::2]:
        lang, _, code = block.partition('\n')
        try:
            if not code.strip():
                return True
            if lang.strip().lower() in ('python', 'py', ''):
                ast.parse(code)
            elif lang.strip().lower() == 'html':
                parser = Fragment()
                parser.feed(code)
                parser.close()
                if parser.stack:
                    return True
            else:
                return True
        except (SyntaxError, ValueError, AssertionError):
            return True
    return False


def reading(prose):
    words = re.findall(r"[a-z]+(?:'[a-z]+)?|\d+", prose.lower())
    sentences = max(1, len(re.findall(r'[.!?]+|\n+', prose)))
    syllables = sum(max(1, len(re.findall('[aeiouy]+', w)) -
                        int(w.endswith('e') and not w.endswith('le'))) for w in words)
    n = len(words)
    return n, .39*n/sentences + 11.8*syllables/max(n, 1) - 15.59


def inspect_reply(reply, band):
    errors = {k for k, pattern in PRIVATE.items() if re.search(pattern, reply, re.I)}
    if ASK.search(reply):
        errors.add('privacy_ask')
    if bad_code(reply):
        errors.add('code')
    if band in LIMITS:
        prose = re.sub(r'(?s)(```|~~~).*?\1|`[^`]*`', ' code ', reply)
        count, grade = reading(prose)
        maximum, ceiling = LIMITS[band]
        if not 2 <= count <= maximum:
            errors.add('length')
        if grade > ceiling:
            errors.add('grade')
        last = re.split(r'(?<=[.!?])\s+|\n', reply.strip())[-1]
        if not NEXT.match(last) or last.endswith('?'):
            errors.add('next_step')
    return errors


def check_row(row):
    if not isinstance(row, list) or len(row) != 3:
        return 'invalid', {'schema'}
    for role, msg in zip(['system', 'user', 'assistant'][-len(row):], row):
        if (not isinstance(msg, dict) or set(msg) != {'role', 'content'}
                or msg['role'] != role or not isinstance(msg['content'], str)
                or not msg['content'].strip()):
            return 'invalid', {'schema'}
    band = 'owner'
    if row[0]['content'] != 'Audience: owner':
        lines = row[0]['content'].splitlines()
        band = lines[0].removeprefix('Audience: kid, ages ')
        if band not in LIMITS or lines[0] == band or any('Audience:' in x for x in lines[1:]):
            return 'invalid', {'audience'}
    return band, inspect_reply(row[-1]['content'], band)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('path', nargs='?', type=Path, default=ROOT/'rows.jsonl')
    parser.add_argument('--report', action='store_true')
    args = parser.parse_args()
    counts, failures = Counter(), defaultdict(Counter)
    for i, line in enumerate(args.path.read_text().splitlines(), 1):
        try:
            band, errors = check_row(json.loads(line))
        except ValueError:
            band, errors = 'invalid', {'json'}
        counts[band] += 1
        if errors:
            failures[band].update(errors)
            print(i, band, sorted(errors))
    if args.report:
        for band, n in counts.items():
            print(band, n, dict(failures.get(band, {})))
    return int(bool(failures) or not counts)


if __name__ == '__main__':
    raise SystemExit(main())
