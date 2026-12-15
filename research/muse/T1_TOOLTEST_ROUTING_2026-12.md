# One routing decision per job

**Keep the routing policy in the controller.** Start with Copilot when permitted and within budget. Keep local Qwen4 through Ollama on Windows as the last lane. Borrow quota tracking from [OmniRoute](https://github.com/cheaper-inference/OmniRoute) and capability lookup from [Axiolex](https://github.com/vrraj/axiolex). Neither should own the policy. Run C could not start OmniRoute after setup timed out. Axiolex passed 123 tests but carries GPL terms. Borrow the design independently.

[67 candidates and their results](T1_TOOLTEST_ROUTING_2026-12.csv) · [Scope #490](https://github.com/someonee12345678-hue/Opencode-/issues/490) · 13 December 2026

## How the pieces work together

Use [M10's six calls](M10_BRAIN_CONNECTORS_2026-12.md) for every connector. Ask for capabilities and health before starting a job. Save the returned job ID for status, result and cancellation. A chat response alone cannot enforce a shared budget, persist a job across a restart or cancel work on a different runtime.

| Interface | What the connector translates |
| --- | --- |
| Workflow engines such as n8n | A start request into a workflow run and callbacks into job state |
| Agent frameworks such as Hermes | Task, allowed tools and deadline into a bounded delegation |
| MCP and A2A | Tool schemas or task capabilities into a small allowlist for this job |
| HTTP APIs and webhooks | Requests, errors and duplicate deliveries into one recorded outcome |
| Chat and app surfaces | User actions into job IDs, progress and cancellation |
| Local runtimes | CLI exit codes or Ollama responses into the same result format |

Apply profile and data rules before ranking. Exclude owner-only routes. Use the [M14 budget policy](M14_BRAIN_COPILOT_WINDOWS_LOCAL_2026-12.md) and store remaining allowance locally. On exhaustion, skip the cloud call. On a temporary limit, respect the retry delay if the deadline allows. Otherwise hand the saved input to the local lane. If a write might already have succeeded, check status before retrying. If local health or model capability fails, queue the job. A supervisor can restart the worker using [M11](M11_BRAIN_BACKGROUND_SERVICE_2026-12.md).

## Which alternatives earn a place

For two lanes, keep the decision table small. If multiple endpoints need balancing, prototype [Bifrost](https://github.com/maximhq/bifrost) behind the HTTP connector first. [LiteLLM](https://github.com/BerriAI/litellm) is the alternative when per-client budgets matter more. Both are design candidates. Neither was run here. Keep the gateway replaceable. The [Copilot proxy](https://github.com/caozhiyuan/copilot-api) had five failures before bailout in Run A. A compatible request shape alone cannot prove a working Copilot session.

For multi-agent jobs, borrow [SPRIX's](https://github.com/wang2122/sprix-sage-router) choice between continuing, handing off and recruiting help. Test it only after the basic policy works. In its **2,500 synthetic tasks**, learned routing without exploration scored 0.433 utility against 0.387 for greedy teams and missed 21.7% of deadlines against 23.8%. That still leaves more than one in five late. This measures a simulator, with no evidence of live credit or token savings.

## What ran

Reused all 20 strong-fit rows, ten each from [Run A](../runs/RUN_A_MUSE_2026-12.csv) and [Run C](../runs/RUN_C_CODEX_2026-12.csv). Nineteen installed. Ten checks passed including four help checks and one HTTP example. Ten failed or stopped. The CSV preserves the recorded time, result and command or setup note. Some Run C notes lack exact shell commands.

Selected SPRIX from the 47 other candidates for its keyless, dependency-free benchmark. On Linux with Python 3.14.4, staged demo.py, benchmark.py, benchmark_evaluator.py, sprix_learning.py, sprix_sage.py and sprix_types.py from the repository root. Ran `python3 demo.py` and `python3 benchmark.py`. The initial benchmark lacked benchmark_evaluator.py. Adding the upstream file fixed it. No package install or provider call. No live failover test. The other 46 received desk checks.

## Reading the evidence

Checked 13 December 2026 UTC. Each CSV URL identifies the upstream repository. The root README supplies interface signals. The root LICENSE or LICENSE.md supplies licence text where accessible. Treat absent or mixed terms as a reason to review before reuse. Paid-service mentions are screening flags. No billing or sign-in was tested.

The [dated GitHub snapshot](../facts/REPO_FACTS_2026-12.csv) supplies last commit, latest release date, archive status and additional compatibility signals. No listed repository was marked archived. A release of “none” means none recorded. GitHub issue searches used each repository with `is:issue is:open` and `is:issue is:closed`, excluding pull requests. **30+** is the retrieval limit, a lower bound. The [idea inventory](../facts/TOOL_IDEAS_2026-12.csv) supplies the per-tool design ideas and evidence labels. “None” means no evidence recorded there.

Interface lists are automated README mentions, including examples, dependencies and CI. They do not establish direction or working integration. Windows and OpenAI compatibility are documentation signals only. A proposed wrapper is a design suggestion. No Windows, Copilot or Ollama session was available. No measured token saving is inferred from test counts.
