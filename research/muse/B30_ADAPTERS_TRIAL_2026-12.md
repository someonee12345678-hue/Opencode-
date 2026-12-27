# B30 adapters trial — one sample job through each framework adapter

Date: 2026-12-26. Batch: Opencode- issue #732, part `adapters`.
Sample job (public, made-up): "Write a one-line Python function that adds two numbers."
Environment: scratch venv, pydantic-ai 2.84.0, langgraph 1.3.6, zero credentials.
The same job without an adapter is the factory's offline MockChatbot.

## Licences (checked firsthand before building)

- Pydantic AI — MIT (Copyright Pydantic Services Inc.), read from
  https://github.com/pydantic/pydantic-ai/blob/main/LICENSE — allows this use.
- LangGraph — MIT (Copyright LangChain, Inc.), read from
  https://github.com/langchain-ai/langgraph/blob/main/LICENSE — allows this use.

Neither framework's code is vendored; both adapters import lazily and sit
behind config flags that are off by default
(`framework_adapters.pydantic_ai.enabled`, `framework_adapters.langgraph.enabled`).

## Results

| Run | Time | Tokens | Result |
| --- | --- | --- | --- |
| No adapter (MockChatbot direct) | ~0.0 s | ~47 estimated (chars/4) | The mock's standard plan + `def solved(): return 42` reply (131 chars) |
| Pydantic AI adapter, offline TestModel | 1.43 s | 64 reported by the framework (60 in / 4 out, 1 request); **0 real tokens spent** — TestModel runs offline | "success (no tool calls)" — TestModel's canned reply; the framework ran end to end (agent build, run, usage accounting) |
| LangGraph adapter (inner = MockChatbot, default approver) | 0.74 s | ~47 estimated (chars/4), same as baseline | Reply identical to the no-adapter baseline (131 chars); graph recorded approved=true |
| LangGraph adapter, approver refuses | — | — | Run stopped at the mid-run approval step: "APPROVAL REFUSED: the run stopped at the mid-run approval step." |

## Reading

- Both adapters work through the factory's existing `ChatbotService`
  interface; nothing else in the factory changed, and with the flags off
  (the default) the factory behaves exactly as before.
- Pydantic AI's TestModel proves the plumbing, not answer quality: its
  reply is a canned string. A real model is the owner's config choice
  (`mode: "model"` plus a model string); no key was used or needed here.
- LangGraph adds the mid-run approval gate the issue asked for and costs
  nothing over the inner lane it wraps (same reply, same estimated
  tokens, ~0.7 s of local graph overhead on this machine).
- The router's legal gate is untouched: neither adapter is a
  DeepSeek-served lane, and the policy gate still decides publishing.
