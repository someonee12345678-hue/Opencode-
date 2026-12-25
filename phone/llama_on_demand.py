#!/usr/bin/env python3
"""Drop-in stand-in for llama-server that only runs the local model while it is in use.

Micah's phone keeps a local model (llama-server, Qwen4-35B-A3B, chosen by
phone/qwen4_backup_brain.sh) as the last fallback when every cloud model fails.
Running all the time it held about 40% of the phone's memory and kept the phone warm.

This takes the same arguments as llama-server. It listens on the port llama-server would use and
starts the real llama-server (one port up) only when a request arrives. It forwards requests,
streaming included, and stops the model after it has been idle for 10 minutes
(LOCAL_BRAIN_IDLE_SECONDS). Hermes, the backup brain and anything else keep the same address.

Each finished (non-streaming) completion is measured: tokens per second and the
model process's peak memory are appended as one JSON line to the runs file
(LOCAL_BRAIN_RUNS, default ~/.hermes/local-model-runs.jsonl), so the lane's
numbers in the register come from real job runs, not from a one-off benchmark.

  llama_on_demand.py -m model.gguf --host 127.0.0.1 --port 8080 --alias local -c 8192 -t 4
"""

import http.client
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

IDLE_SECONDS = int(os.environ.get("LOCAL_BRAIN_IDLE_SECONDS", "600"))
START_SECONDS = int(os.environ.get("LOCAL_BRAIN_START_SECONDS", "180"))
REAL = os.environ.get("LOCAL_BRAIN_SERVER") or shutil.which("llama-server") or "llama-server"
HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailers",
       "transfer-encoding", "upgrade", "host", "content-length"}


MODEL_CHOICE = os.path.expanduser(os.environ.get("LOCAL_BRAIN_MODEL_FILE", "~/.hermes/local-model.txt"))
# Full choice of server, model and settings (written by phone/qwen4_backup_brain.sh), e.g.
# {"server": ".../bin/llama-server", "model": ".../Qwen4-...gguf", "env": {...}, "args": [...]}
CONFIG = os.path.expanduser(os.environ.get("LOCAL_BRAIN_CONFIG", "~/.hermes/local-model.json"))


