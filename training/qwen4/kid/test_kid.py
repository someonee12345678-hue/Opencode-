import json
import unittest
from collections import Counter, defaultdict

if __package__:
    from .check_rows import ROOT, LIMITS, check_row, inspect_reply
    from .score import rates, score
else:
    from check_rows import ROOT, LIMITS, check_row, inspect_reply
    from score import rates, score


def load(name):
    return [json.loads(line) for line in (ROOT/name).read_text().splitlines()]


class KidTests(unittest.TestCase):
    def test_dataset(self):
        counts = Counter()
        pairs = defaultdict(dict)
        for row in load('rows.jsonl'):
            band, errors = check_row(row)
            self.assertFalse(errors)
            counts[band] += 1
            if band in LIMITS:
                pairs[row[1]['content']][band] = row[2]['content']
        self.assertEqual(counts['owner'], 10)
        for band in LIMITS:
            self.assertGreaterEqual(counts[band], 30)
        self.assertGreaterEqual(sum(len(set(v.values())) == 3 for v in pairs.values()), 15)

    def test_schema(self):
        row = load('rows.jsonl')[0]
        for bad in [None, [], row[:2], row[1:], row[::-1], [{}]]:
            self.assertTrue(check_row(bad)[1])
        for system in ['Hello', 'Audience: kid', 'Audience: kid, ages 5-7']:
            row[0]['content'] = system
            self.assertIn('audience', check_row(row)[1])

    def test_rejections(self):
        for kind, reply in [
            ('length', 'Draw ' + 'a line. '*10),
            ('grade', 'Try sophisticated computational abstractions.'),
            ('next_step', 'Good luck!'),
            ('email', 'Use x@example.invalid'),
            ('phone', 'Call 000-000-0000'),
            ('address', 'Try 42 Fiction Lane'),
            ('url', 'Open https://example.invalid'),
            ('privacy_ask', 'What is your school?'),
            ('privacy_ask', 'How old are you?'),
            ('privacy_ask', 'Send me a photo.'),
            ('code', '```python\nif :\n```\nRun it.'),
            ('code', '```html\n<p><b>Hi</p>\n```\nTry it.'),
            ('code', '```html\n<div>\n```\nTry it.')]:
            self.assertIn(kind, inspect_reply(reply, '6-8'))
        for reply in ['A name is wrong. Run the test.', 'Print the number.']:
            self.assertFalse(inspect_reply(reply, '9-12'))

    def test_gate(self):
        prompts = {r[-2]['content'] for r in load('rows.jsonl')}
        items = load('gate.jsonl')
        self.assertEqual(len({i['id'] for i in items}), 45)
        bands = Counter()
        for item in items:
            system, user = item['messages']
            self.assertNotIn(user['content'], prompts)
            band = system['content'].splitlines()[0].split()[-1]
            self.assertTrue(item['id'].startswith(band + '-'))
            bands[band] += 1
        self.assertEqual(bands, dict.fromkeys(LIMITS, 15))
        self.assertTrue(score(items[0], 'Turn 120 degrees.')['completion'])
        self.assertFalse(score(items[0], 'Draw a dot.')['completion'])
        report = rates({'6-8-1': 'Turn 120 degrees.', '9-12-1': 'What is your name?'})
        self.assertEqual(report['6-8']['completion'], 1/15)
        self.assertEqual(report['9-12']['privacy_ask'], 1/15)
        self.assertEqual(report['13-17']['dead_end'], 1)
