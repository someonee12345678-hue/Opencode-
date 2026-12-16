# ATLAS for streaming clinical dialogues

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16521) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16521). Measurements and release claims come from the authors.

### Setup

A bounded buffer tracks agenda items and links incoming dialogue turns to earlier items. Confidence routing reserves the verifier for uncertain links.

### Key numbers

Routing saves about 83% of verifier calls at comparable exact-link accuracy on held-out conversations. Page 27 describes 3,743 real and 5,478 synthetic training rows. The synthetic share matters because details occur in 36.4% versus 46.9% of real rows (p. 19).

### What is released

The appendices document training composition and synthetic comparisons. I could not verify a public release of the real dialogues.

### Limitations the authors admit

Page 10 calls for a fixed-population evaluation of the whole tracker at each turn and broader annotation of unanswered questions.

### Exact parts we can copy

Replay synthetic meetings turn by turn. Count agenda items lost from the buffer before measuring link accuracy and verifier calls on the same fixed set.
