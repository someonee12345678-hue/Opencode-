# Run C · Codex · December 2026

[Issue #534](https://github.com/someonee12345678-hue/Opencode-/issues/534) · [All 84 results](RUN_C_CODEX_2026-12.csv)

**37 checks passed.** I attempted a test, example or help command for 81 projects. Of those, 44 failed or timed out. The other 3 repositories offered no runnable local target. Two declare remote MCP services only, and one contains a licence and README.

| Check | Tools | Passed | Failed or blocked |
| --- | ---: | ---: | ---: |
| tests | 57 | 18 | 39 |
| example | 5 | 3 | 2 |
| --help | 19 | 16 | 3 |
| nothing | 3 | 0 | 3 |

## What worked

Public downloads succeeded for all 84. I used PyPI and npm packages, GitHub release files and codeload ZIPs. The CSV identifies the artifact or ref used per row. It groups published packages and tagged sources under release (44) and untagged sources under branch (40). When testing a source suite alongside a package, the row identifies the source ref. Release binaries and packages without a bundled suite received a startup check.

I marked 17 projects **use** for further evaluation. For example, Paritok passed 538 tests with one skip, ALR-Verifier passed 414 with five skips, and dsh-deep-research passed 265. These results cover the selected checks only. A passing help command demonstrates startup. **Idea only** includes partial runs, missing dependencies, timeouts and checks limited to startup or examples. **Drop** means there was no implementation to try.

RegRAG passed 373 tests and failed two because a corpus PDF was missing. Verdex stopped at the web build when it tried to fetch a font offline.

## Reading the results

- Runs used separate unprivileged Linux containers. Dependency installation had network access. Checks ran with external networking disabled. JavaScript installs generally skipped lifecycle scripts, which can leave native bindings unavailable. No provider accounts, keys or passwords were supplied. Windows and OpenAI compatibility were not tested.
- The `installed` column records whether the selected target was set up. Source-only tools ran directly with their prerequisites. The `ran` column records the attempted check, including commands that stopped before test collection. The `result` column reports the final outcome and notes identify limitations.
- Minutes sum measured retrieval, setup and execution time per project, including retries and container startup. Parallel jobs overlapped. Queue time and shared runtime preparation are excluded. Timeouts include container startup and shutdown. A missing runtime or timeout leaves project behavior unresolved.
