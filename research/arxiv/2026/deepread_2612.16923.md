# Cross-Lingual Parity in Candidate–Job Matching

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16923) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16923). Measurements and release claims come from the authors.

### Setup

Twin-rank evaluation compares equivalent resumes written in different languages in a shared pool. The study also tests same-role retrieval in single-language pools.

### Key numbers

Page 11 reports 85–100% same-role top-10 for two models that fail the mixed-language comparison. A strong monolingual test can therefore conceal rank disparities.

### What is released

The paper documents the language packs and pairing protocol. I could not confirm a downloadable evaluation index.

### Limitations the authors admit

Page 5 reports no bilingual review of the packs. The English similarity floor of 0.5 also conditions which pairs enter the study.

### Exact parts we can copy

Create bilingual-reviewed synthetic pairs. Record rank differences in mixed pools and rerun after translation to a common language to isolate representation effects.
