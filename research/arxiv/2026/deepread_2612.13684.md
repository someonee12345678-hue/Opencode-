# AmphionLive: An Open-Source Full-Duplex Voice Interaction Agent

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13684v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13684v1). Results and release statements below are the authors’ reports.

### Setup

AmphionLive separates a speech frontend from an asynchronous tool agent. The frontend decides every 80 ms whether to yield. A listener acknowledging a response and a user interrupting it demand opposite decisions, so the full-duplex tests score those cases separately.

### Key numbers

Section 5 reports that the 9B system responds to 88.0% of interruptions on FDB v1.5, with 0.99 seconds to stop and 1.22 seconds to the next reply. It continues through 92.9% of backchannels. Takeover during a pause rises from 13.1% on synthetic audio to 39.8% on human CANDOR pauses.

### What is released

The [project](https://github.com/AmphionTeam/AmphionLive) lists the EmiliaDuplex corpus, model family and live agent harness. The corpus represents 55.8 thousand generated hours.

### Limitations the authors admit

The authors identify synthetic pause timing and responses to unrelated speech as open problems. Side conversations triggered a response 88.0% of the time. Strong interruption sensitivity can therefore come with unwanted turn taking.

### Exact parts we can copy

For APCCS, replay a pending task with an acknowledgment, a correction and an unrelated utterance at the same point. Log whether the agent yields, whether the backend changes course and when the user hears the update.
