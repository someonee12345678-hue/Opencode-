# LoRA Scope: Semantic Change Probing for LoRA Search and Evaluation

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14821v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14821v1). Results and release statements below are the authors’ reports.

### Setup

LoRA Scope compares outputs from a base generator and an adapted generator under paired prompts. LoUPE expands probes until the observed change stabilizes. LoCAL separately maps weights into an embedding space for adapter search.

### Key numbers

Figure 4 reports that 67.4% of 6,635 adapters met the stopping rule by iteration eight and 94.2% by ten. The trajectory analysis uses a fixed cohort of 3,965 still active through iteration eight. Its curves describe a selected subset of adapters.

### What is released

The paper identifies ImageGem as the input corpus and provides the stopping condition in equation 4. I found no separate download for the learned aligner in the PDF.

### Limitations the authors admit

The experiments focus on SD1.5. The authors identify initialization sensitivity and visual changes missed by the embedding or caption model as possible sources of error.

### Exact parts we can copy

For local adapter evaluation, pair prompts across versions and report the stopping distribution. Keep the cohort fixed when plotting changes so early exits cannot distort the apparent trend.
