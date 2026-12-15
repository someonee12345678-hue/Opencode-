# Cost-Aware Active Diagnosis in CFD Agents

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16358) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16358). Measurements and release claims come from the authors.

### Setup

CAAD weighs expected diagnostic information and recovery probability against simulation cost. TCER checks the trustworthiness of a prior repair separately from its relevance to the current case.

### Key numbers

CAAD recovered five of five main cases versus three for CFD Forge and reduced cumulative simulation time by 53.9%. The p. 14 example took 295.9 seconds, a case-specific figure.

### What is released

The paper gives case studies and the diagnostic decision procedure. I could not confirm an executable release.

### Limitations the authors admit

The authors caution that a successful combined repair cannot establish the necessity of each change or transfer to a new configuration.

### Exact parts we can copy

Store the original failure, intervention, runtime and acceptance check. Revert one change at a time in a test fixture before promoting a repair for reuse.
