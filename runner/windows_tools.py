"""Run one public check per disposable Windows VM. Never forward tool output."""
import csv
import ctypes
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

MANIFEST = Path("research/runs/WINDOWS_LIST_2026-12.csv")
HEADER = "repo,installed,ran,result,minutes,windows_ok,note".split(",")
MODEL = "ollama/qwen4"


def manifest():
    with MANIFEST.open(encoding="utf8") as f:
        return list(csv.DictReader(f)) + [{"repo": MODEL}]


def get(url, data=None):
    request = Request(url, None if data is None else json.dumps(data).encode(),
                      {"Content-Type": "application/json"})
    with urlopen(request, timeout=240) as response:
        return json.load(response)


def download(url, name):
    with urlopen(url, timeout=180) as response, open(name, "wb") as f:
        shutil.copyfileobj(response, f)


def unpack(name):
    subprocess.run(["tar.exe", "-xf", name], check=True)


def model():
    download("https://github.com/ollama/ollama/releases/latest/download/ollama-windows-amd64.zip",
             "ollama.zip")
    unpack("ollama.zip")
    server = subprocess.Popen([".\\ollama.exe", "serve"], env=dict(os.environ, OLLAMA_NO_CLOUD="1"))
    try:
        local = "http://localhost:11434"
        for _ in range(60):
            try:
                get(local + "/api/version")
                break
            except OSError:
                time.sleep(1)
        else:
            raise RuntimeError()
        Path("installed").touch()
        registry = "https://registry.ollama.ai/v2/library/qwen4/"
        try:
            tags = get(registry + "tags/list")["tags"]
        except HTTPError as error:
            if error.code != 404:
                raise
            # Some registries publish manifests without a tags/list endpoint.
            try:
                with urlopen("https://ollama.com/library/qwen4/tags", timeout=30) as page:
                    tags = sorted(set(re.findall(r'/library/qwen4:([\w.-]+)', page.read().decode())))
                if not tags:
                    raise ValueError("unrecognized catalog")
            except HTTPError as catalog_error:
                if catalog_error.code != 404:
                    raise
                tags = []
        available = ctypes.c_ulonglong()
        if not ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(available)):
            raise RuntimeError()
        limit = min(available.value * 1024, shutil.disk_usage(".").free) - 3 * 1024**3
        candidates = []
        for tag in tags or []:
            if "cloud" in tag or not re.fullmatch(r"[\w.-]+", tag):
                continue
            layers = get(registry + "manifests/" + tag)["layers"]
            size = sum(layer["size"] for layer in layers)
            if any(layer["mediaType"] == "application/vnd.ollama.image.model"
                   for layer in layers) and 0 < size <= limit:
                candidates.append((size, tag))
        if not candidates:
            return 3 if tags else 4
        name = "qwen4:" + min(candidates)[1]
        get(local + "/api/pull", {"model": name, "stream": False})
        Path("started").touch()
        result = get(local + "/v1/chat/completions", {
            "model": name, "messages": [{"role": "user", "content": "Reply with OK."}],
            "max_tokens": 128, "temperature": 0,
        })
        return 0 if result["choices"][0]["message"]["content"].strip() else 1
    finally:
        server.terminate()


def release(repo, ref, run):
    tag, asset = ref.split(" / ")
    base = "https://github.com/" + repo + "/releases/download/"
    if asset.endswith((".tgz", ".whl")):
        download(base + tag + "/" + asset, asset)
        return None
    endpoint = "latest" if tag == "latest" else "tags/" + tag
    assets = get(f"https://api.github.com/repos/{repo}/releases/{endpoint}")["assets"]
    for item in assets:
        name = item["name"].lower()
        if (not re.search(r"windows|\bwin64|[-_]win[-_]", name)
                or re.search("arm|setup|installer|386", name)
                or not name.endswith((".zip", ".exe", ".tar.gz", ".tar.xz"))):
            continue
        download(item["browser_download_url"], name)
        if not name.endswith(".exe"):
            unpack(name)
        stem = Path(run.split()[0]).name.split("-linux")[0]
        for exe in Path(".").rglob("*.exe"):
            if exe.stem.lower().startswith(stem.lower()):
                shutil.copyfile(exe, "probe.exe")
                return "true", "./probe.exe --help"
    raise FileNotFoundError()


