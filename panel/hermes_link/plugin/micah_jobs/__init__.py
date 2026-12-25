"""micah-jobs: the shared job tools (jobs_list, jobs_create, lanes_list and the rest) inside Hermes.

Hermes's MCP client needs the 'mcp' Python package, and on Termux installing it means a package
rebuild that can get Termux stopped. This plugin gives Hermes the same tools with nothing to
install: each call runs the panel's own job code (panel.hermes_link.mcp_server) as a short
separate process, so Hermes's gateway never imports the panel.

link.json (written by the installer, beside this file) says where the code, Python and the job
record are. tools.json holds the tool list, so starting Hermes runs nothing.
"""

import json
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLSET = "micah_jobs"


def _settings():
    with open(HERE / "link.json", encoding="utf-8") as handle:
        return json.load(handle)


def _run(name, params):
    try:
        cfg = _settings()
        env = dict(os.environ, PYTHONPATH=cfg["link_dir"], OPENCODE_JOBS_DB=cfg["db"])
        out = subprocess.run([cfg["python"], "-m", "panel.hermes_link.mcp_server", "--call", name],
                             input=json.dumps(params or {}), capture_output=True, text=True,
                             cwd=cfg["link_dir"], env=env, timeout=60)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        return "Error: the shared job tools couldn't run (%s)." % str(exc)[:200]
    if out.returncode != 0:
        return "Error: the shared job tools stopped: %s" % (out.stderr.strip().splitlines() or ["no detail"])[-1][:300]
    return out.stdout.strip()


def _handler(name):
    def handle(params, **kwargs):
        del kwargs
        return _run(name, params)
    return handle


def register(ctx):
    try:
        schemas = json.loads((HERE / "tools.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    for schema in schemas:
        ctx.register_tool(name=schema["name"], toolset=TOOLSET, schema=schema, handler=_handler(schema["name"]))
