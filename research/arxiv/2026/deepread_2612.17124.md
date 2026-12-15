# RoMem

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.17124) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.17124). Measurements and release claims come from the authors.

### Setup

Role-specific stores preserve collaboration traces so a team can recover what individual roles learned and how pairs worked together. The ablations remove individual sources of memory.

### Key numbers

The overall reported average is 67.94. In the p. 14 budget sweep, success declines from 68.33% at B=3 to 65.00% at 5 and 58.33% at 7. More retrieved context can hurt.

### What is released

The paper gives component ablations and budget sensitivity results. I could not confirm a separate RoMem distribution.

### Limitations the authors admit

Several variants beat the full system on Database CS. Page 7 leaves adaptation to changing team membership open.

### Exact parts we can copy

Store a role and collaborating pair with each trace. Replay identical tasks after rotating roles and compare small retrieval budgets against the full history.
