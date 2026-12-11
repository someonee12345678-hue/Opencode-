"""Compare the normal Qwen4 base against its optional adapter on CPU."""
import ctypes
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import sys

from bench import GEN_TOKENS, PROMPT, PROMPT_TOKENS, parse_result, proc_value
from owner_assets import installed
from owner_mode import (BUILD, LOOPBACK, ROOT, free_port, model_path, normal_quants,
                        readiness, runtime, server_command, stop_process)

SUNRISE = "Describe a sunrise in one sentence."


def call(port, key, endpoint, data):
    connection = http.client.HTTPConnection(LOOPBACK, port, timeout=600)
    try:
        connection.request("POST", endpoint, json.dumps(data),
                           {"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        with connection.getresponse() as response:
            if response.status != 200:
                raise ValueError(f"{endpoint} returned HTTP {response.status}.")
            return json.load(response)
    finally:
        connection.close()


def peak_kib(process):
    if os.name != "nt":
        return proc_value(process.pid, "status", "VmHWM")

    class MemoryCounters(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("page_faults", ctypes.c_uint32),
                    ("peak_working_set", ctypes.c_size_t), ("remaining", ctypes.c_size_t * 7)]

    counters = MemoryCounters()
    counters.size = ctypes.sizeof(counters)
    handle = ctypes.c_void_p(int(process._handle))
    if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.size):
        return counters.peak_working_set // 1024
    return None


def adapter_evidence(log, model, adapter):
    # Retain upstream diagnostics, omitting local filenames' parent paths.
    for path in (model, adapter):
        if path:
            log = log.replace(str(path.parent) + os.sep, "")
    evidence = [line for line in log.splitlines()
                if re.search(r"loading lora adapter|loaded \d+ tensors from lora file", line, re.I)]
    errors = [line for line in log.splitlines() if re.search(
        r"failed|error|assert|tensor.*(?:mismatch|not found)|unsupported", line, re.I)]
    def redact(line):
        return re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "[address]", line)
    return [redact(line) for line in evidence], [redact(line) for line in errors]


def measure(root, quant, adapter=None, name=None, scale=None):
    model = model_path(root, quant)
    row = dict(quant=quant, adapter=name, scale=scale, status="failed", loaded=False,
               prompt_tok_s=None, generation_tok_s=None, peak_rss_kib=None,
               adapter_log=[], outputs_differ=None, errors=[])
    if not model.is_file() or not model.with_name(model.name.replace("00001-of", "00002-of")).is_file():
        row["errors"].append("Both normal GGUF shards are required.")
        return row
    exe, env = runtime(root)
    port = free_port()
    key = secrets.token_urlsafe(32)
    with tempfile.TemporaryDirectory(dir=root) as scratch, tempfile.TemporaryFile() as log:
        credential = Path(scratch) / "session.key"
        credential.write_text(key + "\n", encoding="ascii")
        command = server_command(exe, model, LOOPBACK, port) + ["--api-key-file", str(credential)]
        if adapter:
            command += ["--lora-scaled", f"{adapter}:{scale}"]
        process = subprocess.Popen(command, cwd=exe.parent, env=env, stdin=subprocess.DEVNULL,
                                   stdout=log, stderr=subprocess.STDOUT)
        try:
            if not readiness(port, process):
                raise ValueError(f"Server failed to load within 240 seconds (exit {process.poll()}).")
            credential.unlink()
            row["loaded"] = True
            tokens = call(port, key, "/tokenize", {"content": PROMPT * PROMPT_TOKENS,
                                                   "add_special": True})["tokens"][:PROMPT_TOKENS]
            completion = call(port, key, "/completion", {
                "prompt": tokens, "n_predict": GEN_TOKENS, "ignore_eos": True,
                "cache_prompt": False, "temperature": 0, "seed": 42,
            })
            measured = parse_result(completion, "", None, None, None, None, None)
            for field in ("status", "prompt_tok_s", "generation_tok_s"):
                row[field] = measured[field]
            if measured["status"] != "ok":
                row["errors"].append("Completion did not return the expected timing sample.")
            if adapter:
                responses = [call(port, key, "/completion", {
                    "prompt": SUNRISE, "n_predict": 32, "temperature": 0.7, "seed": 42,
                    "cache_prompt": False, "lora": [{"id": 0, "scale": value}],
                })["content"] for value in (0, scale)]
                row["outputs_differ"] = responses[0] != responses[1]
        except (OSError, KeyError, ValueError, http.client.HTTPException) as error:
            row["status"] = "failed"
            row["errors"].append(str(error).replace(LOOPBACK, "[loopback]"))
        finally:
            try:
                row["peak_rss_kib"] = peak_kib(process)
            finally:
                stop_process(process)
        log.seek(0)
        row["adapter_log"], errors = adapter_evidence(log.read().decode(errors="replace"), model, adapter)
        if row["status"] == "failed":
            row["errors"].extend(errors)
        if adapter and row["status"] == "ok" and not any(
            "tensors from lora file" in line for line in row["adapter_log"]
        ):
            row["status"] = "failed"
            row["errors"].append("Adapter load evidence was missing.")
    return row


def main(root):
    os.umask(0o077)
    adapter, name, scale = installed(root)
    report = {"llama_build": BUILD, "runs": []}
    print("Quant | Mode | Loaded | Status | Prompt tok/s | Gen tok/s | Peak MiB | Sunrise differs")
    for quant in normal_quants():
        for options in ((), (adapter, name, scale)):
            row = measure(root, quant, *options)
            report["runs"].append(row)
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=root, delete=False) as output:
                json.dump(report, output, indent=2, allow_nan=False)
            Path(output.name).replace(root / "owner-bench.json")
            values = (quant, name if options else "base", row["loaded"], row["status"],
                      row["prompt_tok_s"], row["generation_tok_s"],
                      round(row["peak_rss_kib"] / 1024, 1) if row["peak_rss_kib"] else None,
                      row["outputs_differ"])
            print(" | ".join(str(value) if value is not None else "n/a" for value in values))
            for line in row["adapter_log"] + row["errors"]:
                print(line)
    return 0 if all(row["status"] == "ok" for row in report["runs"]) else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT))
