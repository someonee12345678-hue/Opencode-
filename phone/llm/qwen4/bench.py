"""Benchmark Snapdragon llama.cpp and BigMoeOnEdge on Android."""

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
BIGMOE_BUILD = "58ef986"
BIGMOE_MODEL = "Qwen3.6-35B-A3B-Q4_K_M.gguf"
QUANTS = ("UD-IQ1_S", "UD-IQ2_XXS")
PROMPT_TOKENS = 128
GEN_TOKENS = 64
PROMPT = "Write a readable Python function with tests. "
CODER_CONTEXT = 4096
CODER_RSS_LIMIT_KIB = 8192 * 1024
CODER_PROMPT = (
    "Review this Python function and write unit tests for empty and repeated values.\n"
    "def unique_in_order(items):\n"
    "    return list(dict.fromkeys(items))\n\n"
)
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


def parse_result(final, log, rss, first_read, last_read, first_count, exit_status,
                 expected_prompt=PROMPT_TOKENS):
    timings = (final or {}).get("timings") or {}
    prompt_count = timings.get("prompt_n")
    gen_count = timings.get("predicted_n")
    prompt_speed = timings.get("prompt_per_second")
    gen_speed = timings.get("predicted_per_second")
    complete = (
        type(prompt_count) is int and prompt_count > 0
        and (expected_prompt is None or prompt_count == expected_prompt)
        and gen_count == GEN_TOKENS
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


def parse_bigmoe(log, rss, exit_status, problem=""):
    done = {}
    errors = []
    for line in log.splitlines():
        tag, _, payload = line.partition(" ")
        if tag in ("BMOE_DONE", "BMOE_ERROR"):
            try:
                event = json.loads(payload)
            except ValueError:
                continue
            if isinstance(event, dict) and event.get("id") == 1:
                if tag == "BMOE_DONE":
                    done = event
                else:
                    errors.append(str(event.get("msg", "BigMoeOnEdge request failed")))

    timings = {
        "prompt_n": done.get("n_prompt"), "predicted_n": done.get("tokens"),
        "prompt_per_second": done.get("prefill_tps"), "predicted_per_second": done.get("tok_s"),
    }
    row = parse_result({"timings": timings}, log, rss, None, None, None, exit_status,
                       expected_prompt=None)
    row["errors"].extend(errors)
    if problem:
        row["errors"].append(problem)
    if exit_status != 0 or done.get("cancelled") or problem or errors:
        row.update(status="failed", prompt_tok_s=None, generation_tok_s=None)
    architecture_error = re.search(
        r"(?:unknown|unsupported|unrecognized)\s+(?:model\s+)?(?:architecture|arch\b)|"
        r"(?:architecture|arch\b)[^\n]*(?:not supported|unsupported)|"
        r"model architecture[^\n]*does not (?:have|expose)[^\n]*expert",
        log, re.I,
    )
    if row["status"] == "failed" and architecture_error:
        row["status"] = "unsupported architecture"
        row["errors"].append(architecture_error.group())
    elif row["status"] == "failed" and not row["errors"]:
        row["errors"].append(
            f"BigMoeOnEdge returned {row['generated_tokens']} of {GEN_TOKENS} target tokens "
            f"(exit {exit_status})."
        )
    hit = done.get("cache_hit_pct")
    reads = done.get("read_mib")
    row["expert_cache_hit_pct"] = None
    if row["status"] == "ok":
        if isinstance(hit, (int, float)) and 0 <= hit <= 100:
            row["expert_cache_hit_pct"] = hit
        if isinstance(reads, (int, float)) and math.isfinite(reads) and reads >= 0:
            row["generation_read_mb_per_token"] = reads * 1048576 / 1_000_000 / GEN_TOKENS
    return row


def benchmark_bigmoe(root, model, quant, threads):
    package = root / "bigmoe" / f"phone-bigmoe-{BIGMOE_BUILD}"
    args = [str(package / "bmoe-cli"), "-m", str(model), "--session", "-c", "256",
            "-t", str(threads), "--moe-stream", "--overlap", "--dense-weights", "pinned",
            "--cache-mb", "3000"]
    env = dict(os.environ, LD_LIBRARY_PATH=str(package), GGML_HEXAGON_NDEV="0")
    rss = exit_status = None
    problem = ""
    with tempfile.TemporaryFile(mode="w+") as requests, tempfile.TemporaryFile() as log:
        requests.write(json.dumps({
            "cmd": "generate", "id": 1, "prompt": PROMPT * 12, "think": False,
            "n_predict": GEN_TOKENS, "clear_kv": True,
        }) + "\n")
        requests.seek(0)
        try:
            shards = [model]
            if "00001-of-00002" in model.name:
                shards.append(model.with_name(model.name.replace("00001-of", "00002-of")))
            for shard in shards:
                if not shard.is_file():
                    raise RuntimeError(f"Missing {shard.name}. Install that model first.")
            with subprocess.Popen(args, env=env, stdin=requests, stdout=log,
                                  stderr=subprocess.STDOUT) as process:
                deadline = time.monotonic() + 600
                try:
                    while process.poll() is None and time.monotonic() < deadline:
                        sample = proc_value(process.pid, "status", "VmHWM")
                        if sample is not None:
                            rss = max(rss or 0, sample)
                        time.sleep(0.1)
                    if process.poll() is None:
                        problem = "BigMoeOnEdge timed out after 600 seconds."
                finally:
                    if process.poll() is None:
                        process.kill()
                    exit_status = process.wait()
        except (OSError, RuntimeError) as error:
            problem = str(error)
        log.seek(0)
        result = parse_bigmoe(log.read().decode(errors="replace"), rss, exit_status, problem)
    return dict(result, model=model.name, quant=quant, backend="bigmoe",
                threads=threads, mode="CPU streaming")


def summary(rows, supports_mtp=True):
    def display(value):
        if value is None:
            return "n/a"
        return f"{value:.2f}" if isinstance(value, float) else str(value)

    has_bigmoe = any(row["backend"] == "bigmoe" for row in rows)
    workload = "128 prompt / 64 generated"
    if any(row["mode"] == "coder" for row in rows):
        workload = (f"{CODER_CONTEXT} context | {CODER_CONTEXT - GEN_TOKENS} prompt / "
                    f"{GEN_TOKENS} generated | peak RSS limit {CODER_RSS_LIMIT_KIB // 1024} MiB")
    output = [f"Phone speed test | llama.cpp {BUILD} | {workload}"]
    if has_bigmoe:
        output.append(f"BigMoeOnEdge {BIGMOE_BUILD} | fixed text prompt / 64 target generated")
    output.extend([
        "Quant | Backend | Threads | Mode | Status | Prompt tok/s | Gen tok/s | Peak RSS MiB | Read MB/tok | Engram"
        + (" | Expert cache hit %" if has_bigmoe else ""),
        " | ".join(["---"] * (11 if has_bigmoe else 10)),
    ])
    diagnostics = []
    for row in rows:
        rss = row["peak_rss_kib"]
        values = [
            row["quant"], row["backend"], row["threads"], row["mode"], row["status"],
            row["prompt_tok_s"], row["generation_tok_s"], None if rss is None else rss / 1024,
            row["generation_read_mb_per_token"],
            "file-backed" if row["engram_on_storage"] else "unconfirmed",
        ]
        if has_bigmoe:
            values.append(row.get("expert_cache_hit_pct"))
        output.append(" | ".join(map(display, values)))
        diagnostics.extend(row["hexagon_arch"])
        if row["status"] in ("failed", "unsupported architecture"):
            npu = [line for line in row["errors"] if NPU_ERROR.search(line)]
            diagnostics.extend(npu or row["errors"][-2:])
    diagnostics = list(dict.fromkeys(diagnostics))
    if supports_mtp is False:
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


def generate(sock, process, prompt_tokens=PROMPT_TOKENS, prompt=PROMPT, timeout=240):
    with_socket = LocalHTTP(sock, 5)
    try:
        wait_ready(with_socket, process)
        with request(with_socket, "/tokenize", {
            "content": prompt * prompt_tokens,
            "add_special": True,
        }) as response:
            tokens = json.load(response)["tokens"][:prompt_tokens]
        if len(tokens) != prompt_tokens:
            raise RuntimeError(f"Could not prepare exactly {prompt_tokens} prompt tokens")
    finally:
        with_socket.close()

    connection = LocalHTTP(sock, timeout)
    first_read = first_count = None
    try:
        with request(connection, "/completion", {
            "prompt": tokens, "n_predict": GEN_TOKENS, "ignore_eos": True,
            "cache_prompt": False, "temperature": 0, "stream": True,
            "timings_per_token": True,
        }) as response:
            deadline = time.monotonic() + timeout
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


def benchmark(root, quant, device, threads, mtp, *, coder=False):
    package = root / f"phone-llm-{BUILD}"
    lib = str(package / "lib")
    env = dict(os.environ, LD_LIBRARY_PATH=lib, ADSP_LIBRARY_PATH=lib,
               GGML_HEXAGON_NDEV=str(len(device.split(","))) if device.startswith("HTP") else "0")
    model = root / "models" / quant / f"Qwen4-35B-A3B-{quant}-00001-of-00002.gguf"
    draft = ["--spec-type", "draft-mtp", "--spec-draft-n-max", "2"] if mtp else []
    context = CODER_CONTEXT if coder else 256
    prompt_tokens = context - GEN_TOKENS if coder else PROMPT_TOKENS
    prompt_text = CODER_PROMPT if coder else PROMPT
    timeout = 900 if coder else 240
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
                "-c", str(context), "-np", "1", "-b", "128", "-ub", "128",
                "-t", str(threads), "-tb", str(threads), "--fit", "off",
                "--load-mode", "mmap", "--lazy-mode", "on", "--no-warmup",
                "--verbose", *draft,
            ], env=env, stdout=log, stderr=subprocess.STDOUT)
            try:
                if coder and os.environ.get("QWEN4_MONITOR"):
                    monitor = Path(os.environ["QWEN4_MONITOR"])
                    (monitor / "pid.tmp").write_text(str(process.pid))
                    (monitor / "pid.tmp").replace(monitor / "pid")
                final, first_read, last_read, first_count = generate(
                    sock, process, prompt_tokens, prompt_text, timeout,
                )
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
            expected_prompt=prompt_tokens,
        )
    if problem:
        result["errors"].append(problem)
    if device != "none" and result["status"] == "ok" and not any(
        re.search(r"offloaded [1-9]\d*/", line) for line in result["layer_offload"]
    ):
        result["status"] = "Offload unconfirmed"
    if mtp and result["status"] == "ok" and not result["draft_tokens"]:
        result["status"] = "MTP unconfirmed"
    if coder:
        result.update(context_tokens=context, peak_rss_limit_kib=CODER_RSS_LIMIT_KIB)
        if rss is not None and rss > CODER_RSS_LIMIT_KIB:
            result["status"] = "Over RSS budget"
        elif rss is None and result["status"] == "ok":
            result["status"] = "RSS unavailable"
    return dict(result, quant=quant, backend=device if device != "none" else "CPU",
                threads=threads, mode="coder" if coder else "MTP" if mtp else "baseline")


