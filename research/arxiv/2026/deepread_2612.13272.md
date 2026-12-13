# Why Edits Erase Untouched Facts: Capacity Separation in Delta-Rule Memory

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13272) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13272). Results and release details are author-reported.

### Setup

The study repeatedly edits some entries in fixed-size recurrent memory while probing an untouched entry. Exact-Diff uses the previous value and a stable key to cancel the old contribution before writing the replacement.

### Key numbers

At 8 KiB, all five delta-rule families fall from 66–91% untouched recall to zero by eight cycles while latest-value accuracy stays at 93–97% (Figure 1). Rollback recovers only 1–3% untouched recall. Restoring values need not restore the state.

### What is released

Page 36 describes locked splits, seeds and stream archives. It promises a future public release of code and verification scripts.

### Limitations the authors admit

Exact cancellation assumes access to superseded values. In the MultiWOZ experiment on p. 9, supplying them for only 10% or 25% of writes under the tested policy brings no retention gain.

### Exact parts we can copy

For agent memory tests, reserve untouched facts and query them after each update and rollback. Include the bytes needed to retain old values in the storage budget.
