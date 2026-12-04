#!/usr/bin/env python3
"""Runs a local GGUF model on the phone: speed, battery, and paper sorting.

Plain Python 3, standard library only. It talks to llama.cpp's llama-server
over the loopback address, so the model is loaded once for the whole run.
"""

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import date, datetime
from pathlib import Path


LABELS = (
    "context-and-memory",
    "agents-and-tools",
    "retrieval-rag",
    "evaluation",
    "efficiency",
    "other",
)

MODELS = {
    "night": {
        "file": "Qwen3-4B-Q4_K_M.gguf",
        "name": "Qwen3 4B Q4_K_M (night)",
    },
    "day": {
        "file": "qwen2.5-1.5b-instruct-q4_k_m.gguf",
        "name": "Qwen2.5 1.5B Q4_K_M (day)",
    },
}

MODEL_DIR = Path.home() / "llm-models"
RESULTS_DIR = Path.home() / "llm-bench"
FIXTURES_PATH = Path(__file__).resolve().parent / "fixtures" / "abstracts.json"
REPO = "someonee12345678-hue/Opencode-"

SPEED_MESSAGES = [
    {
        "role": "user",
        "content": "Explain in two sentences why sorting papers at night is useful.",
    }
]

SORT_SYSTEM = (
    "You sort papers into one label. You answer with one JSON object and nothing else."
)

SYSFS_CAPACITY = "/sys/class/power_supply/battery/capacity"
SYSFS_STATUS = "/sys/class/power_supply/battery/status"
SYSFS_TEMP = "/sys/class/power_supply/battery/temp"


class BenchError(RuntimeError):
    pass


def run_tool(command, timeout=20):
    try:
        finished = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if finished.returncode != 0:
        return None
    return finished.stdout


def read_text(path):
    try:
        return Path(path).read_text()
    except OSError:
        return None


def termux_wifi_report():
    if not shutil.which("termux-wifi-connectioninfo"):
        return None
    return run_tool(["termux-wifi-connectioninfo"])


def ip_route_report():
    if not shutil.which("ip"):
        return None
    return run_tool(["ip", "route", "show", "default"])


def wlan_report():
    if not shutil.which("ip"):
        return None
    return run_tool(["ip", "addr", "show", "wlan0"])


def detect_network(supplicant_text, route_text, wlan_text):
    if supplicant_text:
        try:
            report = json.loads(supplicant_text)
        except (ValueError, TypeError):
            report = None
        if isinstance(report, dict):
            state = report.get("supplicant_state")
            if not isinstance(state, str):
                info = report.get("supplicant_info")
                info = info if isinstance(info, dict) else {}
                wifi_info = info.get("wifi_info")
                wifi_info = wifi_info if isinstance(wifi_info, dict) else {}
                state = wifi_info.get("supplicant_state")
            if state == "COMPLETED":
                return "wifi"
            if state in ("DISCONNECTED", "SCANNING", "INTERNET_DISABLED"):
                return "mobile"
    if route_text and "default" in route_text:
        if "dev wlan0" in route_text:
            return "wifi"
        if re.search(r"dev (rmnet|ccmni|pdp|wwan)[0-9_]", route_text):
            return "mobile"
        return "unknown"
    if wlan_text and "inet " in wlan_text:
        return "wifi"
    return "unknown"


def network_type():
    return detect_network(termux_wifi_report(), ip_route_report(), wlan_report())


def parse_battery_status(text):
    state = {
        "percent": None,
        "charging": None,
        "temperature_c": None,
        "source": "unknown",
    }
    if not text:
        return state
    try:
        report = json.loads(text)
    except (ValueError, TypeError):
        return state
    battery = report.get("battery") if isinstance(report, dict) else None
    if not isinstance(battery, dict):
        return state
    percent = battery.get("percentage")
    if isinstance(percent, (int, float)) and not isinstance(percent, bool):
        state["percent"] = int(percent)
    status = str(battery.get("status", "")).strip().lower()
    if status in ("charging", "full"):
        state["charging"] = True
    elif status in ("discharging", "not-charging"):
        state["charging"] = False
    elif isinstance(battery.get("plugged"), bool):
        state["charging"] = battery["plugged"]
    temperature = battery.get("temperature")
    if isinstance(temperature, (int, float)) and not isinstance(temperature, bool):
        state["temperature_c"] = float(temperature)
    state["source"] = "termux-battery-status"
    return state


