import json
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from pydantic import SecretStr
from app.main import app
from app.core.config import settings
from app.services.email import send_reset_email


def test_cron_rejects_missing_and_invalid_secret(monkeypatch):
    client = TestClient(app)
    run = MagicMock(return_value=2)
    monkeypatch.setattr("app.worker.run_once", run)
    monkeypatch.setattr(settings(), "cron_secret", None)
    assert client.get("/api/cron/recurring").status_code == 401
    monkeypatch.setattr(settings(), "cron_secret", SecretStr("test-cron-secret-only-1234567"))
    assert client.get("/api/cron/recurring").status_code == 401
    assert client.get("/api/cron/recurring", headers={"Authorization": "Bearer wrong"}).status_code == 401
    run.assert_not_called()
    response = client.get("/api/cron/recurring", headers={"Authorization": "Bearer test-cron-secret-only-1234567"})
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "created": 2}
    run.assert_called_once_with(strict=True)


def test_brevo_password_reset_payload(monkeypatch):
    monkeypatch.setattr(settings(), "brevo_api_key", SecretStr("test-api-key"))
    monkeypatch.setattr(settings(), "mail_from", "SmartSpend <sender@example.com>")
    mock = MagicMock()
    mock.return_value.__enter__.return_value.status = 201
    monkeypatch.setattr("app.services.email.urlopen", mock)
    send_reset_email("recipient@example.com", "example-token")
    request = mock.call_args.args[0]
    payload = json.loads(request.data)
    assert request.full_url == "https://api.brevo.com/v3/smtp/email"
    assert payload["sender"]["email"] == "sender@example.com"
    assert payload["to"] == [{"email": "recipient@example.com"}]
    assert "http://testserver/reset-password?token=example-token" in payload["textContent"]
