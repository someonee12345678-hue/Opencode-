# Dissecting In-Context Continual Learning

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16519) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16519). Measurements and release claims come from the authors.

### Setup

The authors compare 20 models on a changing bandit and two repeated rock-paper-scissors settings. One opponent changes independently and the other reacts to play. Counterfactual histories isolate detection and interference.

### Key numbers

The p. 37 diagnostic reports 38% post-cue stickiness for the analyzed policy against 80–90% for frontier models. Resetting when the best move stays the same accounts for most of the reported net gain there.

### What is released

The paper supplies tabular controls and counterfactual evaluations. I could not verify a separate implementation.

### Limitations the authors admit

Page 3 leaves mixed external and reactive changes open. The authors also find mild negative transfer when the optimal move actually swaps.

### Exact parts we can copy

Replay identical histories with and without a change cue. Split regret by whether the best action changed so a reset on an unchanged task cannot mask poor adaptation.
