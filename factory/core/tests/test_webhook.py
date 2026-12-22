"""Mock phone flow: webhook validation and event deduplication."""

import json

import pytest

from factory.server import FactoryApp


@pytest.fixture
def app(config):
    return FactoryApp(config)


def headers(event="evt-1", secret="test-secret"):
    return {
        "X-Factory-Signature": secret,
        "X-Event-Id": event,
    }


def test_webhook_accepts_new_event(app):
    code, payload = app.webhook(
        headers(),
        json.dumps({"text": "a job"}).encode(),
    )
    assert code == 202
    assert payload["position"] == 1
    assert payload["eta_seconds"] > 0


def test_webhook_rejects_bad_signature(app):
    code, _ = app.webhook(
        headers(secret="wrong"),
        b'{"text": "x"}',
    )
    assert code == 401


def test_webhook_uses_configured_environment_secret(app, config, monkeypatch):
    config["telephony"]["secret_env"] = "FACTORY_TEST_WEBHOOK_SECRET"
    monkeypatch.delenv("FACTORY_TEST_WEBHOOK_SECRET", raising=False)
    assert app.webhook(
        headers(secret="test-secret"),
        b'{"text": "x"}',
    )[0] == 401
    monkeypatch.setenv("FACTORY_TEST_WEBHOOK_SECRET", "test-secret")
    assert app.webhook(
        headers(event="env-secret"),
        b'{"text": "x"}',
    )[0] == 202


def test_webhook_rejects_missing_event_id(app):
    code, _ = app.webhook(
        {"X-Factory-Signature": "test-secret"},
        b'{"text": "x"}',
    )
    assert code == 400


def test_webhook_rejects_malformed_payload(app):
    code, _ = app.webhook(headers(), b"not json")
    assert code == 400


def test_malformed_payload_does_not_consume_event_id(app):
    code, _ = app.webhook(headers("retry-after-error"), b"not json")
    assert code == 400
    code, _ = app.webhook(
        headers("retry-after-error"),
        json.dumps({"text": "valid now"}).encode(),
    )
    assert code == 202


def test_webhook_deduplicates_events(app):
    first_code, _ = app.webhook(
        headers(),
        json.dumps({"text": "a"}).encode(),
    )
    second_code, payload = app.webhook(
        headers(),
        json.dumps({"text": "a"}).encode(),
    )
    assert first_code == 202
    assert second_code == 409
    assert "duplicate" in payload["error"]


def test_webhook_deduplicates_across_factory_restarts(config):
    first = FactoryApp(config)
    second = FactoryApp(config)
    assert first.webhook(headers(), b'{"text": "a"}')[0] == 202
    assert second.webhook(headers(), b'{"text": "a"}')[0] == 409


def test_queue_status_reports_depth(app):
    app.webhook(
        headers("e1"),
        json.dumps({"text": "a"}).encode(),
    )
    app.webhook(
        headers("e2"),
        json.dumps({"text": "b"}).encode(),
    )
    code, payload = app.queue_status()
    assert code == 200
    assert payload["depth"] == 2
