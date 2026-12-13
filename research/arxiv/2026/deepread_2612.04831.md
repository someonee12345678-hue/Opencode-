# LongMemOS: Zero-LLM-Write Deterministic Long-Term Memory for Enterprise AI Agents

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.04831v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.04831v1). Results and release statements below are the authors’ reports.

### Setup

LongMemOS appends records locally, links replacements to prior versions and retrieves through multiple paths. Its write path requires no model call. A separate reader interprets the results. The authors replayed failed adversarial LoCoMo questions on isolated dialogue databases to test how many annotated turns survived retrieval.

### Key numbers

In the limitations analysis, raising K from 20 to 50 to 100 recovered 122, 133 and 141 of 160 gold turns. Yet the historical reader input already contained all marked turns for 155 of 156 failures. These are different measurements. The replay counted individual turns while the historical audit checked complete reader inputs per question.

### What is released

The [audit kit](https://github.com/LongmemOS/longmemos-benchmarks) includes 10,957 sanitized evaluation records and an offline verifier. The paper also links the [UAMP specification and SDKs](https://github.com/LongmemOS/uamp-spec/releases/tag/v0.2.0).

### Limitations the authors admit

The replay measured neither latency nor answer changes. The authors leave causal counts unresolved without paired reader runs. Zero model charges during ingestion exclude storage, host and downstream inference costs.

### Exact parts we can copy

For a memory regression test, freeze the dialogue and record retrieved turn IDs, the final reader input and the answer separately. Replay identical questions at each depth and score abstention as well as coverage before increasing the default context budget.
