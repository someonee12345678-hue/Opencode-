# T7 · Resolve Canadian citations before drafting

Use the **[Cite Counsel](https://github.com/yubow47-bot/cite-counsel-web) backend** for explicit Canadian identifiers. Return the matched record, source link and proposed McGill citation as separate fields. A reviewer can correct formatting without losing the source. Compared with a plain chat response, the decisive advantage is a reproducible lookup and a visible unresolved state when metadata is missing.

Start with A2AJ for decisions and legislation, LEGISinfo for federal bills and a local cache keyed by identifier, language and source revision. Avoid unstructured classification and OCR in this route. They require a separate model service. Pass the source and pinpoint to [T6's ALR verifier](T6_TOOLTEST_LEGAL1_2026-12.md) before quoting. Preserve bill status separately from enacted law.

## Which branches to build

- **Draft in hand.** Run [citecheck](https://github.com/kevanwee/citecheck) locally to inventory references. Its library and CLI passed 16 tests. Prefer Cite Counsel for Canadian resolution and formatting. Test local citation styles before relying on extraction coverage. Require passage review for the proposition itself.
- **Later decisions.** [Vaquill's CanLII MCP](https://github.com/Vaquill-AI/canlii-mcp) exposes citing and cited cases through get_case_citations. It requires a key and returns metadata only. Leave this connector disabled. [Global Case Law Tracker](https://github.com/rohitjain-rohitjain/global-case-law-tracker) suggests separate SCC and Ontario alerts. Alerts can queue searches but cannot establish treatment. Keep US CourtListener results in an explicitly comparative branch.
- **Regression checks.** Choose [Legal Citation Verification Lab](https://github.com/Kartikm09/legal-citation-verification-lab) over a model-dependent benchmark for offline CI. Change one field at a time in synthetic examples. Test wrong court, date, pinpoint and source identity independently. Retain provenance on graph edges and invalidate dependent answers when a source changes.

## What ran on Linux

| Component | Local result | Limit |
| --- | --- | --- |
| Cite Counsel backend | 14/14 fixed examples in 0.46 s. Local tools passed 111 tests in 1.84 s. | Full pytest timed out at 90 s. A narrower retry covering source reliability and bill routes timed out at 45 s. Live coverage and McGill accuracy remain open. |
| Verification Lab | 63 tests passed. The bundled 22 synthetic cases scored 100% verdict accuracy across 250 iterations. Median 0.427 ms per batch, p95 0.9081 ms. | Fixed ground truth, no network latency or real-world recall estimate. |
| citecheck | 16 tests passed in 0.09 s. | No model-based proposition review. |

Use a local Python worker behind the [controller adapter](../muse/M10_BRAIN_CONNECTORS_2026-12.md). Let either model request the same structured result. Keep the original evidence outside model context and send the smallest passage needed for review. No measured token reduction.

[132 rows](T7_TOOLTEST_LEGAL2_2026-12.csv) cover [#496](https://github.com/someonee12345678-hue/Opencode-/issues/496). Three installations ran locally. The other 129 have follow-up records. All repository pages opened. The legal-skills-open archive was truncated after the demo script. No prior Run A, Run C or C5 match.

- [Positions 70–99](../runs/R2_RUNTIME_001_099_2026-12.csv) include 15 focused passes, three smoke checks, four manifest checks, two projects without a program and six blocked checks.
- [Positions 100–198](T7_RUNTIME_100_198_2026-12.csv) include 39 suite passes, 31 component passes, five sample runs, five contract or data checks, three startup checks, ten without a local runtime, five blocked checks and one mismatch.

Add a reporter classification test before trusting extracted citations. [Pro Se AI Toolkit](https://github.com/Traviseric/pro-se-ai-toolkit) found both sample citations but classified a federal reporter as regional. Score detection and classification separately. The [CanLII connector](https://github.com/Vaquill-AI/canlii-mcp) constructed a server offline. Lookup remains untested.

## Reading the evidence

Repository checks date to 2026-12-13 UTC. On 2026-12-15 we joined existing results by URL and verified every available revision. The number in “R2 runtime reused” identifies the log position. Seconds there measure the recorded command. Separate installation status and duration were unrecorded. No new installations or runs in this reconciliation. Each CSV links the public repository and detected licence. GitHub's default-branch commit date, open and closed issue counts excluding PRs, and latest published non-prerelease describe the check date. Stale means before 2025-12-13. A missing root licence grants no assumed reuse rights. Review separate data terms before importing content.

Windows, endpoint, cost and interface columns screen README and repository metadata for mentions. They can include dependencies or clients. Verify direction, price and compatibility before deployment. Test paths and README mentions identify evidence to inspect. Only the measured column records execution. No live model, key or Windows test. New install times exclude downloads and shared environment setup. Prior runs retain their own versions and total minutes. Use means pilot the specified component. Borrow means consider the design independently of code rights.
