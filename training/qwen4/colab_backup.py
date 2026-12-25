"""Colab backup lane for Qwen4 training (issue #717, Part 3, step 7).

Used only when Kaggle has failed two nights in a row (train_watch.py posts
that switch on issue #468). It drives the Colab command line:

- `colab usage` runs before every round; a round that would pass the cap
  of 30 units does not start. Units are read from the usage output's own
  numbers; if they cannot be read, the round does not start.
- GPUs are tried in the owner's order: G4, then A100 80 GB, then T4.
- The run is `colab run` WITHOUT `--keep`, and `colab stop` runs in a
  `finally`, so the runtime ends with the run either way.
- Nothing is bought: no command here purchases units or a plan.

`--check-login` only asks the CLI for the account's usage, which is the
sign-in test: it prints one line saying whether the Colab command line can
sign in on this machine. On Termux that check has to run on the phone;
from a machine without the CLI or the sign-in it reports NOT CHECKED.
"""
import re
import subprocess

GPUS = ("G4", "A100", "T4")
UNIT_CAP = 30.0
GPU_FLAGS = {"G4": "G4", "A100": "A100", "T4": "T4"}


def parse_usage(text):
    """Units used so far, from `colab usage` output, or None if unreadable."""
    match = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*(?:compute\s*)?units?\s+used", text, re.I)
    if match:
        return float(match.group(1))
    match = re.search(r"used[^0-9]{0,20}([0-9]+(?:\.[0-9]+)?)", text, re.I)
    return float(match.group(1)) if match else None


def check_login(invoke=subprocess.run):
    """(ok, message): can the Colab CLI sign in and report usage here?"""
    try:
        result = invoke(["colab", "usage"], timeout=120,
                        capture_output=True, text=True, errors="replace")
    except (OSError, subprocess.SubprocessError):
        return False, ("Colab NOT CHECKED — the `colab` command is not installed here. "
                       "On the phone: install the Colab command line in Termux, sign in "
                       "once in the browser it opens, then rerun with --check-login.")
    output = result.stdout + result.stderr
    if result.returncode == 0 and parse_usage(output) is not None:
        return True, "Colab OK — the command line is signed in and reports usage."
    if re.search(r"sign|log ?in|auth|browser|credential", output, re.I):
        return False, ("Colab NOT CHECKED — the command line is installed but not signed in. "
                       "Sign in once on the phone (the CLI opens a browser), then rerun "
                       "with --check-login.")
    return False, "Colab NOT CHECKED — `colab usage` did not answer with a usage figure."


def run_round(script, invoke=subprocess.run, cap=UNIT_CAP):
    """One training round on the first GPU that accepts it. Returns a message."""
    ok, message = check_login(invoke)
    if not ok:
        return message
    result = invoke(["colab", "usage"], timeout=120,
                    capture_output=True, text=True, errors="replace")
    used = parse_usage(result.stdout + result.stderr)
    if used is None:
        return "Colab FAIL — usage could not be read, so the round did not start."
    if used >= cap:
        return f"Colab FAIL — {used} units already used; the cap is {cap} a round."
    last = ""
    for gpu in GPUS:
        try:
            result = invoke(["colab", "run", "--gpu", GPU_FLAGS[gpu], script],
                            timeout=12 * 3600, capture_output=True, text=True,
                            errors="replace")
            last = (result.stdout + result.stderr).strip()
            if result.returncode == 0:
                return f"Colab PASS — the round finished on {gpu}. Used before: {used} units."
        finally:
            invoke(["colab", "stop"], timeout=300,
                   capture_output=True, text=True, errors="replace")
    return f"Colab FAIL — no GPU in G4, A100, T4 took the round. Last answer: {last[:200]}"


def main(argv=None):
    import sys
    args = list(sys.argv[1:] if argv is None else argv)
    if "--check-login" in args:
        _ok, message = check_login()
        print(message)
        return 0
    script = next((a for a in args if not a.startswith("--")), "train_kernel.py")
    print(run_round(script))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
