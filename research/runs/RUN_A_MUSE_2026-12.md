# Run A · 85 strong-fit tools

[All 85 results and commands](RUN_A_MUSE_2026-12.csv) · [#532](https://github.com/someonee12345678-hue/Opencode-/issues/532) · [#542](https://github.com/someonee12345678-hue/Opencode-/issues/542) · 2026-12-13 UTC

**50 passed, 32 failed or stopped during a check, and 3 could not run.** All 85 downloads succeeded, with 43 releases and 42 branch snapshots. Setup failed for 2 tools. One package offered hosted skills without a local executable.

| Final check | Attempted | Passed | Failed or stopped |
| --- | ---: | ---: | ---: |
| Project checks | 75 | 44 | 31 |
| Example or benchmark | 2 | 2 | 0 |
| CLI help | 5 | 4 | 1 |

## Ten to try first

The order follows a controller request from memory lookup to citation review. Use these as candidates for a small pilot. Test counts describe coverage of the listed commands. They do not measure answer quality.

| Tool | Result and reason to try it |
| --- | --- |
| [grpcer/ownmem](https://github.com/grpcer/ownmem/tree/978b46d72e6ec55e1601a84251b0e7bb62c0d3f2) | On 128 positive queries the right item ranked first every time. All 40 negatives returned nothing. Investigate the separate five-second self-test failure. |
| [samarth1412/Context-Trace](https://github.com/samarth1412/Context-Trace/tree/88b263bbd0d992bf5428ac002afddea6f2d90ce0) | 33 tests passed. Keep the retrieved passages and trace where a citation lost its source. |
| [PredicateSystems/predicate-secure](https://github.com/PredicateSystems/predicate-secure/tree/94918f981d927b6a7f1ebb82f133348c7394ae53) | 118 passed and 9 skipped. Check permission before an agent acts and log the decision independently. |
| [vxxqv/grounded-output-check](https://github.com/vxxqv/grounded-output-check/tree/6c73c4702679d62ada3b59222c085a04a463a3dd) | 10 tests and 5 subtests passed. Start with a cheap check against the sources the answer actually received. |
| [Govind-Singh999/RAG-Citation-Span-Verifier](https://github.com/Govind-Singh999/RAG-Citation-Span-Verifier/tree/bbea99fa5ea99a409e292ecf85947b70ee70d406) | 9 tests passed. Check an exact quote at its Unicode offsets before trying approximate matching. |
| [dnhynk/redline](https://github.com/dnhynk/redline/tree/bd5c4bb718b3dd8a0f502ad2315b5ff9725fd75f) | 529 tests passed. Restrict verdicts to evidence IDs issued by the controller. |
| [stephs-repos/bearout](https://github.com/stephs-repos/bearout/tree/37fe027b126c1c9891d831ff7d0c2bcc0fe84249) | 127 passed and 1 skipped. Stop unsupported sentences and return them for review. |
| [WHK576/citevault-py](https://github.com/WHK576/citevault-py/tree/e982e414cc1547c9044144060f0259a733e33582) | 69 passed and 7 skipped. Save the quote and a snapshot so that an audit can detect source changes. |
| [chrisyangsong/citegate](https://github.com/chrisyangsong/citegate/tree/94cc0a02a63a11154664c88b25923cbd0dc7c028) | 33 passed and 4 skipped. Check bibliographic records online and cache results for later review. |
| [euron-sde-team/euron-open-citationguard](https://github.com/euron-sde-team/euron-open-citationguard/tree/c6e81953f7ad722c3a01ecede03301ab69f79314) | 80 API unit tests passed. Try the service behind the same adapter when a source needs a deeper check. |

## Reading the results

Codex ran these checks in disposable Linux sandboxes with network access for public downloads, without accounts or API keys. A release can be a binary or a tagged source archive. A branch means the default branch. LangWatch’s latest tag was for the Python KSUID package, so its Go check used the default branch. The CSV identifies the artifact and the setup and check commands. Source runs can use a virtual environment and project dependencies directly. A successful setup means the install or extraction command returned zero. A binary can still fail to start.

A pass means the **last listed check** exited successfully. The notes retain earlier failures and retries. A subset, help screen or example establishes only that step. Runs shared two CPU cores and had up to about ten minutes per tool. Minutes include retrieval, setup, checks and retries, excluding time in the queue. Time limits, storage, missing services and package issues can all prevent a result. The CSV uses fail for any row without a passing check, including the rows marked nothing.

Windows and live OpenAI-compatible calls were not tried. For Windows and endpoint evidence see the [memory](../muse/T2_TOOLTEST_MEMORY_2026-12.csv), [agents](../muse/T3_TOOLTEST_AGENTS_2026-12.csv) and [safety](../muse/T4_TOOLTEST_SAFETY_2026-12.csv) tables. See [the T5 source review](../muse/C5_CHECK_T5_STRONG_2026-12.md) for platform, endpoint and licence evidence on the citation tools. **Use** means test in a pilot, **idea only** means retain the design for comparison, and **drop** means no local target in this run.
