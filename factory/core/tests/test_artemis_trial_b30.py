"""B30 part `android-test`: the Artemis trial package — a runner/
workflow that can only be dispatched by hand, keys only from
existing repository secrets, no Gemini key wired, three
plain-language steps, and a report that states plainly the live
trial stopped and which model it would need.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = REPO_ROOT / "runner" / "artemis-trial.yml"
REPORT = REPO_ROOT / "research" / "muse" / "B30_ARTEMIS_TRIAL_2026-12.md"


def test_workflow_is_manual_and_emulator_based():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "workflow_dispatch" in text
    assert "android-emulator-runner" in text
    assert "google/artemis" in text
    assert "push:" not in text and "schedule:" not in text


def test_workflow_keys_come_from_secrets_and_never_gemini():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "secrets.ANTHROPIC_API_KEY" in text
    assert "secrets.OPENAI_API_KEY" in text
    assert "GEMINI_API_KEY" not in text
    assert "GOOGLE_API_KEY" not in text


def test_workflow_has_three_plain_language_steps():
    text = WORKFLOW.read_text(encoding="utf-8")
    for step in (
        "find Battery and tell me the current level",
        "About phone and tell me the Android version",
        "search for Wi-Fi and tell me whether Wi-Fi is on",
    ):
        assert step in text


def test_report_states_stop_model_need_and_folder_agent_plan():
    text = REPORT.read_text(encoding="utf-8")
    assert "Apache License 2.0" in text
    assert "STOPPED" in text
    assert "ANTHROPIC_API_KEY" in text and "OPENAI_API_KEY" in text
    assert "Not measured" in text
    assert "Folder Agent" in text
    assert "START WATCHING" in text
