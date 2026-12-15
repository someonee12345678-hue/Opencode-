# T6 · Check the quotation at its source

Start with **[ALR Quote Verifier](https://github.com/AlbertaLawReview/ALR-Verifier)** in free mode for English Word footnotes. Give the reviewer the supplied wording, the retrieved wording and both paragraph locations. A correct quotation at the wrong paragraph needs a different edit from a changed quotation. A chat answer alone cannot establish either result. Keep source text available for inspection even if the model changes.

[Run C](../runs/RUN_C_CODEX_2026-12.csv) recorded 414 passes, 5 skips and 89 passing subtests on v1.01 in 4.5 minutes. That supports a pilot. It gives no estimate of quote recall on unseen decisions. The Windows x64 package is documented. The Linux source run needed Tk, Tcl and shared libraries. Start with DOCX and A2AJ. Route scanned PDFs and unresolved pinpoints to manual review.

## What to connect

1. Resolve explicit identifiers with [T7's Cite Counsel](T7_TOOLTEST_LEGAL2_2026-12.md). Store court, neutral citation, language, source URL, retrieval time and a snapshot hash. Keep original offsets when normalizing punctuation. Let ALR handle quotation comparison. A formatted citation alone cannot validate a quotation.
2. For Supreme Court judgments, borrow [Fontes](https://github.com/ykarapazar/fontes)'s direct official links. Keep ALR first because the Fontes suite timed out twice. [OpenCaseLaw](https://github.com/jonashertner/opencaselaw) is useful for comparative retrieval. Its Swiss coverage and two failures plus two setup errors make it a poor default here.
3. For current rules, borrow the separate Ontario e-Laws and federal Justice Laws checks from [Ontario Law Check](https://github.com/ForeverSynn/ontario-law-check). [Run A](../runs/RUN_A_MUSE_2026-12.csv) passed 15 of 21 MCP checks. Hold automatic approval. Save consolidation date, effective interval and pending amendments separately. If the requested date falls outside the proven interval, require a historical version or mark the answer unresolved. The [Yuandian skill](https://github.com/bangchuiLee/yuandian-current-law-verifier) supplied a useful current-law review pattern. Seven local contract tests passed, with no live lookup.
4. Keep citation links separate from treatment. An incoming link can trigger review. Only a reviewed passage should support a finding that a later court distinguished or overruled an authority.

## Controller handoff

Use the [B1 connector contract](../muse/M10_BRAIN_CONNECTORS_2026-12.md) with a local worker. Store job status and evidence separately. On [Copilot to local Qwen fallback](../muse/M14_BRAIN_COPILOT_WINDOWS_LOCAL_2026-12.md), send only unresolved IDs and short excerpts. Reuse snapshots, invalidate on source changes and never compress quoted spans. No token savings measured.

[133 rows](T6_TOOLTEST_LEGAL1_2026-12.csv) cover [#495](https://github.com/someonee12345678-hue/Opencode-/issues/495). All 63 top-rated rows reuse 32 Run A and 31 Run C entries. Those runs recorded 58 installs, including failed checks. The other five lacked a usable local install. One additional skill suite ran from source. The [follow-up log](../runs/R2_RUNTIME_001_099_2026-12.csv) covers the other 69 tools at positions 1–69. Of these, 38 passed focused checks and 10 completed smoke checks. Five checks only parsed manifests, six projects had no local program, nine checks were blocked and [one repository](https://github.com/efeketket/Turkish-Legal-Skills) returned 404. No additional [C5](../muse/C5_CHECK_T5_STRONG_2026-12.md) match.

Borrow the adapter tests from [ipsa-verba](https://github.com/afsozer/ipsa-verba) as a design reference. Its 110 checks passed in 7.18 seconds. Test the same identifier through each connector and compare the source and pinpoint before switching providers. Keep the AGPL licence in view before considering code reuse.

## Reading the evidence

Repository checks date to 2026-12-13 UTC. On 2026-12-15 we joined existing results by URL and verified every available revision. The number in “R2 runtime reused” identifies the log position. Seconds there measure the recorded command. Separate installation status and duration were unrecorded. No new installations or runs in this reconciliation. Each CSV links the public repository and detected licence. GitHub's default-branch commit date, open and closed issue counts excluding PRs, and latest published non-prerelease describe the check date. Stale means before 2025-12-13. A missing root licence grants no assumed reuse rights. Review separate data terms before importing content.

Windows, endpoint, cost and interface columns screen README and repository metadata for mentions. They can include dependencies or clients. Verify direction, price and compatibility before deployment. Test paths and README mentions identify evidence to inspect. Only the measured column records execution. No live model, key or Windows test. New install times exclude downloads and shared environment setup. Prior runs retain their own versions and total minutes. Use means pilot the specified component. Borrow means consider the design independently of code rights.
