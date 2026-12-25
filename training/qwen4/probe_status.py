"""Check the Kaggle memory probe without holding a runner (issue #717, Part 1).

Runs `kaggle kernels status` and, once the run has ended, `kaggle kernels
output` for the probe kernel. The kernel log is classified into one named
cause: still queued, GPU or internet not allowed on the account, model
download too slow, out of memory, a script error, or complete (with the
probe's memory.json numbers). A run still unfinished 12 hours after it was
pushed is reported as stalled, once.

Diagnosis of the 12 Dec 2026 run, from the evidence in this repository: the
old workflow (training/qwen4/auto.py) polled inside the Actions run for two
hours and posted only "two-hour polling limit reached" to issue #468. The
kernel's own log was never fetched, so no memory or speed numbers exist.
Which of the causes below it was can only be settled by the log this script
fetches; the two-hour window itself was the workflow's, not Kaggle's.

Only fixed messages and the probe's own measurements leave here.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

import auto
import probe_push

KERNEL_SUFFIX = "qwen4-step-1-memory"
STALL_SECONDS = 12 * 3600
STALL_MARKER = "Kaggle probe STALLED"

CAUSES = {
    "queued": "still queued on Kaggle",
    "access": "GPU or internet is not allowed on this Kaggle account",
    "download": "the model download was too slow or failed",
    "oom": "the kernel ran out of memory",
    "script": "a script error stopped the kernel",
    "auth": "the Kaggle API token was rejected",
    "unknown": "the log does not name a known cause",
}


def kernel_slug(env):
    user = env.get("KAGGLE_USERNAME")
    return f"{user}/{KERNEL_SUFFIX}" if user else None


def classify(status_text, log_text):
    """One cause key from the kernel status and log text."""
    text = f"{status_text}\n{log_text}".lower()
    if re.search(r"\bcomplete\b", status_text, re.I) and "traceback" not in text:
        return "complete"
    if "phone" in text and "verif" in text:
        return "access"
    if any(word in text for word in ("401", "unauthorized", "invalid token", "authentication")):
        return "auth"
    if re.search(r"out of memory|outofmemory|cuda error: out of memory|oom", text):
        return "oom"
    if re.search(r"queued|queueing|pending", text):
        return "queued"
    if any(word in text for word in ("download", "huggingface", "connection reset",
                                     "read timed out", "name resolution")):
        return "download"
    if "traceback" in text or "error" in text:
        return "script"
    if re.search(r"\b(running|queued)\b", status_text, re.I):
        return "queued"
    return "unknown"


def probe_numbers(report):
    """The step-3 numbers from memory.json: GPU/RAM peaks, seconds/step, tok/s."""
    numbers = {
        "peak_gpu_mib": [gpu.get("peak_allocated_mib") for gpu in report.get("gpus", [])],
        "peak_ram_mib": report.get("process_peak_rss_mib"),
        "seconds_per_step": report.get("seconds_per_step"),
        "tokens_per_second": report.get("tokens_per_second"),
    }
    return numbers


def describe(cause, report=None):
    if cause == "complete" and report:
        return auto.summary(report)
    if cause == "access":
        return (f"Kaggle FAIL — {CAUSES['access']}. If the account needs phone "
                f"verification for GPU or internet, do it at {auto.SETTINGS} "
                "(a step only the account owner can do).")
    if cause == "auth":
        return f"Kaggle FAIL — replace the rejected API token at {auto.SETTINGS}."
    return f"Kaggle FAIL — {CAUSES[cause]}."


def run(folder, invoke=subprocess.run, now=None):
    """Check the probe once. Returns (state, message).

    state is one of: complete, failed, running, stalled, missing, error.
    """
    env = probe_push.cli_env()
    if not probe_push.has_credentials(env):
        return "error", ("Kaggle FAIL — the API token is missing, create one at "
                         f"{auto.SETTINGS} and save it as KAGGLE_API_TOKEN.")
    kernel = kernel_slug(env)

    def cli(*args):
        result = invoke(["kaggle", "kernels", *args], env=env, timeout=300,
                        capture_output=True, text=True, errors="replace")
        return result.returncode, result.stdout + result.stderr

    if kernel is None:
        # With a token-only login the account slug is in the push metadata;
        # fall back to listing the account's kernels and matching the suffix.
        code, listing = cli("list", "--mine")
        match = re.search(rf"[\w.-]+/{KERNEL_SUFFIX}\b", listing) if code == 0 else None
        if not match:
            return "missing", "Kaggle FAIL — the probe kernel was not found on this account."
        kernel = match.group(0)
    code, status = cli("status", kernel)
    if code != 0:
        return "error", auto.refusal(status)
    if re.search(r"\bcomplete\b", status, re.I):
        out = Path(folder) / "output"
        out.mkdir(parents=True, exist_ok=True)
        cli("output", kernel, "-p", str(out))
        report_file = next(out.rglob("memory.json"), None)
        if report_file:
            report = json.loads(report_file.read_text())
            if report.get("status") == "ok" and report.get("stage") == "complete":
                return "complete", auto.summary(report)
            log_file = next(out.rglob("*.log"), None)
            log = log_file.read_text(errors="replace") if log_file else ""
            return "failed", describe(classify(status, log), report)
        log_file = next(out.rglob("*.log"), None)
        log = log_file.read_text(errors="replace") if log_file else ""
        return "failed", describe(classify(status, log))
    if re.search(r"\b(error|failed|cancelled|canceled)\b", status, re.I):
        out = Path(folder) / "output"
        out.mkdir(parents=True, exist_ok=True)
        cli("output", kernel, "-p", str(out))
        log_file = next(out.rglob("*.log"), None)
        log = log_file.read_text(errors="replace") if log_file else ""
        return "failed", describe(classify(status, log))
    pushed_file = Path(folder) / "pushed_at.txt"
    now = time.time() if now is None else now
    if pushed_file.exists():
        pushed_at = float(pushed_file.read_text().strip())
        if now - pushed_at > STALL_SECONDS:
            return "stalled", (f"{STALL_MARKER} — the probe has been running for over "
                               "12 hours without finishing, check https://www.kaggle.com/code.")
    return "running", "Kaggle probe still running."


def already_reported(gh, repo, marker):
    """True when a comment containing `marker` is already on issue #468."""
    result = gh(["issue", "view", "468", "--repo", repo, "--json", "comments"])
    try:
        comments = json.loads(result.stdout)["comments"]
    except (ValueError, KeyError, TypeError):
        return False
    return any(marker in (comment.get("body") or "") for comment in comments)


def main(argv=None):
    import sys
    args = list(sys.argv[1:] if argv is None else argv)
    post = "--post" in args
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        stamp = Path("pushed_at.txt")
        if stamp.exists():
            (folder / "pushed_at.txt").write_text(stamp.read_text())
        state, message = run(folder)
    print(message)
    if post and state in ("complete", "failed", "stalled"):
        import results_issue  # phone/llm/qwen4, on sys.path in the workflow

        def gh(arguments):
            return subprocess.run(["gh", *arguments], text=True, capture_output=True, check=True)

        repo = os.environ["GITHUB_REPOSITORY"]
        if state != "stalled" or not already_reported(gh, repo, STALL_MARKER):
            results_issue.post(gh, repo, message)
    return 0 if state in ("complete", "running") else 1


if __name__ == "__main__":
    raise SystemExit(main())
