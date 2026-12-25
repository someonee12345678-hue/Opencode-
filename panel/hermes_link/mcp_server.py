"""MCP server (stdio) that gives Hermes, Cline, OpenHands or any MCP client the shared job record.

Start: python -m panel.hermes_link.mcp_server   (from the repository root)
Tools: jobs_list, jobs_get, jobs_create, jobs_claim, jobs_checkpoint, jobs_result,
jobs_help, lanes_list. Every write goes through panel.jobs.JobStore, so its rules
hold here too: leases, public-only sharing, and no DeepSeek lane for legal work.
"""

import json
import os
import sys
import uuid

from panel.hermes_link import common

PROTOCOL = "2024-11-05"
ALLOWED_LANES = tuple(
    x.strip() for x in os.environ.get("HERMES_LINK_LANES", ",".join(common.LOCAL_LANES)).split(",")
    if x.strip())

_S = {"type": "string"}
TOOLS = [
    {"name": "jobs_list", "description": "List shared jobs (all bots) with status, current step and its lane.",
     "inputSchema": {"type": "object", "properties": {"status": _S}}},
    {"name": "jobs_get", "description": "Show one job's steps, handoff notes and results.",
     "inputSchema": {"type": "object", "properties": {"job_id": _S}, "required": ["job_id"]}},
    {"name": "jobs_create",
     "description": ("Create a shared job other bots can work on. steps is a list of {name, lane}; "
                     "lane is a lane name from lanes_list or 'router picks'. Public jobs only: never "
                     "put keys, personal data or real case files in a job."),
     "inputSchema": {"type": "object", "properties": {
         "title": _S, "text": _S, "kind": _S,
         "checks": {"type": "array", "description": (
             "For a step named phone-checks on lane factory: checks to run, each "
             "{argv: [program, args...], cwd, expect}. Only test programs such as "
             "python -m pytest or python -m py_compile are allowed."),
             "items": {"type": "object"}},
         "steps": {"type": "array", "items": {"type": "object", "properties": {
             "name": _S, "lane": _S}, "required": ["name"]}}},
         "required": ["title", "text", "steps"]}},
    {"name": "jobs_claim", "description": "Take the next step handed to your lane. Returns a lease token.",
     "inputSchema": {"type": "object", "properties": {"lane": _S, "step": _S}}},
    {"name": "jobs_checkpoint",
     "description": ("Save progress on a step you hold. Set release true and next_lane to hand the "
                     "rest of this step to another bot."),
     "inputSchema": {"type": "object", "properties": {
         "job_id": _S, "lease_token": _S, "brief": _S, "next_step": _S,
         "decisions": {"type": "array", "items": _S},
         "release": {"type": "boolean"}, "next_lane": _S},
         "required": ["job_id", "lease_token", "brief"]}},
    {"name": "jobs_result", "description": "Finish the step you hold. passed false records a failed step.",
     "inputSchema": {"type": "object", "properties": {
         "job_id": _S, "lease_token": _S, "reason": _S, "passed": {"type": "boolean"}},
         "required": ["job_id", "lease_token", "reason", "passed"]}},
    {"name": "jobs_help", "description": "Ask another bot for help on the step you hold (review, second_attempt, missing_capability).",
     "inputSchema": {"type": "object", "properties": {
         "job_id": _S, "lease_token": _S, "stuck_on": _S, "kind": _S},
         "required": ["job_id", "lease_token", "stuck_on", "kind"]}},
    {"name": "lanes_list", "description": "List every bot lane, whether it is on, and what it is good at.",
     "inputSchema": {"type": "object", "properties": {}}},
]


