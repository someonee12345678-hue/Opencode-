"""One pinned public probe per disposable Linux VM. Discard all tool output."""
import csv
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

MANIFEST = Path("research/runs/LINUX_LIST_2026-12.csv")
HEADER = "repo,installed,ran,result,minutes,linux_ok,note".split(",")
SERVICES = {"danmcne/Common-Knowledge-KB": "postgres",
            "neo4j/neo4j-graphrag-python": "neo4j"}


def manifest():
    with MANIFEST.open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        if (not re.fullmatch(r"[\w.-]+/[\w.-]+", row["repo"], re.ASCII)
                or not re.fullmatch("[a-f0-9]{40}", row["ref"])
                or "qwen4" in str(row).lower() or row["skip"]
                or row["commands"] not in ("example", "tests", "help")):
            raise ValueError("Invalid probe")
    if len({r["repo"] for r in rows}) != len(rows):
        raise ValueError("Duplicate probe")
    return rows


def probe(row):
    start = time.monotonic()
    repo = row["repo"]
    home = "/home/probe"
    # A separate unprivileged account cannot read the runner process environment.
    subprocess.run(["sudo", "useradd", "-m", "probe"], check=True)
    subprocess.run(["sudo", "chmod", "751", home], check=True)
    path = os.environ["PATH"]
    if row["run"].startswith("cargo"):
        for folder, target in ((".cargo/bin", "bin"), (".rustup", ".rustup")):
            subprocess.run(["sudo", "cp", "-a", str(Path.home() / folder),
                            home + "/" + target], check=True)
        path = home + "/bin:" + path
        subprocess.run(["sudo", "chown", "-R", "probe:probe", home], check=True)
    if row["run"].startswith("swipl"):
        for args in (["update"], ["install", "-y", "swi-prolog-nox"]):
            subprocess.run(["sudo", "apt-get", *args], check=True, timeout=120)
    env = ["HOME=" + home, "PATH=" + path, "LANG=C.UTF-8", "CI=true"]
    if "gradlew" in row["run"]:
        env.append("JAVA_HOME=" + os.environ["JAVA_HOME_11_X64"])
    setup = f"""set -eo pipefail
umask 077
mkdir source
cd source
curl -fsSL --retry 2 https://codeload.github.com/{repo}/tar.gz/{row['ref']} | tar xz --strip-components=1
python3 -m venv ../venv
. ../venv/bin/activate
{row['install']}
touch ../installed
{row['run']}
"""
    try:
        code = subprocess.call(
            ["sudo", "-u", "probe", "env", "-i", *env, "timeout", "-k", "5", "570",
             "bash", "-c", setup], cwd=home, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=590)
    except subprocess.TimeoutExpired:
        code = 124
    installed = Path(home, "installed").is_file()
    result = {0: "pass", 124: "timeout"}.get(code, "fail")
    return [repo, "yes" if installed else "no", row["commands"] if installed else "no",
            result, f"{(time.monotonic()-start)/60:.2f}", "yes" if code == 0 else "no",
            "check" if installed else "setup"]


def combine(rows):
    with open("linux-results.csv", "w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(HEADER)
        for index, row in enumerate(rows):
            try:
                with (Path("parts") / f"row-{index}.csv").open() as f:
                    fields, = csv.reader(f)
                if len(fields) != len(HEADER) or fields[0] != row["repo"]:
                    raise ValueError()
            except (OSError, ValueError, csv.Error):
                fields = [row["repo"], "unknown", "unknown", "missing", "", "not tried", "runner error"]
            writer.writerow(fields)


if __name__ == "__main__":
    rows = manifest()
    mode = sys.argv[1]
    if mode == "plan":
        print("indices=" + json.dumps([{"index": i, "service": SERVICES.get(r["repo"], "")}
                                       for i, r in enumerate(rows)]))
    elif mode == "run":
        index = int(sys.argv[2])
        with open(f"row-{index}.csv", "w", newline="") as out:
            csv.writer(out).writerow(probe(rows[index]))
    elif mode == "combine":
        combine(rows)
