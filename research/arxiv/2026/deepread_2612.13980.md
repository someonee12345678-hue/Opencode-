# Who Said That? Identity and Intent in Coding-Agent Handoffs

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13980) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13980). Results and release details are author-reported.

### Setup

The authors reconstruct twelve coding-agent handoffs from runtime events, comparing the intended recipient, actual delivery, interpretation and final saved state. Most traces come from builds 2.1.304 and 2.1.306.

### Key numbers

In C02 (p. 3), two workers shared a name. The lead interpreted a smoke-test completion as a reply to its progress query. Delivery succeeded and the saved release remained pending. Counting delivery alone would miss the attribution error.

### What is released

Figure 1 aligns identity fields across three events. The numbered cases include message excerpts and reconstructed outcomes.

### Limitations the authors admit

Section 9 explains that investigators selected these twelve cases. They establish failure modes but cannot estimate their frequency in everyday work.

### Exact parts we can copy

In APCCS, bind replies to a request ID and a stable worker ID. Test two identically named workers with interleaved completion reports and verify the recorded decision.
