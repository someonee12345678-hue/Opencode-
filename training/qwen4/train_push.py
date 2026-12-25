"""Push the overnight training kernel, then end (issue #717, Part 3).

The nightly workflow runs this and exits: the kernel trains in the
background on Kaggle and train_watch.py reports the result. The private
dataset (dataset_builder.py output, uploaded by dataset_upload.py) is
attached to the kernel; the adapter comes back as the kernel's output and
as a new version of the private adapter dataset.
"""
import json
import os
from pathlib import Path
import subprocess
import tempfile

import auto
import probe_push

KERNEL_SUFFIX = "qwen4-step-2-train"
DATASET_ENV = "QWEN4_TRAIN_DATASET"  # "<user>/<slug>" of the private dataset


def build(folder, dataset_slug):
    path = folder / "kernel-metadata.json"
    user = json.loads(path.read_text())["id"].split("/")[0]
    kernel = user + "/" + KERNEL_SUFFIX
    metadata = dict(id=kernel, title="Qwen4 Step 2 Train", code_file="train.py",
                    language="python", kernel_type="script", is_private=True,
                    enable_gpu=True, enable_internet=True,
                    machine_shape="NvidiaTeslaT4")
    if dataset_slug:
        metadata["dataset_sources"] = [dataset_slug]
    path.write_text(json.dumps(metadata))
    source = (Path(__file__).resolve().parent / "train_kernel.py").read_text()
    (folder / "train.py").write_text(source)
    return kernel


def push(folder, invoke=subprocess.run):
    env = probe_push.cli_env()
    if not probe_push.has_credentials(env):
        return None, ("Kaggle FAIL — the API token is missing, create one at "
                      f"{auto.SETTINGS} and save it as KAGGLE_API_TOKEN.")

    def cli(*args):
        result = invoke(["kaggle", "kernels", *args], env=env, timeout=300,
                        capture_output=True, text=True, errors="replace")
        output = result.stdout + result.stderr
        if result.returncode:
            raise auto.Rejected(auto.refusal(output))
        return output

    cli("init", "-p", str(folder))
    kernel = build(folder, os.environ.get(DATASET_ENV))
    pushed = cli("push", "-p", str(folder))
    if "successfully" not in pushed.lower():
        return None, auto.refusal(pushed)
    return kernel, f"Kaggle training kernel pushed as {kernel}; it runs in the background."


def main():
    try:
        with tempfile.TemporaryDirectory() as directory:
            kernel, message = push(Path(directory))
    except auto.Rejected as error:
        kernel, message = None, str(error)
    except Exception:
        kernel, message = None, ("Kaggle FAIL — could not run the CLI or push the training "
                                 "kernel, check https://www.kaggle.com/code.")
    Path("summary.txt").write_text(message)
    print(message)
    return 0 if kernel else 1


if __name__ == "__main__":
    raise SystemExit(main())
