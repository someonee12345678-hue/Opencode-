# Offline fixtures

Every fact here is invented for a test. No real judgment, party or court
document is stored in this folder.

- `scenario.json` — the made-up family-law scenario.
- `a2aj_search_*.json` — recorded A2AJ `/search` envelopes, trimmed to
  the fields the client reads.
- `a2aj_fetch_*.json` — recorded A2AJ `/fetch` envelopes. The judgment
  bodies say they are made up.
- `model_*.json` — OpenAI-compatible chat-completion envelopes. The
  `_recorded` block notes the lane each response shape came from; the
  content is invented.
- `model_read_1.json` deliberately includes one fabricated quotation so
  the `UC-Q1` path is tested: code drops it, step 6 is redone once, and
  the final report shows the drop.
