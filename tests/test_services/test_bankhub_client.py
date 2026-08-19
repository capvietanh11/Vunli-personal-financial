import httpx
import pytest

from src.config import get_settings
from src.services import bankhub_client

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def _bankhub_client_settings(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "sepay_bankhub_client_id", "test-client-id")
    monkeypatch.setattr(settings, "sepay_bankhub_client_secret", "test-client-secret")
    monkeypatch.setattr(settings, "sepay_bankhub_base_url", "https://bankhub-api-sandbox.sepay.vn")
    bankhub_client._cached_token = None
    bankhub_client._cached_token_expires_at = 0.0
    yield
    bankhub_client._cached_token = None
    bankhub_client._cached_token_expires_at = 0.0


def _mock_post(monkeypatch, status_code: int, json_body: dict):
    async def _fake_post(self, url, headers=None, json=None, params=None):
        request = httpx.Request("POST", url)
        return httpx.Response(status_code, json=json_body, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)


class TestGetAccessToken:
    async def test_accepts_201_created_as_success(self, monkeypatch):
        """Regression test: SePay Bank Hub's real /v1/token endpoint returns HTTP 201
        (not 200) on success — a naive `!= 200` check treats a valid token as an error."""
        _mock_post(monkeypatch, 201, {"code": 201, "access_token": "tok-abc", "ttl": 60000})
        token = await bankhub_client._get_access_token()
        assert token == "tok-abc"

    async def test_rejects_actual_error_status(self, monkeypatch):
        _mock_post(monkeypatch, 401, {"code": 401, "message": "invalid client credentials"})
        with pytest.raises(bankhub_client.BankHubApiError):
            await bankhub_client._get_access_token()

    async def test_missing_credentials_raises_before_any_request(self, monkeypatch):
        settings = get_settings()
        monkeypatch.setattr(settings, "sepay_bankhub_client_id", "")
        with pytest.raises(bankhub_client.BankHubApiError, match="not configured"):
            await bankhub_client._get_access_token()
