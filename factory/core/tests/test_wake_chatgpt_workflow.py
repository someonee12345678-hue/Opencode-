"""The wake workflow is dispatch-only: it must never run on a schedule."""

from pathlib import Path

WORKFLOW = (
    Path(__file__).resolve().parents[3] / "runner" / "wake-chatgpt.yml"
)


def _text():
    return WORKFLOW.read_text(encoding="utf-8")


def test_workflow_is_dispatch_only_with_an_issue_input():
    text = _text()
    assert "workflow_dispatch:" in text
    assert "schedule:" not in text
    assert "issue:" in text


def test_workflow_runs_the_publisher_with_limited_permissions():
    text = _text()
    assert "python3 -m factory.chatgpt_wake" in text
    assert "contents: write" in text
    assert "pull-requests: write" in text
    assert "GH_TOKEN: ${{ github.token }}" in text
