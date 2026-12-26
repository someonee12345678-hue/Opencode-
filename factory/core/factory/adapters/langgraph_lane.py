"""LangGraph behind the factory's adapter layer (B30 part `adapters`).

Our router, controller and adapter layer stay the core; frameworks
plug in behind them, never the other way round. This module wraps
LangGraph (https://github.com/langchain-ai/langgraph) as one more
`ChatbotService`, the same interface every other lane implements.

Licence checked firsthand 2026-12-26: MIT (Copyright LangChain,
Inc.), which allows this use. None of its code is vendored; the
framework is imported lazily at call time, so the factory runs
exactly as before wherever langgraph is not installed.

Off by default: `langgraph_from_config` returns None unless the
`framework_adapters.langgraph` config section sets `enabled` to
true, and nothing else in the factory calls this module unless a
lane chooses to.

The graph is the long-run shape the issue names: `draft` (an inner
chatbot does the work) -> `approve` (an approval step mid-run: the
run stops unless the approver says yes) -> `finalize`. The default
approver approves everything; a lane can pass its own — for example
one that escalates to a person. The inner chatbot defaults to the
offline mock, so the whole graph runs with zero credentials; the
factory's policy gate still decides what may be published, and this
adapter is never a DeepSeek-served lane, so the legal gate (nothing
legal to DeepSeek) is untouched.
"""

from .chatbot import ChatbotService, MockChatbot

LICENCE = "MIT"
LICENCE_SOURCE = "https://github.com/langchain-ai/langgraph/blob/main/LICENSE"


class FrameworkUnavailable(RuntimeError):
    """The framework is not installed in this environment."""


class LangGraphChatbot(ChatbotService):
    """A draft -> approve -> finalize LangGraph behind the chatbot interface."""

    def __init__(self, inner=None, approver=None):
        self._inner = inner or MockChatbot()
        self._approver = approver or (lambda draft: True)
        self.last_run = None

    def _build_graph(self):
        try:
            from langgraph.graph import END, START, StateGraph
            from typing_extensions import TypedDict
        except ImportError as exc:
            raise FrameworkUnavailable(
                "langgraph is not installed in this environment"
            ) from exc

        class State(TypedDict):
            prompt: str
            draft: str
            approved: bool
            output: str

        def draft(state):
            return {"draft": self._inner.complete(state["prompt"])}

        def approve(state):
            return {"approved": bool(self._approver(state["draft"]))}

        def finalize(state):
            if state["approved"]:
                return {"output": state["draft"]}
            return {"output": "APPROVAL REFUSED: the run stopped at the "
                              "mid-run approval step."}

        graph = StateGraph(State)
        graph.add_node("draft", draft)
        graph.add_node("approve", approve)
        graph.add_node("finalize", finalize)
        graph.add_edge(START, "draft")
        graph.add_edge("draft", "approve")
        graph.add_edge("approve", "finalize")
        graph.add_edge("finalize", END)
        return graph.compile()

    def complete(self, prompt: str) -> str:
        app = self._build_graph()
        final = app.invoke({"prompt": prompt, "draft": "",
                            "approved": False, "output": ""})
        self.last_run = {
            "approved": bool(final.get("approved")),
            "output_chars": len(final.get("output", "")),
        }
        return final["output"]


def langgraph_from_config(config: dict):
    """Build the adapter from `framework_adapters.langgraph`.

    Returns None when the section is missing or `enabled` is not
    true: the adapter is off by default and stays off until the
    owner turns it on by hand.
    """
    section = config.get("framework_adapters", {}).get("langgraph", {})
    if not section.get("enabled"):
        return None
    return LangGraphChatbot()
