# Length Generalisation Failure in Differentiable Stacks

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16736) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16736). Measurements and release claims come from the authors.

### Setup

The paper models how small errors in continuous stack operations accumulate during binary reversal. It then examines trained controllers on longer sequences, separating early termination from retrieval mistakes.

### Key numbers

Page 21 attributes 49% of wrong Dyck-2 predictions for the MLP and 70% for the deep MLP to tokens after an early end marker. On stack manipulation the deep MLP fraction reaches 87%.

### What is released

The paper provides a counting argument, bounds and controller diagnostics. I could not confirm a standalone training package.

### Limitations the authors admit

Section 7 takes action distributions as given. The bound does not directly predict the accuracy of a trained recurrent network.

### Exact parts we can copy

Log the first bad pop and first premature stop separately. Recompute accuracy with the expected length supplied to estimate how much failure comes from stopping.
