# Try the case-law engine from your phone

> **Made-up test facts only. Not legal advice.**

UCLRCDE v0 reads a made-up family-law scenario, searches public BC case law
on A2AJ, quotes the judgments, and writes a short answer. Code checks every
quotation word for word, and a second model from a different company
criticises the answer.

You need no setup. You use a GitHub issue as the question box.

## Five steps

1. **Open a new issue** in this repository. Tap **Issues → New issue**.
2. **Paste a made-up scenario.** Do not use a real case, a real name, a real
   date or anything private. Keep it under **20,000 characters**. Say what
   the situation is, what each parent wants, and what question you want
   answered. A made-up example: "A parent in BC wants to move to another city
   with the child. The other parent objects. The parents share parenting time
   and the child is settled in school. Can the move go ahead?"
3. **Add the label `ask-engine`** to the issue. Only the repository owner can
   start a run, so the label must be added by the owner's account.
4. **Wait for the reply.** The job is allowed up to 20 minutes. The engine
   posts its report as a comment on the issue.
5. **Read the report.** It starts with the banner, then the answer and its
   quotations, the cases used, one row per step (model, tokens, seconds,
   error code), the paid-model cost estimate, and the verification result.

You can also run it by hand: **Actions → Ask the case-law engine → Run
workflow**, paste the scenario, and read the report in the run summary.

## What it does

- Turns the scenario into issues, key facts and legal tests.
- Searches **only** public BC case law (BCCA and BCSC) through the free A2AJ
  API, at most **12 searches** and **5 judgment fetches** per question.
- Quotes the judgments and writes an answer **only** from those quotations.
- Checks every quotation word for word with code. A quotation that does not
  match is dropped, the answer is redone once, and the report says so.
- Asks a critic model from **the other provider** to flag claims the
  quotations do not support.
- Shows the models, tokens, timing and error codes for every step.

## What it does not do

- It does **not** give legal advice. The facts are invented for a test.
- It does **not** read or store real case files, real names or private data.
- It does **not** search the open web. Only A2AJ case law is searched.
- It does **not** remember earlier questions. Each issue is a fresh run.
- It does **not** promise a perfect answer. It shows its quotations and its
  verification result so you can judge them.

## Security controls

| Control | What it means |
|---|---|
| **Keys only in secrets** | The NVIDIA and Groq keys come from GitHub secrets. They are never printed, logged or written to a file, and a missing key is skipped silently. |
| **Owner-only label** | A run starts only when the label `ask-engine` is added by the repository owner's account. Anyone else's label does nothing. |
| **Input size cap** | A scenario over **20,000 characters** is refused with `UC-U1` before any search or model call. |
| **No real case text** | The repository holds only invented fixtures. The engine sends a model only the scenario, the A2AJ text and short artifacts derived from them. No files, paths, environment or keys. |
| **Quotes checked by code** | Every quotation is compared with the judgment text. A miss raises `UC-Q1`, the quotation is dropped, and the answer is redone once. |
| **A critic from a different company** | The answer is checked by a model on the provider that did not write it, so one company does not mark its own work. |
| **Least privilege** | The workflow has only `contents: read` and `issues: write`. It cannot change code, workflows or other people's issues. |
| **Time and request caps** | The job stops after 20 minutes; the engine stops after 12 A2AJ searches and 5 fetches, with a polite gap between requests. |
| **No shell injection** | The issue body arrives in an environment variable and is passed to the engine as a quoted argument. The report is posted from a file, not pasted into a command. |

If no reply appears, the label may have been added by someone other than the
owner, the workflow may not be installed in `.github/workflows/` yet, or the
free lanes may be busy. The step table in the report, when there is one,
shows the error code.