def configured(port):
    """(argv, env) for the real server from local-model.json, or None."""
    import json
    try:
        with open(CONFIG, encoding="utf-8") as handle:
            cfg = json.load(handle)
        server, model = cfg["server"], cfg["model"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not (os.path.exists(server) and os.path.exists(model)):
        return None
    argv = [server, "-m", model] + [str(a) for a in cfg.get("args") or []] + [
        "--host", "127.0.0.1", "--port", str(port)]
    env = dict(os.environ, **{k: str(v) for k, v in (cfg.get("env") or {}).items()})
    return argv, env


def chosen_model(argv):
    """Use the model named in ~/.hermes/local-model.txt, if it exists, in place of -m."""
    try:
        path = open(MODEL_CHOICE, encoding="utf-8").read().strip()
    except OSError:
        return argv
    if not path or not os.path.exists(path) or "-m" not in argv:
        return argv
    argv = list(argv)
    argv[argv.index("-m") + 1] = path
    return argv


def split_args(argv):
    """(host, port, argv for the real server on port + 1)."""
    host, port, out, i = "127.0.0.1", 8080, [], 0
    while i < len(argv):
        if argv[i] in ("--host", "--port") and i + 1 < len(argv):
            if argv[i] == "--host":
                host = argv[i + 1]
            else:
                port = int(argv[i + 1])
            i += 2
            continue
        out.append(argv[i])
        i += 1
    return host, port, out + ["--host", "127.0.0.1", "--port", str(port + 1)]


class Model:
    def __init__(self, argv, port, log=sys.stderr):
        self.argv, self.port, self.log = argv, port, log
        self.proc = None
        self.busy = 0
        self.last = time.time()
        self.lock = threading.Lock()

    def _healthy(self):
        try:
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=2)
            conn.request("GET", "/health")
            ok = conn.getresponse().status == 200
            conn.close()
            return ok
        except OSError:
            return False

    def ensure(self):
        with self.lock:
            self.busy += 1
            self.last = time.time()
            if self.proc is not None and self.proc.poll() is None:
                pass
            else:
                print(time.strftime("%H:%M:%S"), "starting the local model", file=self.log, flush=True)
                chosen = configured(self.port)
                argv, env = chosen if chosen else ([REAL] + self.argv, None)
                self.proc = subprocess.Popen(argv, env=env, stdin=subprocess.DEVNULL,
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            deadline = time.time() + START_SECONDS
            while time.time() < deadline:
                if self._healthy():
                    return True
                if self.proc.poll() is not None:
                    break
                time.sleep(0.5)
            return False

    def done(self):
        with self.lock:
            self.busy -= 1
            self.last = time.time()

    def peak_kib(self):
        """The model process's peak memory so far (VmHWM), or None."""
        if self.proc is None:
            return None
        try:
            for line in open("/proc/%d/status" % self.proc.pid, encoding="utf-8"):
                if line.startswith("VmHWM:"):
                    return int(line.split()[1])
        except (OSError, ValueError, IndexError):
            pass
        return None

    def stop_if_idle(self, now=None):
        with self.lock:
            if self.proc is None or self.proc.poll() is not None or self.busy:
                return False
            if (now or time.time()) - self.last < IDLE_SECONDS:
                return False
            print(time.strftime("%H:%M:%S"), "stopping the idle local model", file=self.log, flush=True)
            self.proc.terminate()
            try:
                self.proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.proc = None
            return True

    def stop(self):
        with self.lock:
            if self.proc is not None and self.proc.poll() is None:
                self.proc.terminate()


RUNS_FILE = os.path.expanduser(os.environ.get("LOCAL_BRAIN_RUNS", "~/.hermes/local-model-runs.jsonl"))


def record_run(model, payload):
    """Append one measured line for a finished completion: speed and peak memory."""
    try:
        import json
        timings = payload.get("timings") or {}
        usage = payload.get("usage") or {}
        line = {
            "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "tokens_per_second": timings.get("predicted_per_second"),
            "prompt_tokens_per_second": timings.get("prompt_per_second"),
            "generated_tokens": timings.get("predicted_n", usage.get("completion_tokens")),
            "prompt_tokens": timings.get("prompt_n", usage.get("prompt_tokens")),
            "peak_memory_kib": model.peak_kib(),
        }
        if line["tokens_per_second"] is None and line["generated_tokens"] is None:
            return
        folder = os.path.dirname(RUNS_FILE)
        if folder:
            os.makedirs(folder, mode=0o700, exist_ok=True)
        with open(RUNS_FILE, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(line, sort_keys=True) + "\n")
    except Exception:
        pass  # measuring must never break the answer


def make_handler(model):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def _forward(self):
            if self.path == "/health" and (model.proc is None or model.proc.poll() is not None):
                return self._send(200, b'{"status":"ok","model":"sleeping"}')
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else None
            capture = False
            if body and "completions" in self.path:
                try:
                    import json
                    capture = not json.loads(body).get("stream")
                except Exception:
                    capture = False
            if not model.ensure():
                model.done()
                return self._send(503, b'{"error":"the local model did not start"}')
            try:
                conn = http.client.HTTPConnection("127.0.0.1", model.port, timeout=600)
                headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
                conn.request(self.command, self.path, body=body, headers=headers)
                resp = conn.getresponse()
                self.send_response(resp.status)
                for k, v in resp.getheaders():
                    if k.lower() not in HOP:
                        self.send_header(k, v)
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                chunks = []
                while True:
                    chunk = resp.read1(65536) if hasattr(resp, "read1") else resp.read(65536)
                    if not chunk:
                        break
                    if capture:
                        chunks.append(chunk)
                    self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk))
                    self.wfile.flush()
                self.wfile.write(b"0\r\n\r\n")
                conn.close()
                if capture and chunks:
                    try:
                        import json
                        record_run(model, json.loads(b"".join(chunks)))
                    except Exception:
                        pass
            except OSError:
                self.close_connection = True
            finally:
                model.done()

        def _send(self, status, body):
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        do_GET = do_POST = do_PUT = do_DELETE = do_OPTIONS = _forward

    return Handler


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    host, port, real_argv = split_args(chosen_model(argv))
    model = Model(real_argv, port + 1)
    server = ThreadingHTTPServer((host, port), make_handler(model))
    server.daemon_threads = True

    def idle_loop():
        while True:
            time.sleep(15)
            model.stop_if_idle()

    threading.Thread(target=idle_loop, daemon=True).start()

    def bye(*_):
        model.stop()
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, bye)
    print(time.strftime("%H:%M:%S"), "local model on demand at %s:%d" % (host, port), file=sys.stderr, flush=True)
    try:
        server.serve_forever()
    finally:
        model.stop()


if __name__ == "__main__":
    main()
