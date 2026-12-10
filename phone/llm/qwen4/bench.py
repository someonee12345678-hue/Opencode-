"""Run the Snapdragon llama.cpp completion benchmark over a private Unix socket."""

import http.client
import json
import math
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time

BUILD = "b13016"
QUANTS = ("UD-IQ1_S", "UD-IQ2_XXS")
PROMPT_TOKENS = 128
GEN_TOKENS = 64
NPU_ERROR = re.compile(
    r"(?:libcdsprpc|fastrpc|remote_handle|htp|session).*"
    r"(?:failed|error|denied|not found|unable)|"
    r"(?:failed|error|cannot|invalid device|unable).*"
    r"(?:libcdsprpc|fastrpc|remote_handle|htp|session)",
    re.I,
)
WIRELESS = "Next NPU try: the phone's own Wireless debugging with Termux adb to localhost (no PC)."


class LocalHTTP(http.client.HTTPConnection):
    def __init__(self, path, timeout):
        super().__init__("localhost", timeout=timeout)
        self.path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(str(self.path))


def request(connection, path, payload=None):
    connection.request(
        "GET" if payload is None else "POST",
        path,
        body=None if payload is None else json.dumps(payload),
        headers={"Content-Type": "application/json"},
    )
    response = connection.getresponse()
    if response.status != 200:
        response.close()
        raise RuntimeError(f"{path} returned HTTP {response.status}")
    return response


def proc_value(pid, file, key):
    try:
        for line in Path(f"/proc/{pid}/{file}").read_text().splitlines():
            if line.startswith(f"{key}:"):
                return int(line.split()[1])
    except OSError:
        pass
    return None


def parse_result(final, log, rss, first_read, last_read, first_count, exit_status):
    timings = (final or {}).get("timings") or {}
    prompt_count = timings.get("prompt_n")
    gen_count = timings.get("predicted_n")
    prompt_speed = timings.get("prompt_per_second")
    gen_speed = timings.get("predicted_per_second")
    complete = (
        prompt_count == PROMPT_TOKENS and gen_count == GEN_TOKENS
        and all(isinstance(speed, (int, float)) and math.isfinite(speed) and speed > 0
                for speed in (prompt_speed, gen_speed))
    )
    storage = None
    if (complete and first_read is not None and last_read is not None
            and last_read >= first_read and first_count is not None
            and 0 < first_count < gen_count):
        storage = (last_read - first_read) / (gen_count - first_count) / 1_000_000

    lines = log.splitlines()
    arch = [line for line in lines if "Hexagon Arch version" in line]
    lazy = [line for line in lines if "per_layer_token_embd" in line and "lazy read enabled" in line]
    placement = [line.strip() for line in lines if re.search(r"offloaded \d+/\d+ layers", line)]
    errors = [
        line for line in lines
        if NPU_ERROR.search(line) or re.search(r"error|fatal|cannot|failed", line, re.I)
    ]
    return {
        "status": "ok" if complete else "failed",
        "prompt_tokens": prompt_count,
        "generated_tokens": gen_count,
        "prompt_tok_s": prompt_speed if complete else None,
        "generation_tok_s": gen_speed if complete else None,
        "peak_rss_kib": rss,
        "generation_read_mb_per_token": storage,
        "io_first_observed_token": first_count or None,
        "engram_on_storage": True if lazy else None,
        "engram_evidence": lazy,
        "hexagon_arch": arch,
        "layer_offload": placement,
        "npu_access_error": bool(any(NPU_ERROR.search(line) for line in errors)),
        "errors": list(dict.fromkeys(errors)),
        "process_exit": exit_status,
        "draft_tokens": timings.get("draft_n"),
        "draft_tokens_accepted": timings.get("draft_n_accepted"),
    }


