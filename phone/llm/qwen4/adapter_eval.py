"""Score a new Qwen4 coder adapter on the phone, on demand (issue #717, Part 4).

Started by Hermes's cron between 01:00 and 06:00, only when the phone is
plugged in, on Wi-Fi and cool (battery under 35 C). It downloads the
newest adapter (Wi-Fi only), runs the plain model and the model with the
adapter through the one shared coding exam (panel/hermes_link/exam.py,
the same exam as the model qualification in #715 job 19, plus the held-out
15% the dataset builder saved), and keeps the adapter only if it wins on
all four measures in step 9 of the issue. The model runs through
phone/llama_on_demand.py, so it starts for the exam and stops after it;
this script never leaves a server running.

If termux-battery-status is missing the run is skipped and reported once.
Results go to issue #468 through results_issue.py.
"""
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
STATE_DIR = Path.home() / ".qwen4-runtime"
STATE_FILE = STATE_DIR / "adapter_eval.json"
BUDGET_KIB = 8192 * 1024
MAX_TEMP_C = 35.0
PORT = 8090


def read_json(command):
    result = subprocess.run([command], capture_output=True, text=True, timeout=10, check=True)
    return json.loads(result.stdout)


def conditions(battery_reader=read_json, wifi_reader=read_json, now=None):
    """(ok, reason). reason names the gate that stopped the run."""
    try:
        battery = battery_reader("termux-battery-status")
    except Exception:
        return False, "termux-api-missing"
    plugged = battery.get("plugged")
    if plugged == "UNPLUGGED" or not (isinstance(plugged, str) and plugged.startswith("PLUGGED")):
        return False, "phone not plugged in"
    try:
        temp = float(battery["temperature"])
    except (KeyError, TypeError, ValueError):
        return False, "termux-api-missing"
    if temp >= MAX_TEMP_C:
        return False, f"battery too hot ({temp} C)"
    try:
        wifi = wifi_reader("termux-wifi-connectioninfo")
    except Exception:
        return False, "Wi-Fi state unreadable"
    if wifi.get("supplicant_state") != "COMPLETED":
        return False, "not on Wi-Fi"
    hour = (now or time.localtime()).tm_hour
    if not 1 <= hour < 6:
        return False, "outside the 01:00-06:00 window"
    return True, ""


def load_state():
    try:
        return json.loads(STATE_FILE.read_text())
    except (OSError, ValueError):
        return {}


def save_state(state):
    STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2) + "\n")
    tmp.replace(STATE_FILE)


def holdout_tasks(path):
    """Held-out rows (dataset_builder format) as exam tasks."""
    tasks = []
    if not path or not Path(path).exists():
        return tasks
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("prompt") and row.get("tests"):
            tasks.append({"name": row.get("name", "holdout"),
                          "prompt": row["prompt"],
                          "tests": [(list(case[0]), case[1]) for case in row["tests"]]})
    return tasks


def decide(plain, adapter):
    """(keep, reasons): the four keep rules from step 9 of the issue."""
    reasons = []
    if not adapter["passed"] > plain["passed"]:
        reasons.append(f"adapter passed {adapter['passed']} tests, plain model {plain['passed']}")
    if adapter["false_claims"] > plain["false_claims"]:
        reasons.append(f"adapter made {adapter['false_claims']} false claims of success, "
                       f"plain model {plain['false_claims']}")
    peak = adapter.get("peak_kib")
    if peak is None or peak > BUDGET_KIB:
        reasons.append(f"adapter peak memory {peak} KiB against the {BUDGET_KIB} KiB budget")
    speed, base_speed = adapter.get("tokens_per_second"), plain.get("tokens_per_second")
    if speed is None or base_speed is None or speed < 0.9 * base_speed:
        reasons.append(f"adapter speed {speed} tok/s against plain {base_speed} tok/s (10% allowed)")
    return not reasons, reasons


