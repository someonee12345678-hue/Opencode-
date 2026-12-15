# Atlas-Patent: Developing a High-Fidelity Search Agent for Patent Practice

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.15137v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.15137v1). Results and release statements below are the authors’ reports.

### Setup

Atlas-Patent combines hybrid retrieval, a trained search agent and a workspace where practitioners confirm findings. A 12-week workflow study informed the design. The multi-turn benchmark separately scores retention of constraints and whether returned references jointly meet the requirements.

### Key numbers

Table 7 shows Coverage@10 of 96.2% against 95.8% for the Codex baseline. CompletePass@10 reaches only 72.5% on the multi-turn set and 70.1% with an attached paper. A high average over individual requirements can coexist with a substantial tail of incomplete searches.

### What is released

The report describes the workspace and scoring procedures in its appendices. I found no public download for the in-house model in the PDF.

### Limitations the authors admit

The authors describe ongoing product updates during a closed beta. Its user feedback spans versions, which limits comparison with a fixed benchmark run.

### Exact parts we can copy

For synthetic legal searches, keep a constraint ledger across follow-ups. Score each condition and separately require one cited document to satisfy the entire conjunction where the task calls for a single qualifying document.
