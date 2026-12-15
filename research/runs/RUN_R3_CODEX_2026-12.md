# R3 · Run C follow-up · 13 December 2026

[New observations](RUN_R3_CODEX_2026-12.csv) join to [Run C](RUN_C_CODEX_2026-12.csv) by repository. The original rows remain intact.

Two previous timeouts completed successfully. Agent-memkit passed 135 tests and 74 subtests. Ethresearch-rag passed 312 tests. Agenda-intelligence-md reached 1,047 passes before stopping on three missing-Node failures. These are local suite results. They cannot establish performance on a laptop or live provider compatibility.

## Scope and interpretation

- Public GitHub source archives from the Run C refs, fetched on December 13. Branches can move. Linux containers ran as an unprivileged user with no credentials. Setup had network access. The test phase ran after disconnecting the bridge. Containers were capped at one CPU and 1,250 MB of memory.
- Python 3.12 slim with pytest, pytest-asyncio and common supporting packages, then project test/dev extras or requirements where available. Fontes and Gobby also tried Python 3.13. Some later setups excluded Torch to control storage. The Flash check stopped at imports. Node 22 slim used npm install with lifecycle scripts disabled and legacy peer resolution. Go used the Alpine image and module download before testing.
- Exit 124 indicates the outer timeout. Setup limits ranged from 65 to 100 seconds for the initial runs. Checks had 260 seconds. A setup failure could still leave enough dependencies to start a check. The CSV gives the last attempt, including unsuccessful retries. Blocked means an environment or dependency problem prevented a reliable assessment. Failed means test failures were observed, possibly due to the environment. No product defect is inferred.
- Remaining Run C work includes OmniRoute, ThinkWatch-Lite, Elsium, Lumen, Langfuse, Molao and Verdex, whose containers could not start under disk pressure. Plano still needs its rendered configuration. Revisit blocked rows with the listed prerequisites and compare failures on a complete installation. Do not manufacture a passing corpus fixture for RegRAG.

## Local endpoint

The [Ollama Qwen4 tags](https://ollama.com/library/qwen4/tags) showed a smallest listed download of 36 GB on December 13. The sandbox started with 7.5 GiB free and an 8 GiB memory cap. No listed build fit. No substitution or live endpoint check. Windows and live Copilot were outside this batch.
