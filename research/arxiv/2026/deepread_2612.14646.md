# RoboEscape

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14646) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14646). Measurements and release claims come from the authors.

### Setup

The benchmark separates puzzle reasoning from physical execution by testing vision-language-action policies in escape rooms. A separate deployment tests whether demonstrations can teach the whole sequence.

### Key numbers

On p. 12 LaWAM 25k solved 16/55 trials and MolmoAct2 50k solved 15/55. The 17/25 after fine-tuning on p. 24 concerns a real-world scenario with a different denominator.

### What is released

The team plans to publish demonstrations, task assets, configurations and baseline interfaces. Page 18 makes code release conditional on acceptance.

### Limitations the authors admit

Section 6 confines the conclusions to the tested puzzle structures and embodiment.

### Exact parts we can copy

Replay the same puzzle with a supplied plan and with autonomous planning. Record the first failed physical action in each run.