def summary(rows, supports_mtp=True):
    def display(value):
        if value is None:
            return "n/a"
        return f"{value:.2f}" if isinstance(value, float) else str(value)

    output = [
        f"Qwen4 Stage 1 | llama.cpp {BUILD} | 128 prompt / 64 generated",
        "Quant | Backend | Threads | Mode | Status | Prompt tok/s | Gen tok/s | Peak RSS MiB | Read MB/tok | Engram",
        "--- | --- | --- | --- | --- | --- | --- | --- | --- | ---",
    ]
    diagnostics = []
    for row in rows:
        rss = row["peak_rss_kib"]
        output.append(" | ".join(map(display, [
            row["quant"], row["backend"], row["threads"], row["mode"], row["status"],
            row["prompt_tok_s"], row["generation_tok_s"], None if rss is None else rss / 1024,
            row["generation_read_mb_per_token"],
            "file-backed" if row["engram_on_storage"] else "unconfirmed",
        ])))
        diagnostics.extend(row["hexagon_arch"])
        if row["status"] == "failed":
            npu = [line for line in row["errors"] if NPU_ERROR.search(line)]
            diagnostics.extend(npu or row["errors"][-2:])
    diagnostics = list(dict.fromkeys(diagnostics))
    if not supports_mtp:
        output.extend(["", "MTP flag unavailable in llama-server --help."])
    if diagnostics:
        output.extend(["", *diagnostics])
    if any(row["backend"].startswith("HTP") and row["npu_access_error"]
           for row in rows):
        output.extend(["", WIRELESS])
    return "\n".join(output) + "\n"


def wait_ready(connection, process):
    deadline = time.monotonic() + 240
    while process.poll() is None and time.monotonic() < deadline:
        try:
            with request(connection, "/health") as response:
                response.read()
            return
        except (OSError, http.client.HTTPException, RuntimeError):
            connection.close()
            time.sleep(0.5)
    raise RuntimeError("llama-server exited or did not become ready within 240 seconds")


def generate(sock, process):
    with_socket = LocalHTTP(sock, 5)
    try:
        wait_ready(with_socket, process)
        with request(with_socket, "/tokenize", {
            "content": "Write a readable Python function with tests. " * PROMPT_TOKENS,
            "add_special": True,
        }) as response:
            tokens = json.load(response)["tokens"][:PROMPT_TOKENS]
        if len(tokens) != PROMPT_TOKENS:
            raise RuntimeError("Could not prepare exactly 128 prompt tokens")
    finally:
        with_socket.close()

    connection = LocalHTTP(sock, 240)
    first_read = first_count = None
    try:
        with request(connection, "/completion", {
            "prompt": tokens, "n_predict": GEN_TOKENS, "ignore_eos": True,
            "cache_prompt": False, "temperature": 0, "stream": True,
            "timings_per_token": True,
        }) as response:
            deadline = time.monotonic() + 240
            for line in response:
                if time.monotonic() > deadline:
                    raise RuntimeError("Completion timed out")
                if not line.startswith(b"data: "):
                    continue
                event = json.loads(line[6:])
                if event.get("stop"):
                    return event, first_read, proc_value(process.pid, "io", "read_bytes"), first_count
                count = event.get("timings", {}).get("predicted_n", 0)
                if first_count is None and count > 0:
                    first_count = count
                    first_read = proc_value(process.pid, "io", "read_bytes")
        raise RuntimeError("Completion stream ended before final timings")
    finally:
        connection.close()


