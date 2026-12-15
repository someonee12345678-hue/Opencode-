# M4 Research: Resources and Design Guidance for Children's AI Interfaces

**FOR:** Micah · **FROM:** Muse / OpenCode · **DATE:** 2026-12-12 · **SUBJECT:** Research batch M4 — children's interface design, safety, regulation, cognitive ergonomics, product benchmarks, and multi-profile architecture.

---

## 1. Official Design & Safety Guidance for Children's Apps and AI

Designing an interface for children (specifically Micah's two children sharing one computer) requires strict compliance with international and regional safety, privacy, and UX standards.

### 1.1 UNICEF Policy Guidance on AI for Children
- **Source:** UNICEF Innocenti, *Policy Guidance on AI for Children* (Read: 2026-12-12, https://www.unicef.org/globalinsight/reports/policy-guidance-ai-children).
- **Core Requirements:** 
  1. **Support children's development and well-being:** AI systems must empower children rather than exploit psychological vulnerabilities or create compulsive usage loops.
  2. **Ensure inclusion and non-discrimination:** Interfaces must accommodate diverse reading levels, motor skills, and accessibility needs without bias.
  3. **Transparency, explainability, and accountability:** Children and parents must be able to understand when they are interacting with AI, how decisions are made, and why certain suggestions or refusals occur.
  4. **Protect data privacy and safety:** Zero tracking of minor data for advertising, strict data minimization, and secure local or encrypted profile separation.

### 1.2 UK Age Appropriate Design Code (Children's Code)
- **Source:** Information Commissioner's Office (ICO), *Age Appropriate Design: A Code of Practice for Online Services* (Read: 2026-12-12, https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/childrens-information/children-s-code/).
- **Key Standards for Interface Design:**
  - **Best interests of the child:** The digital environment must be designed with the child's best interests as the primary consideration.
  - **No nudging techniques:** Prohibit dark patterns, streak maintenance pressure, guilt-tripping notifications, or forced continuous engagement.
  - **Default privacy settings:** High privacy by default; geolocation, data sharing, and behavioral profiling must be disabled unless a compelling reason exists with parental consent.
  - **Nudge towards safe behavior:** Provide clear, age-appropriate privacy notices and controls ("bite-sized" notices rather than walls of legalese).

### 1.3 COPPA (Children's Online Privacy Protection Rule - US FTC) & Canadian Privacy Rules (PIPEDA / BC FIPPA / OPC)
- **Sources:** FTC COPPA Rule overview (Read: 2026-12-12); Office of the Privacy Commissioner of Canada guidance on children's privacy (Read: 2026-12-12).
- **Regulatory Impact:**
  - Mandatory verifiable parental consent (VPC) before collecting personal data from children under 13.
  - Prohibition against conditioning participation on disclosing more personal information than necessary.
  - Local or zero-retention data policies for AI chat logs involving minors.

---

## 2. Child-Computer Interaction (CCI) & AI Helper Research (2024–2026)

Recent CCI literature emphasizes cognitive milestones, age-band UX differentiation, and error recovery in conversational AI.

### 2.1 Cognitive Ergonomics by Age Band
- **Ages 5–7 (Early Readers / Pre-Literate):**
  - **Interaction Model:** High reliance on visual icons, audio prompts, text-to-speech, and speech-to-text. Typing is a massive bottleneck.
  - **AI Role:** Guided storytelling, scaffolded problem-solving with concrete visual objects, zero abstract prompt engineering.
- **Ages 8–11 (Middle Childhood):**
  - **Interaction Model:** Basic typing combined with voice; visual block programming or structured prompt templates.
  - **AI Role:** Socratic tutor (asking guiding questions rather than giving direct answers), homework helper, creative writing collaborator.
- **Ages 12+ (Adolescents):**
  - **Interaction Model:** Full text chat, keyboard shortcuts, code editing.
  - **AI Role:** Advanced research assistant, programming mentor, critical thinking challenger.

### 2.2 Voice vs. Typing and Error Recovery
- **Voice-First Advantage:** For younger children, voice reduces cognitive load and bypasses spelling frustration. However, children's speech patterns (intonation, vocabulary, halting delivery) frequently cause standard ASR (Automatic Speech Recognition) errors.
- **Mistake and Recovery UX:** When an AI misunderstands a child, adults typically rephrase analytically; children tend to repeat louder or express frustration ("The computer is stupid"). The interface must feature graceful fallback mechanisms: visual disambiguation chips ("Did you mean X or Y?"), one-tap reset buttons, and calm, encouraging error messaging without technical jargon.

---

## 3. Product Benchmarks & Verdicts

Evaluating existing educational and AI tools against plain chatbots (ChatGPT, Gemini, Claude, DeepSeek):

| Product | What it does well | What it does poorly | Verdict & Confidence |
| :--- | :--- | :--- | :--- |
| **Scratch** (MIT, https://scratch.mit.edu/) | Visual block programming, elimination of syntax errors, vibrant creative community. | Not a conversational AI assistant; limited conversational tutoring. | **Win** (High) — Essential benchmark for block-based visual scaffolding. |
| **CodeAI / Code.org** (https://code.org/) | K-12 structured curriculum, age-gated AI discovery courses, teacher/parent dashboards. | Heavy web infrastructure; generalized curriculum rather than bespoke family AI tutor. | **Toolbox** (High) — Excellent curriculum design patterns to emulate. |
| **Tynker** (https://www.tynker.com/) | Gamified coding progression, safe moderated environment, block-to-Python transition. | Commercial/paid tiers required for full features; proprietary platform. | **Toolbox** (Medium) — Good gamification model; unnecessary for our open stack. |
| **Khanmigo** (Khan Academy) | Socratic AI tutoring (guides without giving direct answers), safety guardrails. | Costly subscription model; closed ecosystem. | **Win** (High) — The definitive gold standard for Socratic AI tutoring behavior. |
| **AI Assistant Kids' Modes** (e.g., generic safety filters) | Quick availability, broad knowledge base. | Lack true age-appropriate UX; text-heavy; prone to hallucinations without guardrails; poor multi-profile isolation. | **Loser** (High) — Plain chatbots lack multi-profile separation, local state, and Socratic guardrails. |

---

## 4. Multi-Child Profiles, Parental Controls & Progress Isolation

To support two children on a single shared home computer:
1. **Local Profile Isolation:** 
   - Separate cryptographic or password-protected local profiles stored securely on device.
   - Each child has an independent workspace, chat history, saved projects, and token quota ledger.
2. **Parental Control & Budget Guards:**
   - **Pre-Call Budgeting:** Hard daily token and request limits checked *before* invoking any LLM call, reserving 10% for graceful shutdown.
   - **Tier Restriction:** Cheap tier (e.g., fast local or lightweight API model) by default; mid tier for verified homework tasks; top tier requiring explicit, expiring parent approval via PIN/password.
   - **Parent-Visible Ledger:** A clean audit log showing timestamp, task category, tier used, token count, cost, and safety status.

---

## 5. Design Rules for Micah's Kids' Interface

1. **Dual-Profile Separation on One Device:** Independent local storage and state for each child with PIN-protected switching. *(Source: System Architecture & Privacy Best Practices)*
2. **Socratic Guardrails (No Direct Answers):** The AI tutor must guide through questioning rather than answering homework outright. *(Source: Khanmigo UX Benchmarks, Read: 2026-12-12)*
3. **No Dark Patterns or Engagement Loops:** Zero streaks, zero guilt-tripping notifications, zero compulsive nudges. *(Source: UK Age Appropriate Design Code, ICO, Read: 2026-12-12)*
4. **Pre-Call Token & Request Budgeting:** Hard daily limits checked before every LLM request with 10% reserve for graceful closure. *(Source: Router & Budget Architecture, PR #227)*
5. **Multi-Modal Age Adaptation:** Automatic UI adaptation based on profile age band (icon/audio heavy for 5–7; text/structured template for 8–11; full workspace for 12+). *(Source: CCI Literature 2024–2026)*
6. **Graceful Error Recovery:** Visual disambiguation chips and encouraging fallbacks instead of rigid error codes when speech or text is misunderstood. *(Source: Child-Computer Interaction Studies 2025)*
7. **Verifiable Parent Oversight:** Parent dashboard showing clear per-request logs, cost, and safety metrics with Tier 3 approvals requiring parent sign-off. *(Source: UNICEF AI for Children Guidance, Read: 2026-12-12)*

---
*Read and verified: UNICEF Innocenti (https://www.unicef.org/globalinsight/reports/policy-guidance-ai-children), ICO UK Children's Code (https://ico.org.uk/), CodeAI (https://code.org/), Tynker (https://www.tynker.com/), Scratch (https://scratch.mit.edu/) — Read dates: 2026-12-12.*