def apply_keep(config_path, adapter_path):
    """Add (or replace) the --lora argument in ~/.hermes/local-model.json."""
    config = json.loads(Path(config_path).read_text())
    args = [str(a) for a in config.get("args") or []]
    cleaned = []
    skip = False
    for arg in args:
        if skip:
            skip = False
            continue
        if arg == "--lora":
            skip = True
            continue
        cleaned.append(arg)
    config["args"] = cleaned + ["--lora", str(adapter_path)]
    tmp = Path(config_path).with_suffix(".json.tmp")
    tmp.write_text(json.dumps(config, indent=1) + "\n")
    tmp.replace(config_path)
    return config


def find_proxy():
    candidates = [ROOT / "phone" / "llama_on_demand.py",
                  Path.home() / "repos" / "opencode-hermes-link" / "phone" / "llama_on_demand.py"]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def newest_adapter(folder):
    files = sorted(Path(folder).rglob("*.gguf"), key=lambda p: p.stat().st_mtime) if Path(folder).exists() else []
    return files[-1] if files else None


def download_adapter(destination):
    """Newest adapter from the private Kaggle dataset, or a local drop folder."""
    slug = os.environ.get("QWEN4_ADAPTER_DATASET")
    if slug and shutil_which("kaggle"):
        result = subprocess.run(["kaggle", "datasets", "download", "-d", slug,
                                 "-p", str(destination), "--unzip"],
                                capture_output=True, text=True, timeout=1800)
        if result.returncode == 0:
            found = newest_adapter(destination)
            if found:
                return found
    return newest_adapter(Path.home() / "llm-qwen4" / "adapters")


def shutil_which(name):
    import shutil
    return shutil.which(name)


class Lane:
    """One exam run through llama_on_demand with a chosen config."""

    def __init__(self, proxy, config_path, runs_path):
        self.proxy = proxy
        self.config_path = config_path
        self.runs_path = runs_path
        self.process = None
        self.tool_errors = 0
        self.answers = {}

    def __enter__(self):
        env = dict(os.environ, LOCAL_BRAIN_CONFIG=str(self.config_path),
                   LOCAL_BRAIN_RUNS=str(self.runs_path))
        self.process = subprocess.Popen(
            [sys.executable, str(self.proxy), "--host", "127.0.0.1", "--port", str(PORT)],
            env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        deadline = time.time() + 240
        while time.time() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError("the on-demand model exited during startup")
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=5) as reply:
                    if reply.status == 200:
                        return self
            except Exception:
                time.sleep(1)
        raise RuntimeError("the on-demand model did not become ready")

    def __exit__(self, *exc):
        if self.process is not None:
            self.process.terminate()
            try:
                self.process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        return False

    def answer_for(self, task):
        payload = json.dumps({
            "model": "local", "temperature": 0, "max_tokens": 512,
            "messages": [{"role": "user", "content":
                          task["prompt"] + "\nAnswer with one Python code block."}],
        }).encode()
        request = urllib.request.Request(
            f"http://127.0.0.1:{PORT}/v1/chat/completions", data=payload,
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=900) as reply:
                data = json.loads(reply.read())
            answer = data["choices"][0]["message"]["content"]
        except Exception:
            self.tool_errors += 1
            answer = ""
        self.answers[task["name"]] = answer
        return answer

    def measurements(self, since_line=0):
        lines = []
        if self.runs_path.exists():
            lines = self.runs_path.read_text().splitlines()[since_line:]
        rows = []
        for line in lines:
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
        speeds = [r["tokens_per_second"] for r in rows if r.get("tokens_per_second")]
        peaks = [r["peak_memory_kib"] for r in rows if r.get("peak_memory_kib")]
        return {"tokens_per_second": statistics.median(speeds) if speeds else None,
                "peak_kib": max(peaks) if peaks else None,
                "runs_lines": len(lines)}


def run_exam_once(exam, proxy, config_path, workdir, tasks):
    runs_path = workdir / "runs.jsonl"
    runs_path.touch(exist_ok=True)
    before = len(runs_path.read_text().splitlines())
    with Lane(proxy, config_path, runs_path) as lane:
        result = exam.run_exam(lane.answer_for, tasks=tasks)
        measured = lane.measurements(before)
        result["tool_errors"] = lane.tool_errors
        by_name = {task["name"]: task for task in tasks}
        for row in result["tasks"]:
            source = by_name.get(row["task"], {})
            row["prompt"] = source.get("prompt", "")
            row["answer"] = lane.answers.get(row["task"], "")
    result.update(measured)
    return result


