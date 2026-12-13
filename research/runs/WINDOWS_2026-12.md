# R5 Windows checks

The first run’s PR comment holds the results. Download **windows-results** from
the same Actions run for the CSV. Manual runs and fork PRs produce the artifact
only. A green workflow means the reporting steps succeeded. Read each row
before deciding whether to keep a tool.

Under AGENTS.md rule 6 the workflow is staged in
[`runner/windows-tool-tests.yml`](../../runner/windows-tool-tests.yml).
Move it to `.github/workflows/windows-tool-tests.yml` in review to activate
the PR trigger. No Windows result is claimed until that run completes.

## What was selected

[The list](WINDOWS_LIST_2026-12.csv) contains 120 unique repositories.
A and C refer to the original run CSVs, C-retry to CHECK_C_MUSE, and
T2 through T4 to the measured checks under [muse](../muse/).
The [C5 review](../muse/C5_CHECK_T5_STRONG_2026-12.md) reuses those runs.
Include explicit passes, even help-only passes, regardless of verdict.
Exclude failed suites, incomplete checks and measurements without a pass
(such as culi and catclip). For overlaps use one successful command pair,
preferring the T tables and the successful retry over an earlier failure.

* **recorded** preserves the Linux setup and check from 96 rows. Git Bash
  drives Windows executables. The runner adapts virtual environment paths,
  Python selectors, SWI-Prolog and release binaries. A Linux release filename
  alone does not establish Linux-only support. The runner looks for a
  corresponding Windows asset. Missing assets count as setup failures.
* **reconstructed** marks 24 Run C entries where the original CSV records
  the check type and a description but omits the full shell commands.
  These are proposed equivalents. Some use a moving branch or latest release.
  Recover the original logs before claiming exact reproduction.
* Set `skip` to `Linux-only` when upstream documentation explicitly requires
  Linux. No selected row was marked Linux-only in the source tables.
  Upstream platform requirements have not been independently audited.

## Reading the seven fields

| Field | Meaning |
| --- | --- |
| repo | Public project or the separate ollama/qwen4 probe |
| installed | Setup succeeded, including prerequisites for source-only checks |
| ran | Tests, example, help, chat or no check started |
| result | pass for exit zero, fail for an error, timeout at ten minutes, skipped for a documented exclusion or unavailable model, missing for lost runner data |
| minutes | Elapsed wall time including acquisition and setup |
| windows_ok | yes for this passing check only, no for failure or timeout, not tried for skips or missing evidence |
| note | Phase and command provenance, or reason for a skip or missing row |

A help pass establishes startup only. Tests can cover a single module.
A setup error can reflect a download, dependency or command problem.
The hosted VM cannot establish laptop performance. Tool output is discarded.

The separate model VM starts Ollama locally with cloud disabled. It looks
for a local Qwen4 manifest whose layers fit both installed RAM and free
disk after reserving 3 GiB on each. This estimate cannot guarantee loading.
It pulls the smallest qualifying build and sends one synthetic chat request
to `/v1/chat/completions`. A pass requires nonempty text. Catalog errors,
pull errors and timeouts are inconclusive. No alternate model is used.
