"""Run the private Kaggle probe. Only fixed messages and measurements leave here."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

SETTINGS = "https://www.kaggle.com/settings"
HERE = Path(__file__).resolve().parent
STAGES = ("installation", "setup", "data", "load", "lora", "train", "export", "complete")


def refusal(detail):
    detail = detail.lower()
    if "phone" in detail and "verif" in detail:
        return f"Kaggle FAIL — verify your phone for GPU access at {SETTINGS}."
    if any(word in detail for word in ("401", "unauthorized", "invalid token", "authentication")):
        return f"Kaggle FAIL — replace the rejected API token at {SETTINGS}."
    return "Kaggle FAIL — Kaggle refused the run or request, check GPU availability at https://www.kaggle.com/code."


def metric(value):
    return f"{value:.2f}" if type(value) in (float, int) else "unavailable"


def summary(report):
    stage = report.get("stage")
    if stage not in STAGES:
        stage = "unknown"
    verdict = "PASS" if report.get("status") == "ok" and stage == "complete" else "FAIL"
    peaks = ", ".join(
        f"GPU {i} peak allocated {metric(gpu.get('peak_allocated_mib'))} MiB "
        f"(reserved {metric(gpu.get('peak_reserved_mib'))} MiB)"
        for i, gpu in enumerate(report.get("gpus", [])))
    return (f"Kaggle {verdict} — last stage {stage}. {peaks or 'GPU memory unavailable'}. "
            f"Peak RSS {metric(report.get('process_peak_rss_mib'))} MiB. "
            f"Seconds per optimizer step {metric(report.get('seconds_per_step'))}.")


def build(folder):
    path = folder / "kernel-metadata.json"
    user = json.loads(path.read_text())["id"].split("/")[0]
    kernel = user + "/qwen4-step-1-memory"
    path.write_text(json.dumps(dict(id=kernel, title="Qwen4 Step 1 Memory",
        code_file="probe.py", language="python", kernel_type="script", is_private=True,
        enable_gpu=True, enable_internet=True, machine_shape="NvidiaTeslaT4")))
    install = (HERE / "install.py").read_text()
    probe = (HERE.parents[1] / "phone/llm/qwen4/kaggle_memory.py").read_text()
    # Keep the kernel successful on probe failure so Kaggle publishes partial metrics.
    (folder / "probe.py").write_text(f'''import subprocess, sys
from pathlib import Path
if subprocess.call([sys.executable, "-c", {install!r}]) == 0:
    subprocess.call([sys.executable, "-c", {probe!r}])
else:
    Path("memory.json").write_text('{{"status":"failed","stage":"installation"}}')
''')
    return kernel


class Rejected(Exception):
    pass


def run(folder):
    env = {k: v for k, v in os.environ.items() if v or not k.startswith("KAGGLE_")}
    if env.get("KAGGLE_API_TOKEN"):
        env.pop("KAGGLE_USERNAME", None)
        env.pop("KAGGLE_KEY", None)
    elif not (env.get("KAGGLE_USERNAME") and env.get("KAGGLE_KEY")):
        return f"Kaggle FAIL — the API token is missing, create one at {SETTINGS} and save it as KAGGLE_API_TOKEN."

    def cli(*args):
        result = subprocess.run(["kaggle", "kernels", *args], env=env, timeout=180,
                                capture_output=True, text=True, errors="replace")
        output = result.stdout + result.stderr
        if result.returncode:
            raise Rejected(refusal(output))
        return output

    cli("init", "-p", folder)
    kernel = build(folder)
    pushed = cli("push", "-p", folder)
    if "successfully" not in pushed.lower():
        return refusal(pushed)
    deadline = time.monotonic() + 7200
    while time.monotonic() < deadline:
        time.sleep(30)
        status = cli("status", kernel)
        if re.search(r"\b(error|failed|cancelled|canceled)\b", status, re.I):
            return refusal(status)
        if re.search(r"\bcomplete\b", status, re.I):
            cli("output", kernel, "-p", folder, "--file-pattern", r".*memory\.json$")
            report = next(folder.rglob("memory.json"), None)
            if report:
                return summary(json.loads(report.read_text()))
            return "Kaggle FAIL — no memory report was produced, check https://www.kaggle.com/code."
    return "Kaggle FAIL — two-hour polling limit reached, check https://www.kaggle.com/code."


if __name__ == "__main__":
    try:
        with tempfile.TemporaryDirectory() as directory:
            message = run(Path(directory))
    except Rejected as error:
        message = str(error)
    except Exception:
        message = "Kaggle FAIL — could not run the CLI or read results, check https://www.kaggle.com/code."
    Path("summary.txt").write_text(message)