def parse_sysfs_battery(capacity_text, status_text, temp_text):
    state = {
        "percent": None,
        "charging": None,
        "temperature_c": None,
        "source": "unknown",
    }
    if capacity_text:
        digits = re.search(r"\d+", capacity_text)
        if digits:
            state["percent"] = int(digits.group(0))
    if status_text:
        status = status_text.strip().lower()
        if status in ("charging", "full"):
            state["charging"] = True
        elif status in ("discharging", "not charging"):
            state["charging"] = False
    if temp_text:
        digits = re.search(r"-?\d+", temp_text)
        if digits:
            state["temperature_c"] = int(digits.group(0)) / 10.0
    if any(state[key] is not None for key in ("percent", "charging", "temperature_c")):
        state["source"] = "sysfs"
    return state


def battery_state():
    if shutil.which("termux-battery-status"):
        text = run_tool(["termux-battery-status"])
        if text:
            state = parse_battery_status(text)
            if state["source"] != "unknown":
                return state
    state = parse_sysfs_battery(
        read_text(SYSFS_CAPACITY),
        read_text(SYSFS_STATUS),
        read_text(SYSFS_TEMP),
    )
    if state["source"] == "unknown":
        return {
            "percent": None,
            "charging": None,
            "temperature_c": None,
            "source": "unknown",
        }
    return state


def night_refusal(battery, network):
    reasons = []
    if battery.get("charging") is not True:
        percent = battery.get("percent")
        if percent is None:
            reasons.append("the phone is not charging (the battery state is unknown)")
        else:
            reasons.append(f"the phone is not charging ({percent}%)")
    if network != "wifi":
        if network == "mobile":
            reasons.append("the phone is on mobile data, not on Wi-Fi")
        else:
            reasons.append("the phone is not on Wi-Fi (the network type is unknown)")
    if not reasons:
        return None
    return "Night mode needs the phone plugged in and on Wi-Fi: " + "; ".join(reasons)


def extract_label(text):
    if not text:
        return (None, False)
    cleaned = text.strip()
    cleaned = re.sub(r"^```[a-zA-Z0-9]*\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end < start:
        return (None, False)
    try:
        answer = json.loads(cleaned[start : end + 1])
    except ValueError:
        return (None, False)
    if not isinstance(answer, dict):
        return (None, False)
    label = answer.get("label")
    if isinstance(label, str) and label in LABELS:
        return (label, True)
    return (None, True)


def sort_messages(abstract):
    return [
        {"role": "system", "content": SORT_SYSTEM},
        {
            "role": "user",
            "content": (
                "/no_think\n"
                f"Labels: {', '.join(LABELS)}\n"
                f"Abstract: {abstract}\n"
                'Answer with JSON only: {"label": "<one of the labels above>"}'
            ),
        },
    ]


def find_server(explicit):
    if explicit:
        path = Path(explicit)
        return str(path) if path.exists() else None
    return shutil.which("llama-server")


def start_server(binary, model_path, port, ctx_size, gpu, log_path):
    command = [
        binary,
        "-m",
        str(model_path),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "-c",
        str(ctx_size),
        "-np",
        "1",
        "-ngl",
        "all" if gpu else "0",
    ]
    log_file = open(log_path, "w")
    process = subprocess.Popen(
        command,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
    )
    deadline = time.time() + 300
    while time.time() < deadline:
        if process.poll() is not None:
            log_file.close()
            raise BenchError(f"llama-server stopped before it was ready. Log: {log_path}")
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/health", timeout=5
            ) as response:
                if response.status == 200:
                    return process, log_file
        except (urllib.error.URLError, OSError):
            time.sleep(1)
    stop_server(process, log_file)
    raise BenchError("llama-server did not become ready in time.")


def stop_server(process, log_file):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=20)
    try:
        log_file.close()
    except OSError:
        pass


