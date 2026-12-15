# MemCtrl

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16892) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16892). Measurements and release claims come from the authors.

### Setup

The benchmark distinguishes preventing storage, forgetting existing information and withholding it in a particular setting. It checks which memory records an agent visits as well as what it says.

### Key numbers

Scope agreement exceeded 95% in the check on p. 22. Page 46 finds smaller gains from stronger answerers on broad Forget and Withhold scopes L2 and L4. Agreement measures instruction clarity, separate from agent compliance.

### What is released

The first page links code and benchmark. The appendices describe scope checks and record coverage.

### Limitations the authors admit

The analysis restricts interpretation to facts the system could recall. A missing answer alone cannot establish that a control worked.

### Exact parts we can copy

Seed synthetic facts with known record IDs. Verify recall first, apply each control, then probe both a covered fact and a nearby fact the user wanted to keep.
