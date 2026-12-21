"""Call a configured MCP client tool."""

from panel.adapters.base import Adapter, result


class MCPClientAdapter(Adapter):
    def __init__(self, lane, ledger, *, client, tools):
        super().__init__(lane, ledger)
        self.client = client
        self.tools = dict(tools)

    def _run(self, job):
        tool = self.tools[job["kind"]]
        response = self.client.call_tool(tool, {"envelope": job})
        if not isinstance(response, dict) or response.get("isError"):
            raise ValueError("MCP tool failed")
        if "content" not in response:
            raise ValueError("invalid MCP result")
        return result(job, "done", output={"content": response["content"]})
