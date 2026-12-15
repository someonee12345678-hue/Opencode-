# Run C retries after #556 · 13 December 2026

[Batch results](RUN_R3_BATCHES_2026-12.csv) join to [Run C](RUN_C_CODEX_2026-12.csv) and the [first R3 retries](RUN_R3_CODEX_2026-12.csv) by repository. The two R3 passes were left alone.

Of 31 retries, **17 passed their recorded check, eight had test failures and six were blocked**. This includes all 23 unresolved R3 rows, the seven projects that could not start under disk pressure and Plano. Previous observations remain unchanged.

| Previously unable to start | Result |
|---|---|
| OmniRoute | The published CLI printed help with tsx installed. |
| ThinkWatch-Lite | 1,470 tests passed. |
| Elsium | 2,653 tests passed. |
| Lumen | 958 passed, two skipped and 11 marked todo after a native SQLite rebuild. |
| Langfuse | The pnpm 12.23.0 install finished. The workspace test stopped when it needed Cargo. A separate Rust batch passed 414 gateway tests. The rest of the workspace remains unverified. |
| Molao | 569 passed with two Cargo jobs and debug information disabled. |
| Verdex | The build needed Inter from Google Fonts. A direct Jest run with matching React and React DOM versions passed 241 tests. The LoginForm suite failed during mock setup. |

## Capacity checks

The [Qwen4 catalog](https://ollama.com/library/qwen4/tags) starts at 36 GB. Summing layer sizes in the Ollama registry manifests gave 35,891,786,424 bytes for [NVFP4](https://registry.ollama.ai/v2/library/qwen4/manifests/35b-a3b-nvfp4), 36,682,127,319 for DFlash2 NVFP4 and 36,981,025,185 for Q4_K_M and latest. The entire filesystem was 7.9 GiB with about 7.4 GiB available after checkout. Even an empty volume could not hold the smallest build. No model pull, substitute or live OpenAI-compatible endpoint request. The Ollama source tests are separate.

Flash reached its import check. The [Flash model metadata](https://huggingface.co/api/models/simpledirect/flash-1-mini) lists 4,539,265,536 BF16 parameters. The Transformers weights alone require about 8.46 GiB. Inference remains untested.

## Method

Small concurrent batches on Linux with two CPUs and an 8 GiB memory limit. Each project used a disposable working directory and home. Removing both after the check cleared the project's dependency and build caches before the next project in that queue. Setup could fetch public dependencies. Tests ran unprivileged in separate network namespaces with a clean environment and no accounts. Branch refs can move. Source archives lack Git history. No Windows or live Copilot runs.

Python checks used pytest with short tracebacks and a three-failure cutoff, usually on Python 3.12. Fontes and Gobby used 3.13. Node 24 and Git were available. JavaScript installs generally disabled lifecycle scripts. A nonzero setup can still leave a runnable partial installation. A blocked check cannot establish whether the tool works. Failures are local observations and may reflect isolation or missing fixtures. Counts before a cutoff are partial.

## Reading the checks

- Exit 124 marks a timeout. Most automated setup and test phases each had a 420-second ceiling. A free-space guard also stopped an early group near 810 MiB free. Fontes, Loushang and OmniRoute were all rerun after cleanup. Further large installs ran one at a time.
- The CSV shows the selected retry for each repository. A pass applies only to the command shown. DeepLaw covers three cases, Flash covers imports, OmniRoute covers help and txtai covers the ANN module. For DeepLaw and OpenCaseLaw, the final checks used shallow tag checkouts. Other GitHub projects used public source archives. Temporary paths in commands refer to the isolated project home.
- The Plano check used the 0.4.40 Linux brightstaff binary with `PLANO_CONFIG_PATH_RENDERED` pointing to `docs/source/resources/includes/plano_config_full_reference_rendered.yaml` from the same tag. It started listening in the isolated environment. No requests were sent.
- Nextlaw607's unmodified test script passed. A separate diagnostic run with a 60-second per-test cap timed out in the symlink CLI test. The default script suite took 121 seconds, so the shorter cap would understate its result.