def main(choice):
    root = Path.home() / "llm-qwen4"
    server = root / f"phone-llm-{BUILD}" / "bin/llama-server"
    bigmoe = root / "bigmoe" / f"phone-bigmoe-{BIGMOE_BUILD}" / "bmoe-cli"
    if choice == "bigmoe" and not bigmoe.is_file():
        sys.exit("Run phone/llm/bigmoe/install.sh first.")
    if choice != "bigmoe" and not server.is_file():
        sys.exit("Run install.sh first to install the Snapdragon package.")
    destination = Path(tempfile.mkdtemp(prefix="results-", dir=root))
    rows = []
    supports_mtp = None
    if choice not in ("bigmoe", "coder"):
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

    def save(row):
        rows.append(row)
        for name, content in (
            ("results.json", json.dumps({
                "llama_build": BUILD, "mtp_flag_available": supports_mtp,
                **({"bigmoe_build": BIGMOE_BUILD} if any(
                    item["backend"] == "bigmoe" for item in rows) else {}),
                "runs": rows,
            }, indent=2, allow_nan=False) + "\n"),
            ("summary.txt", summary(rows, supports_mtp)),
        ):
            temporary = destination / f"{name}.part"
            temporary.write_text(content)
            temporary.replace(destination / name)
        return row["status"] == "ok"

    def run(quant, device, threads=4, mtp=False):
        return save(benchmark(root, quant, device, threads, mtp))

    if choice == "coder":
        passed = save(benchmark(root, "UD-IQ2_XXS", "none", 4, False, coder=True))
        if os.environ.get("QWEN4_MONITOR"):
            (Path(os.environ["QWEN4_MONITOR"]) / "result").write_text(str(destination))
        print(summary(rows), end="")
        print(f"Results directory {destination}")
        return 0 if passed else 1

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
    if choice == "bigmoe" or (choice == "all" and bigmoe.is_file()):
        models = [(root / "bigmoe" / "models" / BIGMOE_MODEL, "Q4_K_M")]
        models.extend(
            (root / "models" / quant / f"Qwen4-35B-A3B-{quant}-00001-of-00002.gguf", quant)
            for quant in QUANTS
        )
        for model, quant in models:
            for threads in (4, 6):
                save(benchmark_bigmoe(root, model, quant, threads))
    print(summary(rows, supports_mtp), end="")
    print(f"Results directory {destination}")
    return 0 if any(row["status"] == "ok" for row in rows) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
