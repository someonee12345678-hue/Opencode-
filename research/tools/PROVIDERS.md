# Free model providers for Micah's bots

Source: only `research/tools/TOOLS_2026-12-02_SUMMARY.md` and the five `TOOLS_*.md` files in this directory. No web research. Date checked: 2026-12-03.

"VERIFIED from a file" means a source file states the free offer; it does not mean a live request was made.

| provider | models we'd use | free limit (as written in the files) | how to sign in (env var or key) | data rule | status | date checked |
|---|---|---|---|---|---|---|
| OpenCode Zen | MiniMax M2.5 Free, MiMo V2, Nemotron 3 Super Free, DeepSeek V4 Free, Trinity Large Preview Free | not stated (no numeric limit in the files) | `OPENCODE_API_KEY` | not stated in the files | VERIFIED from a file | 2026-12-03 |
| NVIDIA NIM | not named in the files | not stated ("free access / free keys"; no numeric limit in the files) | free key (env var not named in the files) | not stated in the files | VERIFIED from a file | 2026-12-03 |
| Groq | not named in the files | not stated ("free access / free keys"; no numeric limit in the files) | `GROQ_API_KEY` | not stated in the files | VERIFIED from a file | 2026-12-03 |
| Google Gemini API | Gemini 3.8 Flash, Gemini 3.6 Flash, Gemini 3.5 Flash-Lite, Gemini 4 Hydrogen | "Free of charge" on the Free tier; per-model limits vary in AI Studio; RPD quotas reset at midnight Pacific | Google API key for a separate project, stored in an Actions secret or Termux environment variable (var name not given in the files) | Free-tier text is used to improve Google's products: public or made-up text only; no client or privileged legal material | VERIFIED from a file | 2026-12-03 |
| SambaNova | not named in the files | UNVERIFIED: one catalog lists trial credit ($5, 3 months); another records it as delisted on 2026-09-23 because the console requires a payment method and purchased credits; new-account free activation is unconfirmed | Micah's existing API key (env var not named in the files) | not stated in the files | UNVERIFIED | 2026-12-03 |
| Kilo Auto Free | `kilo-auto/free` (Auto Free) | not stated (routes to the best available free models; no numeric limit in the files) | Kilo account / `kilo auth`; BYOK keys via `KILO_CONFIG_CONTENT` or `{env:...}` | May log prompts and route to NVIDIA trial endpoints: public or made-up text only; use BYOK for private code | VERIFIED from a file | 2026-12-03 |
| Cerebras | not named in the files | not stated (catalog-listed as free access; no numeric limit in the files) | API key (env var not named in the files) | not stated in the files | VERIFIED from a file | 2026-12-03 |
| Cloudflare Workers AI | not named in the files | not stated (catalog-listed as free access; no numeric limit in the files) | API key (env var not named in the files) | not stated in the files | VERIFIED from a file | 2026-12-03 |
| Mistral | not named in the files | not stated (catalog-listed as free access; no numeric limit in the files) | API key (env var not named in the files) | not stated in the files | VERIFIED from a file | 2026-12-03 |
| Z.ai/GLM | not named in the files | not stated (catalog-listed as free access; no numeric limit in the files) | API key (env var not named in the files) | not stated in the files | VERIFIED from a file | 2026-12-03 |
| Cohere | not named in the files | not stated (catalog-listed as free access; no numeric limit in the files) | API key (env var not named in the files) | not stated in the files | VERIFIED from a file | 2026-12-03 |
| OpenRouter free models | not named in the files | not stated (catalog-listed as free access; no numeric limit in the files) | API key (env var not named in the files) | not stated in the files | VERIFIED from a file | 2026-12-03 |

## Use order

For public work, our bots try providers in this order:

1. OpenCode Zen
2. NVIDIA NIM
3. Groq
4. Google Gemini API
5. Cerebras
6. Cloudflare Workers AI
7. Mistral
8. Z.ai/GLM
9. Cohere
10. OpenRouter free models
11. Kilo Auto Free
12. SambaNova (only after Micah's existing key is tested)

OpenCode Zen, NVIDIA NIM, Groq and Gemini lead because the files name them as existing free lanes; the catalog-listed providers follow as candidates. Kilo Auto Free is public-only, and SambaNova is last because it is unverified.

Never send private or legal-client text to a provider whose data rule forbids it. The Gemini free tier and Kilo Auto Free are public or made-up text only. Providers whose data rule is "not stated in the files" stay off private and legal-client text until their rule is confirmed.
