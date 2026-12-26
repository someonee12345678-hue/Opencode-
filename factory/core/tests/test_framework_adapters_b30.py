"""B30 part `adapters`: Pydantic AI and LangGraph plug in behind the
adapter layer only — licence recorded, off by default, no vendored
code, and a clean FrameworkUnavailable where a framework is absent.
The sample-job proof runs for real wherever a framework is installed
and is skipped (named, not failed) where it is not.
"""

import pytest

from factory.adapters.chatbot import MockChatbot
from factory.adapters.langgraph_lane import (
    LICENCE as LG_LICENCE,
    FrameworkUnavailable as LGUnavailable,
    LangGraphChatbot,
    langgraph_from_config,
)
from factory.adapters.pydantic_ai_lane import (
    LICENCE as PA_LICENCE,
    FrameworkUnavailable as PAUnavailable,
    PydanticAIChatbot,
    pydantic_ai_from_config,
)

SAMPLE_JOB = "Write a one-line Python function that adds two numbers."


def test_licences_checked_and_recorded():
    # Both read firsthand from the projects' own LICENSE files,
    # 2026-12-26: MIT, which allows this use.
    assert PA_LICENCE == "MIT"
    assert LG_LICENCE == "MIT"


def test_off_by_default():
    assert pydantic_ai_from_config({}) is None
    assert pydantic_ai_from_config({"framework_adapters": {}}) is None
    assert pydantic_ai_from_config(
        {"framework_adapters": {"pydantic_ai": {"enabled": False}}}) is None
    assert langgraph_from_config({}) is None
    assert langgraph_from_config(
        {"framework_adapters": {"langgraph": {"enabled": False}}}) is None


def test_enabled_constructs_without_importing_framework():
    assert isinstance(
        pydantic_ai_from_config(
            {"framework_adapters": {"pydantic_ai": {"enabled": True}}}),
        PydanticAIChatbot,
    )
    assert isinstance(
        langgraph_from_config(
            {"framework_adapters": {"langgraph": {"enabled": True}}}),
        LangGraphChatbot,
    )


def test_missing_framework_is_a_clean_error():
    try:
        import pydantic_ai  # noqa: F401
    except ImportError:
        with pytest.raises(PAUnavailable):
            PydanticAIChatbot().complete(SAMPLE_JOB)
    try:
        import langgraph  # noqa: F401
    except ImportError:
        with pytest.raises(LGUnavailable):
            LangGraphChatbot().complete(SAMPLE_JOB)


def test_pydantic_ai_sample_job():
    pytest.importorskip("pydantic_ai")
    adapter = PydanticAIChatbot()  # offline TestModel: zero tokens spent
    reply = adapter.complete(SAMPLE_JOB)
    assert isinstance(reply, str) and reply
    assert adapter.last_usage is not None
    assert adapter.last_usage["requests"] >= 1
    baseline = MockChatbot().complete(SAMPLE_JOB)
    assert baseline  # the same job without the adapter, for comparison


def test_langgraph_sample_job_and_approval_step():
    pytest.importorskip("langgraph")
    adapter = LangGraphChatbot()
    reply = adapter.complete(SAMPLE_JOB)
    assert reply == MockChatbot().complete(SAMPLE_JOB)
    assert adapter.last_run == {
        "approved": True, "output_chars": len(reply)}

    refusing = LangGraphChatbot(approver=lambda draft: False)
    stopped = refusing.complete(SAMPLE_JOB)
    assert stopped.startswith("APPROVAL REFUSED")
    assert refusing.last_run["approved"] is False
