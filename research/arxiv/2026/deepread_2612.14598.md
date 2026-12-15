# VistaSpec

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14598) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14598). Measurements and release claims come from the authors.

### Setup

Long sequences of image observations change the context a speculative drafter sees. The authors trace decoding across turns and measure the extra prefill work separately.

### Key numbers

Table D.11 reports an extra 0.22–0.51 seconds across 64 turns, or 3.5–8.0 ms per turn. This measures overhead before any savings from accepted tokens.

### What is released

The paper links [VistaSpec code](https://github.com/Senmo996/VistaSpecofficial-code).

### Limitations the authors admit

Page 21 flags a comparison issue. Prompts plus reserved output exceed MSD’s declared 32,768 positions on 23.9% of weighted Sokoban requests versus 2.8% on OSWorld-Verified.

### Exact parts we can copy

Log accepted draft length and prefill time by turn. Repeat the comparison on requests within every drafter’s supported length.