class Tools:
    def __init__(self, store):
        self.store = store

    def jobs_list(self, status=None):
        rows = [common.summary(r) for r in self.store.list() if r["job"]]
        if status:
            rows = [r for r in rows if r["status"] == status]
        return rows[-50:]

    def jobs_get(self, job_id):
        record = self.store.get(job_id)
        if record is None:
            raise ValueError("no such job")
        out = common.summary(record)
        out["checkpoints"] = [{"step": c["step"], "lane": c["lane"],
                               "brief": (c.get("context") or {}).get("brief", "")[:500]}
                              for c in record["checkpoints"][-10:]]
        out["results"] = record["results"][-10:]
        out["decisions"] = record["decisions"][-10:]
        return out

    def jobs_create(self, title, text, steps, kind="code", checks=None):
        if common.has_secret(title, text):
            raise ValueError("the job text looks like it holds a key or password; remove it first")
        kind = kind if kind in ("chat", "code", "report") else "code"
        clean = []
        lanes = common.lane_map()
        for step in steps:
            name = step.get("name")
            lane = step.get("lane") or "router picks"
            if lane != "router picks" and lane not in lanes and lane not in ("copilot", "glm"):
                raise ValueError("unknown lane: %s" % lane)
            real = {"copilot": "copilot-agent", "glm": "glm-5.3"}.get(lane, lane)
            if lane != "router picks" and not lanes[real]["on"]:
                raise ValueError("lane %s is off" % lane)
            if lane != "router picks" and lanes[real]["capabilities"].get(kind) not in ("ok", "strong"):
                good = sorted(k for k, v in lanes[real]["capabilities"].items() if v in ("ok", "strong"))
                raise ValueError("lane %s can't take a %s job (it does: %s)" % (
                    lane, kind, ", ".join(good) or "nothing measured yet"))
            clean.append({"name": name, "lane": lane})
        job = {"id": "h-" + uuid.uuid4().hex[:10], "title": str(title)[:120],
               "text": text, "kind": kind,
               "privacy": "public", "steps": clean}
        if checks:
            from panel.hermes_link.worker import _check_allowed
            for check in checks:
                argv = [os.path.expanduser(a) for a in check.get("argv") or []] if isinstance(check, dict) else None
                if not _check_allowed(argv):
                    raise ValueError("check not allowed: %s" % check)
            job["checks"] = [{k: c[k] for k in ("argv", "cwd", "expect") if k in c} for c in checks][:10]
        # Jobs made here are always marked legal, so a DeepSeek lane can never be given one.
        record = self.store.create(job, legal=True)
        return common.summary(record)

    def _lane(self, lane):
        lane = lane or ALLOWED_LANES[0]
        if lane not in ALLOWED_LANES:
            raise PermissionError("this connection may only act as: %s" % ", ".join(ALLOWED_LANES))
        return lane

    def jobs_claim(self, lane=None, step=None):
        return self.store.claim(self._lane(lane), step=step, lease_seconds=1800)

    def jobs_checkpoint(self, job_id, lease_token, brief, next_step=None, decisions=None,
                        release=False, next_lane=None):
        context = {"brief": brief[:8000]}
        if next_step:
            context["next_step"] = next_step[:256]
        if decisions:
            context["decisions"] = [str(d)[:1000] for d in decisions][:20]
        if next_lane and not common.lane_on(next_lane):
            raise ValueError("lane %s is off or unknown" % next_lane)
        return {"saved": self.store.checkpoint(job_id, lease_token, context,
                                               release=bool(release), next_lane=next_lane)}

    def jobs_result(self, job_id, lease_token, reason, passed):
        return {"saved": self.store.result(
            job_id, lease_token,
            {"status": "done" if passed else "failed", "reason": reason[:500], "passed": bool(passed)})}

    def jobs_help(self, job_id, lease_token, stuck_on, kind):
        return {"help": self.store.request_help(job_id, lease_token, stuck_on=stuck_on[:500], kind=kind)}

    def lanes_list(self):
        return [{"name": l["name"], "on": l["on"], "target": l["target"],
                 "good_at": sorted(k for k, v in l["capabilities"].items() if v in ("ok", "strong"))}
                for l in common.load_register()]


def handle(tools, message):
    method = message.get("method")
    mid = message.get("id")
    if mid is None:  # a notification
        return None
    if method == "initialize":
        result = {"protocolVersion": PROTOCOL, "capabilities": {"tools": {}},
                  "serverInfo": {"name": "panel-jobs", "version": "1.0"}}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "ping":
        result = {}
    elif method == "tools/call":
        params = message.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        if name not in {t["name"] for t in TOOLS}:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": "unknown tool"}}
        try:
            value = getattr(tools, name)(**args)
            result = {"content": [{"type": "text", "text": common.dumps(value)}]}
        except (ValueError, PermissionError, TypeError) as exc:
            result = {"isError": True, "content": [{"type": "text", "text": str(exc)[:500]}]}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "method not found"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main(stdin=sys.stdin, stdout=sys.stdout, store=None):
    tools = Tools(store or common.open_store())
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            reply = handle(tools, message)
        if reply is not None:
            stdout.write(json.dumps(reply) + "\n")
            stdout.flush()
    return 0


def hermes_schemas():
    """The same tools in the shape a Hermes plugin registers them."""
    return [{"name": t["name"], "description": t["description"], "parameters": t["inputSchema"]}
            for t in TOOLS]


def call(name, args, store=None):
    """One tool call; returns the text an MCP client would get. Used by the micah-jobs plugin."""
    reply = handle(Tools(store or common.open_store()),
                   {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                    "params": {"name": name, "arguments": args or {}}})
    if "error" in reply:
        return "Error: " + reply["error"]["message"]
    result = reply["result"]
    text = result["content"][0]["text"]
    return ("Error: " + text) if result.get("isError") else text


if __name__ == "__main__":
    if sys.argv[1:2] == ["--tools"]:
        print(json.dumps(hermes_schemas()))
        sys.exit(0)
    if sys.argv[1:2] == ["--call"] and len(sys.argv) > 2:
        try:
            args = json.loads(sys.stdin.read() or "{}")
        except ValueError:
            args = {}
        print(call(sys.argv[2], args if isinstance(args, dict) else {}))
        sys.exit(0)
    sys.exit(main())
