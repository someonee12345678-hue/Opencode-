# RSIGames-Play

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.17004) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.17004). Measurements and release claims come from the authors.

### Setup

An agent records an intended action before dispatch, checks its session and revision, and waits for a matching terminal receipt. Paired runs supply evidence for retaining learned rules.

### Key numbers

In CAIRNFALL a 17-rule controller won 28/30 sealed-seed games. The p. 45 same-seed comparison records a drop from 15 hits to six, which measures avoidance separately from completion.

### What is released

The paper links a benchmark and pins its code to commit 100e0b9.

### Limitations the authors admit

The authors did not authenticate run-time model labels against provider snapshots. They leave improvements to rule proposal and selection for later work.

### Exact parts we can copy

Replay a delayed receipt after a session change. Check that it cannot complete a new intent and that an ambiguous result never triggers a duplicate action.
