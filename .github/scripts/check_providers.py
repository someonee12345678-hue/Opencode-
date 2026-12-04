"""Check each free AI service with one tiny request. Never prints or posts a key.

Run by .github/workflows/providers.yml when Micah comments /providers on an issue.
Writes a short Markdown table to the file named in RESULTS_FILE.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

CHECKS = [
    ("NVIDIA", "NVIDIA_API_KEY", "https://integrate.api.nvidia.com/v1/chat/completions",
     "minimaxai/minimax-m3.1-flash"),
    ("Groq", "GROQ_API_KEY", "https://api.groq.com/openai/v1/chat/completions",
     "openai/gpt-oss-120b"),
    ("Google AI Studio", "GEMINI_API_KEY",
     "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
     "gemini-flash-latest"),
]

# Anything that looks like a key or token is blanked before it can reach a comment.
SECRETISH = re.compile(r"(nvapi-|gsk_|AIza|sk-|ghp_|gho_|ghs_|github_pat_)\S*|[A-Za-z0-9_\-]{24,}")


def clean(text, keys):
    for key in keys:
        if key:
            text = text.replace(key, "[redacted]")
    return SECRETISH.sub("[redacted]", " ".join(str(text).split()))[:120]


def check(url, model, key):
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": "Reply with the single word OK."}],
        "max_tokens": 200,
    }).encode("utf-8")
    request = urllib.request.Request(url, data=body, headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        data = json.load(response)
    message = ((data.get("choices") or [{}])[0].get("message") or {})
    return message.get("content") or ""


def main():
    keys = [os.environ.get(env, "") for _, env, _, _ in CHECKS]
    lines = ["| Service | Secret | Result | Seconds |", "|---|---|---|---|"]
    for name, env, url, model in CHECKS:
        key = os.environ.get(env, "")
        if not key:
            lines.append(f"| {name} | `{env}` | not saved | |")
            continue
        started = time.time()
        try:
            reply = check(url, model, key)
            result = f"OK, `{model}` replied: {clean(reply, keys) or '(empty)'}"
        except urllib.error.HTTPError as error:
            try:
                detail = error.read().decode("utf-8", "replace")
            except Exception:
                detail = ""
            result = f"FAILED: HTTP {error.code} {clean(detail, keys)}"
        except Exception as error:
            result = f"FAILED: {type(error).__name__}"
        lines.append(f"| {name} | `{env}` | {result} | {time.time() - started:.1f} |")
    with open(os.environ["RESULTS_FILE"], "w", encoding="utf-8") as handle:
        handle.write("Free AI services check (one tiny request each; keys never shown)\n\n")
        handle.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
