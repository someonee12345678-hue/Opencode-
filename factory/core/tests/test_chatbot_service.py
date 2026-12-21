"""The shared chatbot service: one layer under phone bridge and HTTP API."""

from factory.adapters.chatbot import MockChatbot, chatbot_from_config


def test_mock_service_is_deterministic():
    service = MockChatbot()
    first = service.complete("build a quote checker")
    second = service.complete("build a quote checker")
    assert first == second
    assert "PLAN:" in first
    assert "def solved" in first


def test_mock_service_fails_first_attempt_on_flaky():
    service = MockChatbot()
    reply = service.complete("fix the flaky parser")
    assert "raise" in reply

    retry = service.complete("fix the flaky parser fingerprint")
    assert "raise" not in retry


def test_factory_selects_mock_by_default(config):
    assert isinstance(
        chatbot_from_config(config),
        MockChatbot,
    )
