# When Do Two Hops Suffice? Learning Reusable Composition in Looped Transformers

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.15632) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.15632). Results and release details are author-reported.

### Setup

A looped transformer learns short relational chains with targets for states that must wait while other positions update. The authors perturb those states to distinguish stable reuse from good shallow answers.

### Key numbers

Figure 1 shows target alignment falling from 96.9% at depth two to 12.5% at depth 512 early in training. Later it stays at 100% through 512. On p. 11 a perturbed waiting state recovers to a distance ratio of 0.006 after four loops at rotation amplitude 0.8.

### What is released

The paper gives the state probes, intervention protocol and training comparisons, including a cross-entropy-only control.

### Limitations the authors admit

The tests use controlled relations, navigation and lookup. Natural-language reasoning and autonomous stopping remain open, and the supervision supplies a linear schedule (p. 12).

### Exact parts we can copy

Build a synthetic chained-lookup test for local models. Insert idle steps between lookups and measure the first depth at which the stored intermediate answer changes.
