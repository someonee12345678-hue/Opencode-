# T4 · Checks, monitoring and safety

[All 96 tools](T4_TOOLTEST_SAFETY_2026-12.csv) · [Original brief](https://github.com/someonee12345678-hue/Opencode-/issues/493) · [Follow-up](https://github.com/someonee12345678-hue/Opencode-/issues/542) · 2026-12-13 UTC

**Start with [Spancheck](https://github.com/tjromack/spancheck/tree/14710b59033f179f03f56be97d677ff2cc335f1e) for output checks and keep permission decisions outside the model.** Its 72 tests passed. Its three shipped demo cases scored 3/3 on grounding, citation accuracy, privacy and abstention. This tiny demonstration checks the scoring path. It cannot estimate real-world error rates.

## How the pieces fit

1. Before dispatch, reject actions outside an explicit allowlist. Borrow the separate policy check from [Faramesh](https://github.com/faramesh/faramesh-core/tree/ae3ebc9066d65e4e930164881c2f2ce2be554c7f), whose Linux CLI started. The CSL contract suite timed out. Neither result shows that a deployed policy is effective.
2. For routine triage, test [Dev-Decide](https://github.com/pawanptu/dev-decide/tree/6b8a5e1511d6185be67da028e3f12e5f2d4b5bf9) in observation mode. On 60 short held-out issue reports it reported 88.3% accuracy and answered 83.3% locally. Accuracy among answered items was 96.0%. Risk classification had only two confident test answers. Keep uncertain and consequential decisions with a reviewer.
3. After execution, keep the inputs to each check and a small decision record. [East-West Gate](https://github.com/luohechentim/east-west-gate/tree/26d8cb16046fcde29ce8e83d6d43ce15d345da6a) passed 113 tests. Its offline demo passed five gates and escalated the review gate. Cap repairs and require independent evidence for a retry.
4. Export the same small trace to [Langfuse](https://github.com/langfuse/langfuse/tree/9daae4bb4893b22f439e56bfd6fcc8858b2c077c) or [LangWatch](https://github.com/langwatch/langwatch/tree/10f0383da339b4ea2d3cc298e7e24d364e2509ef) before committing to a backend. Compare local storage, redaction and query effort. Langfuse has separate enterprise terms and its install ran out of memory. The LangWatch Go check timed out. Neither has a complete local validation. [GuideLLM](https://github.com/vllm-project/guidellm/tree/7ae779c84dad0cb2acd80da66099c2755230abc4) passed 13 CLI and settings tests. Use it to compare throughput once a local model is available.

A chatbot can critique a response. An external gate can prevent an action, preserve the decision and replay the same check after a provider change. The first experiment should compare false approvals and unnecessary escalations on identical public cases.

## Choosing a local check

[PoorJEV](https://github.com/rupeshpoojary9/poorjev/tree/7e684e95db13b90238c63e6ab39e1a016263a168) scored **78.1% on 160 shipped tasks** using its local CPU model. Accuracy was 93.3% on 15 intent examples, 86.7% on 45 action-risk examples and 72.0% on 100 support-triage examples. Its expected calibration error was 0.170. Keep the human review path open. These tasks differ from Dev-Decide’s, so compare both on the same labelled set before choosing a default.

Use [predicate-secure](https://github.com/PredicateSystems/predicate-secure/tree/94918f981d927b6a7f1ebb82f133348c7394ae53) to prototype separate permission checks and [mcpscc](https://github.com/gensecaihq/mcpscc/tree/c71ecf04e65a23e9538114673d803eeb14d4d1dc) to check whether connector permissions drift. Their suites passed 118 and 127 tests respectively, with nine and one skipped. Store the rule version and outcome with each decision. When a reviewer finds a miss, add a regression pair that covers the rejected case and a permitted neighbour. Keep the person approving a new rule independent of the agent that proposed it.

## Coverage and limits

This follow-up covers 60 rows. It revisits 39 previously inaccessible pages and includes all 18 strong-fit tools and 7 previously shortlisted 2/3 tools for local checks. Some tools appear in both groups.

| Selected | Passed | Failed or stopped | Setup blocked | No standalone target |
| ---: | ---: | ---: | ---: | ---: |
| 25 | 18 | 6 | 1 | 0 |

Across all 96 rows, 6 are marked **use** for a pilot, 84 **borrow idea** and 6 **skip**. The count above uses the last check for each selected tool. Setup blocked means no check could start.

Rows dated 2026-12-13 give the default branch tip, latest stable release, archive status and open and closed issue counts from GitHub. Counts exclude pull requests. Each source link and file path identifies the revision inspected. The tested tag or package may differ from the latest commit. Other rows retain the earlier review and its date.

The runs used temporary Linux sandboxes, public downloads and no credentials. Timings include extraction and startup on two shared CPU cores. Windows and endpoint findings come from documentation, CI or source. Windows execution and live Copilot or Ollama inference remain untested. Check licence terms before integration.

OpenJev passed 30 tests and skipped six. The two JevK5 Lite modules passed 17. The Jev check script printed help. No model weights were bundled for a comparison of their decision accuracy. One unrelated offensive tool received a metadata review only.
