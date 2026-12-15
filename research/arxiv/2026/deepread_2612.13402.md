# What Do Extra LLM Calls Buy? A Break-Even Analysis of Voting, Discussion, and Cascades in Financial Numerical QA

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13402) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13402). Results and release details are author-reported.

### Setup

The study tests three-sample voting, two rounds of discussion and agreement-based escalation on financial table questions. It transfers frozen FinQA rules to TAT-QA and tracks whether discussion actually repairs wrong answers.

### Key numbers

On 695 complete TAT-QA items, tie-fallback voting changes accuracy by −0.43 to +1.01 points versus the first draw. Discussion gains up to 2.88 points, while wrong-to-correct flips stay at or below 1.6% (p. 7). Resolving ties explains part of the gain.

### What is released

Table 5 reports transfer results. Figure 3 attributes 323 of 1,798 residual errors by replay, leaving most causes unresolved. The appendices specify scoring and unit treatment.

### Limitations the authors admit

Page 9 notes four filtered items and no TAT-QA development sample. The unified off-peak prices differ from actual peak-hour charges for some calls.

### Exact parts we can copy

For APCCS, log first answers, ties and changed answers. Calculate the cost per additional correct result at the actual tariff and compare with one stronger call.
