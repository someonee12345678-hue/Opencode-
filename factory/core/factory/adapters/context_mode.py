"""context-mode adapter: keep bulky tool output out of an agent's context.

context-mode (https://github.com/mksglu/context-mode, Elastic License 2.0)
is an external local tool installed separately from npm. This adapter
only speaks MCP to it over stdio: code runs next to the data on this
machine and only what the code prints comes back, and documents are
indexed on disk and searched instead of being re-read in full. None of
its code is vendored here.

Off by default: `context_mode_from_config` returns None unless the
`context_mode` config section sets `enabled` to true, and nothing else
in the factory calls this module unless a lane chooses to.
"""

import json
import select
import subprocess
import time


class ContextModeError(RuntimeError):
    """The context-mode server could not be run or answered with an error."""


class ContextModeAdapter:
    """A minimal MCP stdio client for one external context-mode server."""

    def __init__(self, command, timeout_seconds=120, cwd=None):
        if (
            not isinstance(command, list)
            or not command
            or any(not isinstance(part, str) or not part for part in command)
        ):
            raise ContextModeError(
                "context-mode command must be a non-empty list of strings"
            )
        self._command = list(command)
        self._timeout = timeout_seconds
        self._cwd = cwd

    # -- public tools -------------------------------------------------

    def execute(self, code, language="python", file=None, intent=None):
        """Run code beside the data; return only what it prints.

        `file` names a large local file the server exposes to the code
        through the CTX_FILE environment variable.
        """
        arguments = {"language": language, "code": code}
        if file is not None:
            arguments["file"] = file
        if intent is not None:
            arguments["intent"] = intent
        return self._call_tools([("ctx_execute", arguments)])[0]

    def index(self, path=None, content=None, source=None):
        """Store a file, folder or text so `search` can query it later."""
        arguments = {}
        if path is not None:
            arguments["path"] = path
        if content is not None:
            arguments["content"] = content
        if source is not None:
            arguments["source"] = source
        if "path" not in arguments and "content" not in arguments:
            raise ContextModeError("index needs a path or content")
        return self._call_tools([("ctx_index", arguments)])[0]

    def search(self, queries, source=None):
        """Search what `index` stored; return the matching excerpts."""
        arguments = {"queries": list(queries)}
        if source is not None:
            arguments["source"] = source
        return self._call_tools([("ctx_search", arguments)])[0]

    def query_document(self, path, queries, source=None):
        """Index a document and search it in one server session."""
        index_args = {"path": path}
        search_args = {"queries": list(queries)}
        if source is not None:
            index_args["source"] = source
            search_args["source"] = source
        indexed, found = self._call_tools(
            [("ctx_index", index_args), ("ctx_search", search_args)]
        )
        return indexed + "\n" + found

    # -- MCP over stdio -----------------------------------------------

    def _call_tools(self, calls):
        try:
            proc = subprocess.Popen(
                self._command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=self._cwd,
                text=True,
                bufsize=1,
            )
        except OSError as exc:
            raise ContextModeError(f"cannot start context-mode: {exc}") from exc
        deadline = time.monotonic() + self._timeout
        counter = [0]

        def send(obj):
            proc.stdin.write(json.dumps(obj) + "\n")
            proc.stdin.flush()

        def read_message():
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ContextModeError("context-mode server timed out")
                ready, _, _ = select.select([proc.stdout], [], [], remaining)
                if not ready:
                    raise ContextModeError("context-mode server timed out")
                line = proc.stdout.readline()
                if not line:
                    raise ContextModeError("context-mode server closed its output")
                try:
                    return json.loads(line)
                except json.JSONDecodeError:
                    continue

        def request(method, params):
            counter[0] += 1
            request_id = counter[0]
            send({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})
            while True:
                message = read_message()
                if message.get("id") == request_id:
                    return message
                if "method" in message and "id" in message:
                    send({"jsonrpc": "2.0", "id": message["id"], "result": {}})

        try:
            init = request(
                "initialize",
                {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "factory-context-mode", "version": "1.0"},
                },
            )
            if "error" in init:
                raise ContextModeError(f"context-mode initialize failed: {init['error']}")
            send({"jsonrpc": "2.0", "method": "notifications/initialized"})
            texts = []
            for tool_name, arguments in calls:
                response = request(
                    "tools/call", {"name": tool_name, "arguments": arguments}
                )
                if "error" in response:
                    raise ContextModeError(
                        f"context-mode {tool_name} failed: {response['error']}"
                    )
                result = response.get("result", {})
                text = "\n".join(
                    part.get("text", "")
                    for part in result.get("content", [])
                    if part.get("type") == "text"
                )
                if result.get("isError"):
                    raise ContextModeError(f"context-mode {tool_name} failed: {text}")
                texts.append(text)
            return texts
        finally:
            try:
                proc.stdin.close()
            except OSError:
                pass
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


def context_mode_from_config(config: dict):
    """Build the adapter from the `context_mode` config section.

    Returns None when the section is missing or `enabled` is not true:
    the adapter is off by default and stays off until the owner turns
    it on by hand.
    """
    section = config.get("context_mode", {})
    if not section.get("enabled"):
        return None
    return ContextModeAdapter(
        section.get("command", ["context-mode", "server", "--agent", "codex"]),
        timeout_seconds=section.get("timeout_seconds", 120),
        cwd=section.get("cwd"),
    )
