"""Watch the overnight training kernel and report to issue #468 (#717, Part 3).

Each check: fetch the training kernel's status and, when it has ended, its
train_report.json, and post one fixed-format line to #468. If training has
failed two nights in a row, the report says so at once and names the Colab
backup lane (training/qwen4/colab_backup.py) as the takeover, per the
issue's backup rule. Only fixed messages and the report's own numbers
leave here.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import auto
import probe_push
import train_push

FAIL_MARKER = "Qwen4 training FAIL"
PASS_MARKER = "Qwen4 training PASS"
SWITCH_MARKER = "Qwen4 training BACKUP — two failed nights"


def verdict(report):
    if report and report.get("status") == "ok" and report.get("stage") == "complete":
        return "ok"
    if report and report.get("status") == "skipped":
        return "skipped"
    return "failed"


def summary(report):
    state = verdict(report)
    if state == "ok":
        return (f"{PASS_MARKER} — {report.get('completed_steps')} steps, "
                f"loss {report.get('training_loss')}, {report.get('rows')} rows, "
                f"adapter {', '.join(report.get('adapter_files') or []) or 'none'}.")
    if state == "skipped":
        return f"Qwen4 training SKIPPED — {report.get('reason', 'budget used up')}."
    stage = (report or {}).get("stage", "unknown")
    return f"{FAIL_MARKER} — last stage {stage}."


def consecutive_failures(bodies):
    """Trailing FAIL count in #468 comment bodies, newest last."""
    count = 0
    for body in reversed(bodies):
        if FAIL_MARKER in body:
            count += 1
        elif PASS_MARKER in body or "SKIPPED" in body and "training" in body:
            break
    return count


def run(folder, invoke=subprocess.run):
    """Returns (state, message, report). state: complete/failed/running/error."""
    env = probe_push.cli_env()
    if not probe_push.has_credentials(env):
        return "error", ("Kaggle FAIL — the API token is missing, create one at "
                         f"{auto.SETTINGS} and save it as KAGGLE_API_TOKEN."), None

    def cli(*args):
        result = invoke(["kaggle", "kernels", *args], env=env, timeout=300,
                        capture_output=True, text=True, errors="replace")
        return result.returncode, result.stdout + result.stderr

    user = env.get("KAGGLE_USERNAME")
    kernel = f"{user}/{train_push.KERNEL_SUFFIX}" if user else None
    if kernel is None:
        code, listing = cli("list", "--mine")
        match = re.search(rf"[\w.-]+/{train_push.KERNEL_SUFFIX}\b", listing) if code == 0 else None
        if not match:
            return "error", "Kaggle FAIL — the training kernel was not found on this account.", None
        kernel = match.group(0)
    code, status = cli("status", kernel)
    if code != 0:
        return "error", auto.refusal(status), None
    if re.search(r"\bcomplete\b", status, re.I):
        out = Path(folder) / "output"
        out.mkdir(parents=True, exist_ok=True)
        cli("output", kernel, "-p", str(out))
        report_file = next(out.rglob("train_report.json"), None)
        report = json.loads(report_file.read_text()) if report_file else None
        return ("complete" if verdict(report) == "ok" else "failed"), summary(report), report
    if re.search(r"\b(error|failed|cancelled|canceled)\b", status, re.I):
        out = Path(folder) / "output"
        out.mkdir(parents=True, exist_ok=True)
        cli("output", kernel, "-p", str(out))
        report_file = next(out.rglob("train_report.json"), None)
        report = json.loads(report_file.read_text()) if report_file else None
        return "failed", summary(report), report
    return "running", "Qwen4 training still running.", None


def main(argv=None):
    import sys
    args = list(sys.argv[1:] if argv is None else argv)
    with tempfile.TemporaryDirectory() as directory:
        state, message, _report = run(Path(directory))
    print(message)
    if "--post" in args and state in ("complete", "failed"):
        import results_issue  # phone/llm/qwen4, on sys.path in the workflow

        def gh(arguments):
            return subprocess.run(["gh", *arguments], text=True, capture_output=True, check=True)

        repo = os.environ["GITHUB_REPOSITORY"]
        results_issue.post(gh, repo, message)
        if state == "failed":
            listing = gh(["issue", "view", "468", "--repo", repo, "--json", "comments"])
            bodies = [c.get("body") or "" for c in json.loads(listing.stdout)["comments"]]
            if consecutive_failures(bodies) >= 2 and not any(SWITCH_MARKER in b for b in bodies[-6:]):
                results_issue.post(gh, repo,
                                   f"{SWITCH_MARKER} in a row. Switching to the Colab backup "
                                   "lane (training/qwen4/colab_backup.py): G4 first, then "
                                   "A100 80 GB, then T4, 30 units a round at most.")
    return 0 if state in ("complete", "running") else 1


if __name__ == "__main__":
    raise SystemExit(main())
