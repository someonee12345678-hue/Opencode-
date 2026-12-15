# UpBeat: Learning to Move Without Looking Ahead for Streaming Co-Speech Motion Generation

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.12298v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.12298v1). Results and release statements below are the authors’ reports.

### Setup

UpBeat tests whether generated gestures can follow speech without access to future audio. E3D-Online separates speaking from listening and measures signed timing error. The authors compare a distilled online model with its undistilled base and retrieval systems that have different access to future frames.

### Key numbers

On 420 held-out windows, speech match rose from 0.199 for the online base to 0.332 and lag fell by 67 ms to zero. The advantage over online retrieval was positive throughout the paired 95% interval [0.071, 0.130]. Against whole-window retrieval the interval crossed zero [−0.005, 0.071]. Tables 4–5 also show a cost in distributional fidelity against the base (FD 4.51 versus 3.52).

### What is released

The supplement points to [code](https://github.com/mubtasimahasan/UpBeat) and [demonstrations](https://mubtasimahasan.github.io/UpBeat/).

### Limitations the authors admit

Section 8 notes that the matcher was trained on Embody 3D. Whole-window retrieval does better during listening on speech match. The decoder adds jitter and the evaluation does not separately score faces and fingers.

### Exact parts we can copy

For streaming tests, record the latest input timestamp available to each component, including feature extraction. Separate anticipation from access to future context by replaying truncated prefixes and reporting signed delay by interaction phase.
