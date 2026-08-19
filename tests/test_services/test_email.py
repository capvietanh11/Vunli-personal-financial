import httpx
import pytest

from src.config import get_settings
from src.services import email as email_module


def _clear_settings_cache():
    get_settings.cache_clear()


def test_send_email_uses_smtp_by_default(monkeypatch):
    monkeypatch.setenv("EMAIL_PROVIDER", "smtp")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "noreply@example.com")
    _clear_settings_cache()

    called = {}

    class _FakeSMTP:
        def __init__(self, host, port, timeout=None):
            called["host"] = host
            called["port"] = port

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self):
            pass

        def login(self, username, password):
            pass

        def send_message(self, message):
            called["subject"] = message["Subject"]

    monkeypatch.setattr(email_module.smtplib, "SMTP", _FakeSMTP)

    email_module.send_email_sync("user@test.vn", "Chào", "Nội dung")

    assert called["host"] == "smtp.example.com"
    assert called["subject"] == "Chào"
    _clear_settings_cache()


def test_send_email_raises_when_smtp_not_configured(monkeypatch):
    monkeypatch.setenv("EMAIL_PROVIDER", "smtp")
    monkeypatch.setenv("SMTP_HOST", "")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "")
    _clear_settings_cache()

    with pytest.raises(RuntimeError):
        email_module.send_email_sync("user@test.vn", "Chào", "Nội dung")

    _clear_settings_cache()


def test_send_email_uses_resend_http_api(monkeypatch):
    monkeypatch.setenv("EMAIL_PROVIDER", "resend")
    monkeypatch.setenv("RESEND_API_KEY", "re_test_key")
    monkeypatch.setenv("RESEND_FROM_EMAIL", "onboarding@resend.dev")
    _clear_settings_cache()

    captured = {}

    def _fake_post(url, headers=None, json=None, timeout=None):
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        return httpx.Response(200, json={"id": "abc"}, request=httpx.Request("POST", url))

    monkeypatch.setattr(email_module.httpx, "post", _fake_post)

    email_module.send_email_sync("user@test.vn", "Chào", "Nội dung")

    assert captured["url"] == email_module.RESEND_API_URL
    assert captured["headers"]["Authorization"] == "Bearer re_test_key"
    assert captured["json"]["to"] == ["user@test.vn"]
    assert captured["json"]["from"] == "onboarding@resend.dev"
    _clear_settings_cache()


def test_send_email_raises_when_resend_not_configured(monkeypatch):
    monkeypatch.setenv("EMAIL_PROVIDER", "resend")
    monkeypatch.setenv("RESEND_API_KEY", "")
    _clear_settings_cache()

    with pytest.raises(RuntimeError):
        email_module.send_email_sync("user@test.vn", "Chào", "Nội dung")

    _clear_settings_cache()


def test_send_email_raises_on_resend_error_response(monkeypatch):
    monkeypatch.setenv("EMAIL_PROVIDER", "resend")
    monkeypatch.setenv("RESEND_API_KEY", "re_test_key")
    monkeypatch.setenv("RESEND_FROM_EMAIL", "onboarding@resend.dev")
    _clear_settings_cache()

    def _fake_post(url, headers=None, json=None, timeout=None):
        return httpx.Response(401, json={"message": "invalid key"}, request=httpx.Request("POST", url))

    monkeypatch.setattr(email_module.httpx, "post", _fake_post)

    with pytest.raises(httpx.HTTPStatusError):
        email_module.send_email_sync("user@test.vn", "Chào", "Nội dung")

    _clear_settings_cache()
