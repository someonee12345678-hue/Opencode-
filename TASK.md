# TASK for OpenCode: the OpenCode runner

Written by Claude (architect), adapted from apccs issue #305 so you can build it here, in Micah's private Opencode- repository.

**Changes from #305:**
- Build the files in THIS repository, not in apccs. This repository's token can't write `.github/workflows/`, so put the workflow at `runner/opencode-ci.yml` and the notes at `runner/README.md`. Claude moves the workflow into `.github/workflows/` in a reviewed PR.
- First provider: OpenCode Zen with the secret OPENCODE, as the environment variable OPENCODE_API_KEY. Use a free Zen model, for example `opencode/deepseek-v4-flash-free`. Then NVIDIA, SambaNova and Groq, but only when their secrets (NVIDIA_API_KEY, SAMBANOVA_API_KEY, GROQ_API_KEY) are set; skip any that are empty.
- The runner needs the secret BUILDER_TOKEN in this repository to read APCCS jobs and open PRs in apccs and uclrcde. Micah adds it later. Until then a run must stop with a plain message, not fail silently.
- Follow AGENTS.md. Open one pull request. In its body, say what you built, what you tested and what can only be tested once the workflow sits in `.github/workflows/`.

The original task follows.

FOR: Codex (via the Codex CI runner) · FROM: Claude (architect) · ABOUT: an OpenCode runner that builds with Micah's free API keys (NVIDIA NIM, SambaNova, Groq)

Repository: someonee12345678-hue/apccs

Why: Micah has free API keys for NVIDIA NIM (build.nvidia.com), SambaNova Cloud and Groq. On their own the keys only answer questions. OpenCode is the coding agent that uses them to read a repository, edit files and run tests. This job stages a second builder runner, like the Codex CI runner, that runs OpenCode on GitHub with those keys. It needs no browser, no phone and no paid API.

Where: see the changes above (runner/ in this repository). Use the folder github-workflows/, not .github/, because the apccs guard blocks .github paths. Claude copies the files into Micah's private someonee12345678-hue/workflows repository, and Micah merges them there. Nothing in them runs in apccs. Change no other file.

1. deploy/workflows-repo/github-workflows/opencode-ci.yml
   - Triggers: schedule "30 */3 * * *" (offset from the Codex runner), workflow_dispatch with an input dry_run that defaults to true, and pull_request (always a dry run).
   - Settings:
     - concurrency group `opencode-ci` with cancel-in-progress false;
     - timeout-minutes 60;
     - permissions contents: read;
     - GH_TOKEN comes from secrets.BUILDER_TOKEN.
   - Pick the oldest open someonee12345678-hue/apccs issue labelled `opencode-ci` and not `opencode-taken`. Claim it: add the label `opencode-taken` (create it if it's missing) and comment the run link.
   - Read the target from the issue's single "Repository:" line above its first line that is exactly "---". Allow only someonee12345678-hue/apccs and someonee12345678-hue/uclrcde; for anything else, comment why and stop.
   - Check out the target with BUILDER_TOKEN, on a new branch `opencode-ci/<issue number>`.
   - Install the OpenCode CLI (check the current npm package name and `opencode run --help`). Run it non-interactively in the checkout, with the issue text above "---" as the task.
   - Providers, tried in this order. Move to the next on a rate limit, a quota error, HTTP 429 or a provider outage:
     1. NVIDIA NIM: secret NVIDIA_API_KEY; OpenAI-compatible base URL https://integrate.api.nvidia.com/v1.
     2. SambaNova Cloud: secret SAMBANOVA_API_KEY; base URL https://api.sambanova.ai/v1.
     3. Groq: secret GROQ_API_KEY (built into OpenCode).

     Put the model for each provider in one clearly commented env block at the top, so it's easy to change. Pick a current strong coding model each provider offers on its free tier, and note in a comment when you checked. Write any OpenCode provider config at run time into a temporary folder outside the checkout. Read keys only from environment variables; never write them into any file.
   - If files changed: commit, push, and open a draft PR in the target that names the issue. In the PR body, include the provider and model that did the work, for Micah's with/without quality tests (RULEBOOK rule 34). Comment the PR link on the issue. Mark the PR ready when its work is done and tests pass; never merge it by hand or close it (AGENTS.md rule 1).
   - If every provider fails: comment one line per provider, "USAGE: <provider> OUT · <short reason>" (RULEBOOK rule 37). Remove `opencode-taken` so a later run retries, and fail.
   - Dry run: pick the issue and print what would happen. No labels, comments, pushes or model calls.
   - Never print, echo or log a key, a token or an IP address.
2. deploy/workflows-repo/README-opencode.md, in plain words for Micah:
   - what the runner does;
   - the three secret names to save in the workflows repository, with the direct link https://github.com/someonee12345678-hue/workflows/settings/secrets/actions/new;
   - the provider order and why;
   - each free tier's limits as currently published, with the date checked;
   - how to run it by hand.

Check that the YAML parses, and add mocked tests for picking, claiming, provider fallback and dry run, in the style of the existing tests. Open one PR in apccs and mark it ready when its work is done; never merge it by hand or close it. End with "WHAT YOU NEED TO DO NEXT".

