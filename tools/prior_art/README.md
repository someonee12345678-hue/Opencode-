# Prior-art checker

Before building something, check whether it already exists. This is the
control-panel "Has this been made before?" helper.

## One-line command

```bash
python3 tools/prior_art/check.py "a command line tool that finds prior art"
```

Add `--json` for machine-readable output and `--limit N` to change how many
results are shown (default 10).

```bash
python3 tools/prior_art/check.py "a command line tool that finds prior art" --json --limit 5
```

## One shared link: linkcheck.py (B30)

Before a link Micah shares goes on the map, check that one repo:

```bash
python3 tools/prior_art/linkcheck.py https://github.com/google/artemis --claim "turns plain-language instructions into Android automation"
```

It answers three questions — does it do what the post claims (keyword
overlap with the repo's own description and README), is it safe
(licence, last push, stars, archived, and the outside hosts found in
the README plus a bounded sample of source files), and does it fit
one of our projects (plain rules over those facts, with the flags
named). Public pages and the free GitHub API only; no keys.

Saved GitHub search queries for this screen (stars, last-push, path
and filename filters) live in `saved_queries.json`; list them with:

```bash
python3 tools/prior_art/linkcheck.py --queries
```

## What it searches

Free official APIs only, no API keys required and no page scraping:

- GitHub repository search (`api.github.com/search/repositories`)
- npm registry search (`registry.npmjs.org/-/v1/search`)
- Hugging Face models (`huggingface.co/api/models?search=`)
- Hugging Face spaces (`huggingface.co/api/spaces?search=`)
- Hacker News via Algolia (`hn.algolia.com/api/v1/search`)

Set `GH_TOKEN` in the environment to raise GitHub's rate limit. Without it,
GitHub requests are unauthenticated. The token is never printed or cached.

## Output

Each result shows its source, name, URL, short description, any stars, likes
or points the source provides, when it was last updated, and a 0–100 match
score. The score is plain keyword overlap with the idea text (no AI): the
percentage of the idea's meaningful words that appear in the result.

Results are sorted by score, trimmed to `--limit`, and end with one verdict:

- `looks new` — nothing scored 50 or higher
- `similar things exist` — the top result scored 50–79
- `this already exists` — the top result scored 80 or higher

## Network behaviour

- Each request times out after 10 seconds and every source gets one retry.
- A source that fails is listed as failed; it never stops the other sources.
- Successful responses are cached for 24 hours in `~/.cache/prior_art/`.

## Tests

The tests use saved fixture JSON for every source and never touch the network:

```bash
python3 -m unittest tools.prior_art.test_check -v
```
