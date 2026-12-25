"""Push the private Kaggle memory probe kernel, then end (issue #717, Part 1).

The old runner (training/qwen4/auto.py) held a GitHub Actions runner for up
to two hours polling the kernel. This pushes the same kernel the same way
and exits at once; probe_status.py does the checking on a schedule.
Only fixed messages leave here; the API token is never printed.
"""
import os
from pathlib import Path
import subprocess
import tempfile

import auto


def cli_env():
    env = {k: v for k, v in os.environ.items() if v or not k.startswith("KAGGLE_")}
    if env.get("KAGGLE_API_TOKEN"):
        env.pop("KAGGLE_USERNAME", None)
        env.pop("KAGGLE_KEY", None)
    return env


def has_credentials(env):
    return bool(env.get("KAGGLE_API_TOKEN")
                or (env.get("KAGGLE_USERNAME") and env.get("KAGGLE_KEY")))


def push(folder, invoke=subprocess.run):
    """Init and push the probe kernel in `folder`. Returns (kernel, message)."""
    env = cli_env()
    if not has_credentials(env):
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
    kernel = auto.build(folder)
    pushed = cli("push", "-p", str(folder))
    if "successfully" not in pushed.lower():
        return None, auto.refusal(pushed)
    return kernel, f"Kaggle probe pushed as {kernel}; the scheduled watcher reports the result."


def main():
    try:
        with tempfile.TemporaryDirectory() as directory:
            kernel, message = push(Path(directory))
    except auto.Rejected as error:
        kernel, message = None, str(error)
    except Exception:
        kernel, message = None, ("Kaggle FAIL — could not run the CLI or push the kernel, "
                                 "check https://www.kaggle.com/code.")
    Path("summary.txt").write_text(message)
    print(message)
    return 0 if kernel else 1


if __name__ == "__main__":
    raise SystemExit(main())