def chat(base_url, messages, max_tokens=64, temperature=0.0, timeout=900):
    body = {
        "model": "local",
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "chat_template_kwargs": {"enable_thinking": False},
        "reasoning_format": "none",
    }
    request = urllib.request.Request(
        base_url + "/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise BenchError(f"llama-server returned an error: {error.code}") from error
    except (urllib.error.URLError, OSError) as error:
        raise BenchError(f"could not reach llama-server: {error}") from error


def answer_of(response):
    choices = response.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    return message.get("content") or ""


def timings_of(response, elapsed):
    timings = response.get("timings") or {}
    usage = response.get("usage") or {}
    prompt_tokens = timings.get("prompt_n", usage.get("prompt_tokens"))
    generated_tokens = timings.get("predicted_n", usage.get("completion_tokens"))
    prompt_speed = timings.get("prompt_per_second")
    generated_speed = timings.get("predicted_per_second")
    if prompt_speed is None and prompt_tokens and elapsed:
        prompt_speed = prompt_tokens / elapsed
    if generated_speed is None and generated_tokens and elapsed:
        generated_speed = generated_tokens / elapsed
    return {
        "prompt_tokens": prompt_tokens,
        "prompt_per_second": prompt_speed,
        "generated_tokens": generated_tokens,
        "generated_per_second": generated_speed,
    }


def speed_line(label, tokens, per_second):
    if per_second is None:
        return f"{label:<16}: unknown"
    if tokens is None:
        return f"{label:<16}: {per_second:.1f} tokens/s"
    return f"{label:<16}: {per_second:.1f} tokens/s ({tokens} tokens)"


def battery_line(state, network):
    percent = state.get("percent")
    charging = state.get("charging")
    temperature = state.get("temperature_c")
    if percent is None:
        percent_text = "unknown"
    else:
        percent_text = f"{percent}%"
    if charging is True:
        charging_text = "charging"
    elif charging is False:
        charging_text = "not charging"
    else:
        charging_text = "charging unknown"
    if temperature is None:
        temperature_text = "temp unknown"
    else:
        temperature_text = f"{temperature:.1f}C"
    return f"{percent_text} {charging_text} {temperature_text} network={network}"


def post_table(issue, table):
    if not shutil.which("gh"):
        print("gh is not installed, so the table was not posted.", file=sys.stderr)
        return False
    handle = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False)
    try:
        handle.write(table + "\n")
        handle.close()
        command = (
            f"gh issue comment {issue} --repo {REPO} --body-file {shlex.quote(handle.name)}"
        )
        finished = subprocess.run(
            shlex.split(command),
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
    finally:
        try:
            os.unlink(handle.name)
        except OSError:
            pass
    if finished.returncode != 0:
        print("gh could not post the table to the issue.", file=sys.stderr)
        return False
    return True


def load_items(limit):
    items = json.loads(FIXTURES_PATH.read_text())
    if limit and limit > 0:
        items = items[:limit]
    return items


def run_bench(args):
    mode = args.mode
    model = MODELS[mode]
    started_wall = time.time()
    started_at = datetime.now().isoformat(timespec="seconds")

    before = battery_state()
    network = network_type()

    if mode == "night" and not args.force:
        reason = night_refusal(before, network)
        if reason:
            print(reason, file=sys.stderr)
            print(
                "Plug the phone in, join Wi-Fi, or pass --force to run anyway.",
                file=sys.stderr,
            )
            return 2

    model_path = Path(args.model) if args.model else MODEL_DIR / model["file"]
    if not model_path.exists():
        print(f"The model file is not there: {model_path}", file=sys.stderr)
        print("Run phone/llm/install.sh first, on Wi-Fi.", file=sys.stderr)
        return 1

    binary = find_server(args.server_bin)
    if binary is None:
        print("llama-server is not installed.", file=sys.stderr)
        print("In Termux run: pkg install -y llama-cpp", file=sys.stderr)
        return 1

    wake_locked = False
    if shutil.which("termux-wake-lock"):
        run_tool(["termux-wake-lock"])
        wake_locked = True

    work_dir = tempfile.mkdtemp(prefix="llm-bench-")
    log_path = os.path.join(work_dir, "llama-server.log")
    base_url = f"http://127.0.0.1:{args.port}"
    speed = {}
    items = []
    correct = 0
    invalid_json = 0

    process = None
    log_file = None
    try:
        process, log_file = start_server(
            binary, model_path, args.port, args.ctx_size, args.gpu, log_path
        )

        speed_started = time.time()
        speed_response = chat(base_url, SPEED_MESSAGES)
        speed = timings_of(speed_response, time.time() - speed_started)

        for item in load_items(args.limit):
            item_started = time.time()
            response = chat(base_url, sort_messages(item["abstract"]))
            label, valid_json = extract_label(answer_of(response))
            if not valid_json:
                invalid_json += 1
            if label == item["expected"]:
                correct += 1
            items.append(
                {
                    "id": item.get("id"),
                    "expected": item["expected"],
                    "answer": label,
                    "valid_json": valid_json,
                    "seconds": round(time.time() - item_started, 2),
                }
            )
    except BenchError as error:
        print(str(error), file=sys.stderr)
        return 1
    finally:
        if process is not None:
            stop_server(process, log_file)
        if wake_locked and shutil.which("termux-wake-unlock"):
            run_tool(["termux-wake-unlock"])

    after = battery_state()
    wall_seconds = round(time.time() - started_wall, 2)
    total = len(items)
    accuracy = (correct / total) if total else 0.0

    results = {
        "mode": mode,
        "date": date.today().isoformat(),
        "started": started_at,
        "model": {"file": model["file"], "name": model["name"]},
        "forced": bool(args.force),
        "network": network,
        "battery_before": before,
        "battery_after": after,
        "speed": speed,
        "sorting": {
            "total": total,
            "correct": correct,
            "accuracy": round(accuracy, 4),
            "invalid_json": invalid_json,
            "items": items,
        },
        "wall_seconds": wall_seconds,
    }

    results_dir = Path(args.results_dir) if args.results_dir else RESULTS_DIR
    results_dir.mkdir(parents=True, exist_ok=True)
    results_path = results_dir / f"results-{mode}-{date.today().isoformat()}.json"
    results_path.write_text(json.dumps(results, indent=2) + "\n")

    table = build_table(mode, model, before, after, network, speed, correct, total, invalid_json, wall_seconds)
    print(table)
    print(f"Results are in {results_path}")

    if args.post:
        if post_table(args.post, table):
            print(f"Posted the table to issue {args.post}.")
        else:
            return 1
    return 0


def build_table(
    mode,
    model,
    before,
    after,
    network,
    speed,
    correct,
    total,
    invalid_json,
    wall_seconds,
):
    accuracy = (correct / total * 100.0) if total else 0.0
    lines = [
        f"phone LLM bench - {mode}",
        f"{'date':<16}: {date.today().isoformat()}",
        f"{'model':<16}: {model['file']}",
        f"{'battery before':<16}: {battery_line(before, network)}",
        f"{'battery after':<16}: {battery_line(after, network)}",
        speed_line("prompt speed", speed.get("prompt_tokens"), speed.get("prompt_per_second")),
        speed_line(
            "generation speed",
            speed.get("generated_tokens"),
            speed.get("generated_per_second"),
        ),
        f"{'sorting':<16}: {correct}/{total} correct ({accuracy:.1f}%), "
        f"{invalid_json} answers were not valid JSON",
        f"{'wall time':<16}: {wall_seconds:.1f} s",
    ]
    return "\n".join(lines)


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Test a local GGUF model on the phone: speed, battery and sorting."
    )
    parser.add_argument("--mode", choices=("night", "day"), required=True)
    parser.add_argument("--post", type=int, default=None, metavar="ISSUE")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--limit", type=int, default=0, metavar="COUNT")
    parser.add_argument("--model", default=None)
    parser.add_argument("--server-bin", default=None)
    parser.add_argument("--port", type=int, default=8099)
    parser.add_argument("--ctx-size", type=int, default=4096)
    parser.add_argument("--gpu", action="store_true")
    parser.add_argument("--results-dir", default=None)
    return parser.parse_args(argv)


def main(argv=None):
    return run_bench(parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