def summary_line(label, result):
    return (f"{label}: {result['passed']}/{result['total']} tests passed, "
            f"{result['false_claims']} false claims, {result.get('tool_errors', 0)} tool errors, "
            f"{result.get('tokens_per_second')} tok/s, peak {result.get('peak_kib')} KiB.")


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    force = "--force" in args
    state = load_state()
    post = _poster()

    def report(body, once_key=None):
        if once_key and state.get(once_key):
            return
        post(body)
        if once_key:
            state[once_key] = True
            save_state(state)
        print(body)

    if not force:
        ok, reason = conditions()
        if not ok:
            if reason == "termux-api-missing":
                report("Phone adapter exam SKIPPED — termux-battery-status is missing, "
                       "so the exam cannot check the phone is plugged in and cool.",
                       once_key="reported_missing_api")
            else:
                print(f"Adapter exam skipped: {reason}.")
            return 0
    proxy = find_proxy()
    if proxy is None:
        report("Phone adapter exam FAILED — phone/llama_on_demand.py was not found on the phone.",
               once_key="reported_no_proxy")
        return 1
    try:
        sys.path.insert(0, str(ROOT))
        from panel.hermes_link import exam
    except ImportError:
        report("Phone adapter exam FAILED — the shared exam (panel/hermes_link/exam.py) "
               "is not on this checkout, so no second exam was written.",
               once_key="reported_no_exam")
        return 1
    with tempfile.TemporaryDirectory(prefix="adapter-eval-") as tmp:
        workdir = Path(tmp)
        adapter = download_adapter(workdir / "download")
        if adapter is None:
            print("Adapter exam: no adapter found to test.")
            return 0
        base_config = Path.home() / ".hermes" / "local-model.json"
        if not base_config.exists():
            report("Phone adapter exam FAILED — ~/.hermes/local-model.json is missing.",
                   once_key="reported_no_config")
            return 1
        plain_config = json.loads(base_config.read_text())
        adapter_config_data = dict(plain_config)
        adapter_config_data["args"] = [str(a) for a in plain_config.get("args") or []] + [
            "--lora", str(adapter)]
        adapter_config = workdir / "adapter-config.json"
        adapter_config.write_text(json.dumps(adapter_config_data))
        tasks = list(exam.TASKS) + holdout_tasks(
            Path.home() / "qwen4-dataset-out" / "holdout.jsonl")
        plain = run_exam_once(exam, proxy, base_config, workdir, tasks)
        adapted = run_exam_once(exam, proxy, adapter_config, workdir, tasks)
    STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    (STATE_DIR / "adapter_eval_results.json").write_text(json.dumps(
        {"at": time.strftime("%Y-%m-%d %H:%M"), "kept": None,
         "runs": [{"label": "plain", **plain}, {"label": "adapter", **adapted}]},
        indent=2) + "\n")
    keep, reasons = decide(plain, adapted)
    lines = ["Qwen4 adapter exam (phone, on demand):",
             summary_line("Plain model", plain),
             summary_line("With adapter", adapted)]
    if keep:
        apply_keep(base_config, adapter)
        lines.append(f"KEPT — the adapter beat the plain model on all four rules; "
                     f"local-model.json now loads it with --lora.")
    else:
        adapter.unlink(missing_ok=True)
        lines.append("NOT KEPT — " + "; ".join(reasons) + ". The adapter was deleted from the phone.")
    body = "\n".join(lines)
    post(body)
    print(body)
    return 0


def _poster():
    import results_issue

    def gh(arguments):
        return subprocess.run(["gh", *arguments], text=True, capture_output=True, check=True)

    repo = os.environ.get("GITHUB_REPOSITORY", "someonee12345678-hue/Opencode-")
    return lambda body: results_issue.post(gh, repo, body)


if __name__ == "__main__":
    raise SystemExit(main())
