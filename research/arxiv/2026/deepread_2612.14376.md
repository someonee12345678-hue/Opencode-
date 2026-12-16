# AuthorityKV

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14376) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14376). Measurements and release claims come from the authors.

### Setup

The authors compress caches for prompts with conflicting instructions. They reserve space for governing spans, demote lower-priority spans and let the original scorer allocate the remaining budget.

### Key numbers

Across three models and three compressors, 2,055 of 7,200 previously correct decisions reversed. Role and provenance metadata eliminated 91% of those reversals. This percentage applies only to the errors introduced by compression.

### What is released

[AuthorityKV](https://github.com/XingjianZhang-dev/AuthorityKV) includes IH-CacheBench, code and model outputs (Appendix E.7).

### Limitations the authors admit

Page 9 describes short, exactly scored answers and explicit conflicts. Some controls also exceeded the tightest budget on multi-tier examples.

### Exact parts we can copy

Pair each conflict with a benign request that needs the quoted material. Track reversals and benign accuracy at equal retained token counts.