def benchmark(root, quant, device, threads, mtp):
    package = root / f"phone-llm-{BUILD}"
    lib = str(package / "lib")
    env = dict(os.environ, LD_LIBRARY_PATH=lib, ADSP_LIBRARY_PATH=lib,
               GGML_HEXAGON_NDEV=str(len(device.split(","))) if device.startswith("HTP") else "0")
    model = root / "models" / quant / f"Qwen4-35B-A3B-{quant}-00001-of-00002.gguf"
    draft = ["--spec-type", "draft-mtp", "--spec-draft-n-max", "2"] if mtp else []
    final = rss = first_read = last_read = first_count = exit_status = None
    problem = ""
    with tempfile.TemporaryDirectory(prefix="bench-", dir=root) as scratch, tempfile.TemporaryFile() as log:
        sock = Path(scratch) / "llm.sock"
        try:
            for shard in (model, model.with_name(model.name.replace("00001-of", "00002-of"))):
                if not shard.is_file():
                    raise RuntimeError(f"Missing {shard.name}. Run install.sh first.")
            process = subprocess.Popen([
                str(package / "bin/llama-server"), "--host", str(sock), "-m", str(model),
                "--device", device, "-ngl", "0" if device == "none" else "4",
                "-c", "256", "-np", "1", "-b", "128", "-ub", "128",
                "-t", str(threads), "-tb", str(threads), "--fit", "off",
                "--load-mode", "mmap", "--lazy-mode", "on", "--no-warmup",
                "--verbose", *draft,
            ], env=env, stdout=log, stderr=subprocess.STDOUT)
            try:
                final, first_read, last_read, first_count = generate(sock, process)
            finally:
                rss = proc_value(process.pid, "status", "VmHWM")
                exit_status = process.poll()
                if exit_status is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
        except (OSError, ValueError, KeyError, RuntimeError, http.client.HTTPException) as error:
            problem = str(error)
        log.seek(0)
        result = parse_result(
            final, log.read().decode(errors="replace"), rss, first_read, last_read, first_count, exit_status,
        )
    if problem:
        result["errors"].append(problem)
    if device != "none" and result["status"] == "ok" and not any(
        re.search(r"offloaded [1-9]\d*/", line) for line in result["layer_offload"]
    ):
        result["status"] = "Offload unconfirmed"
    if mtp and result["status"] == "ok" and not result["draft_tokens"]:
        result["status"] = "MTP unconfirmed"
    return dict(result, quant=quant, backend=device if device != "none" else "CPU",
                threads=threads, mode="MTP" if mtp else "baseline")


def main(choice):
    root = Path.home() / "llm-qwen4"
    server = root / f"phone-llm-{BUILD}" / "bin/llama-server"
    if not server.is_file():
        sys.exit("Run install.sh first to install the Snapdragon package.")
    destination = Path(tempfile.mkdtemp(prefix="results-", dir=root))
    rows = []
    try:
        help_result = subprocess.run(
            [str(server), "--help"],
            env=dict(os.environ, LD_LIBRARY_PATH=str(server.parent.parent / "lib"),
                     GGML_HEXAGON_NDEV="0"),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30,
        )
        supports_mtp = "draft-mtp" in help_result.stdout
    except (OSError, subprocess.TimeoutExpired):
        # The actual runs will capture startup errors in the report.
        supports_mtp = False

    def run(quant, device, threads=4, mtp=False):
        row = benchmark(root, quant, device, threads, mtp)
        rows.append(row)
        for name, content in (
            ("results.json", json.dumps({
                "llama_build": BUILD, "mtp_flag_available": supports_mtp, "runs": rows,
            }, indent=2, allow_nan=False) + "\n"),
            ("summary.txt", summary(rows, supports_mtp)),
        ):
            temporary = destination / f"{name}.part"
            temporary.write_text(content)
            temporary.replace(destination / name)
        return row["status"] == "ok"

    for quant in QUANTS:
        if choice in ("cpu", "all"):
            passed = run(quant, "none")
            if quant == QUANTS[0]:
                run(quant, "none", threads=6)
            if passed and supports_mtp:
                run(quant, "none", mtp=True)
        if choice in ("gpu", "all") and run(quant, "GPUOpenCL") and supports_mtp:
            run(quant, "GPUOpenCL", mtp=True)
        if choice in ("npu", "all"):
            single = run(quant, "HTP0")
            multi = run(quant, "HTP0,HTP1,HTP2,HTP3")
            if supports_mtp and (single or multi):
                run(quant, "HTP0" if single else "HTP0,HTP1,HTP2,HTP3", mtp=True)
    print(summary(rows, supports_mtp), end="")
    print(f"Results directory {destination}")
    return 0 if any(row["status"] == "ok" for row in rows) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