def check(row):
    repo = row["repo"]
    if repo == MODEL:
        return model()
    ref, _, subdir = row["ref"].partition(". In ")
    install, run = row["install"], row["run"]
    if " / " in ref:
        install, run = release(repo, ref, run) or (install, run)
    elif ref != "pypi":
        rev = ref.split(" at ")[-1]
        if re.fullmatch("[0-9a-f]{12}", rev):
            rev = get(f"https://api.github.com/repos/{repo}/commits/{rev}")["sha"]
        elif rev.startswith(("heads/", "tags/")):
            rev = "refs/" + rev
        download(f"https://codeload.github.com/{repo}/tar.gz/{rev}", "source.tar.gz")
        subprocess.run(["tar.exe", "-xf", "source.tar.gz", "--strip-components=1"], check=True)
    root = Path.cwd()
    os.chdir(subdir or ".")
    install = (install.replace("/usr/bin/python3.13", "3.13")
               .replace("/tmp/venv/bin/", ".venv/Scripts/").replace("/tmp/venv", ".venv")
               .replace("/runtime/usr/lib/x86_64-linux-gnu/libswipl.so",
                        "'C:/Program Files/swipl/bin/libswipl.dll'"))
    setup = []
    if "uv " in install:
        setup.append("python -m pip install uv")
        if install.startswith("uv tool"):
            setup.append('export UV_TOOL_BIN_DIR="$PWD/bin" PATH="$PWD/bin:$PATH"')
    for package in ("bun", "pnpm"):
        if package + " " in install:
            setup.append("npm install -g " + package)
    if "swipl" in install:
        setup += ["choco install swi-prolog -y", 'export PATH="/c/Program Files/swipl/bin:$PATH"']
    # Keep activation and directory changes in the same Git Bash session.
    script = " && ".join(setup + [install, f"touch '{root.as_posix()}/installed'"]) + " || exit 1\n"
    script += f"touch '{root.as_posix()}/started'\n" + run
    bash = Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe"
    return int(subprocess.call([bash, "-c", script]) != 0)


def probe(row):
    if row.get("skip") == "Linux-only":
        return ["no", "no", "skipped: Linux-only", "0", "not tried", "Linux-only"]
    start = time.monotonic()
    work = Path(tempfile.mkdtemp())
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GITHUB_", "ACTIONS_", "RUNNER_", "INPUT_", "CI_"))
           and not re.search("KEY|TOKEN|SECRET|AUTH|PASSWORD", k)}
    with subprocess.Popen([sys.executable, "-I", __file__, "worker", json.dumps(row)],
                          cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL) as proc:
        try:
            code = proc.wait(timeout=600)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            proc.kill()
            code = -1
    installed = (work / "installed").exists()
    started = (work / "started").exists()
    result = {0: "pass", -1: "timeout", 3: "skipped", 4: "skipped"}.get(code, "fail")
    note = {3: "No local Qwen4 build fits", 4: "No Qwen4 tags listed"}.get(code)
    if not note:
        phase = "check" if started else "model discovery or pull" if installed else "setup"
        note = phase + " " + row.get("commands", "Qwen4")
    ran = "no"
    if started:
        cmd = row.get("run", "")
        ran = ("chat" if row["repo"] == MODEL else "--help" if "--help" in cmd
               else "tests" if "test" in cmd else "example")
    return ["yes" if installed else "no", ran, result, f"{(time.monotonic()-start)/60:.2f}",
            "yes" if code == 0 else "not tried" if result == "skipped" else "no", note]


def main():
    mode = sys.argv[1]
    if mode == "worker":
        sys.exit(check(json.loads(sys.argv[2])))
    rows = manifest()
    if mode == "plan":
        print("indices=" + json.dumps(list(range(len(rows)))))
    elif mode == "run":
        index = int(sys.argv[2])
        row = rows[index]
        with open(f"row-{index}.csv", "w", newline="") as out:
            csv.writer(out).writerow([row["repo"], *probe(row)])
    elif mode == "combine":
        with open("windows-results.csv", "w", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(HEADER)
            for index, row in enumerate(rows):
                path = Path("parts") / f"row-{index}.csv"
                try:
                    with path.open() as f:
                        fields, = csv.reader(f)
                    if len(fields) != 7 or fields[0] != row["repo"]:
                        raise ValueError()
                except (OSError, ValueError, csv.Error):
                    fields = [row["repo"], "unknown", "unknown", "missing", "", "not tried", "runner error"]
                writer.writerow(fields)


if __name__ == "__main__":
    main()
