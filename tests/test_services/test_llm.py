import httpx
import openai
import pytest

from src.config import get_settings
from src.services import llm


@pytest.fixture(autouse=True)
def clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_compatible_provider_uses_its_own_model_and_key(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai_compatible")
    monkeypatch.setenv("OPENAI_COMPATIBLE_BASE_URL", "https://gateway.example/v1")
    monkeypatch.setenv("OPENAI_COMPATIBLE_API_KEY", "test-compatible-key")
    monkeypatch.setenv("OPENAI_COMPATIBLE_MODEL", "gateway-chat-model")
    monkeypatch.setenv("MODEL_NAME", "unused-default-model")

    assert llm.llm_api_key_configured() is True
    assert llm.resolved_llm_model_name() == "gateway-chat-model"


def test_compatible_provider_requires_base_url_and_key(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai_compatible")
    monkeypatch.setenv("OPENAI_COMPATIBLE_BASE_URL", "")
    monkeypatch.setenv("OPENAI_COMPATIBLE_API_KEY", "test-compatible-key")

    assert llm.llm_api_key_configured() is False


def test_compatible_embedding_requires_base_url_and_key(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "openai_compatible")
    monkeypatch.setenv("OPENAI_COMPATIBLE_BASE_URL", "https://gateway.example/v1")
    monkeypatch.setenv("OPENAI_COMPATIBLE_API_KEY", "test-compatible-key")

    from src.services.knowledge_base import embedding_api_key_configured

    assert embedding_api_key_configured() is True


def test_get_llm_applies_output_and_timeout_caps_for_openai(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("LLM_MAX_OUTPUT_TOKENS", "500")
    monkeypatch.setenv("LLM_REQUEST_TIMEOUT_SECONDS", "12")

    client = llm.get_llm()
    assert client.max_tokens == 500
    assert client.request_timeout == 12.0


def test_get_llm_applies_output_and_timeout_caps_for_openai_compatible(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai_compatible")
    monkeypatch.setenv("OPENAI_COMPATIBLE_BASE_URL", "https://gateway.example/v1")
    monkeypatch.setenv("OPENAI_COMPATIBLE_API_KEY", "test-compatible-key")
    monkeypatch.setenv("LLM_MAX_OUTPUT_TOKENS", "500")
    monkeypatch.setenv("LLM_REQUEST_TIMEOUT_SECONDS", "12")

    client = llm.get_llm()
    assert client.max_tokens == 500
    assert client.request_timeout == 12.0


def test_get_llm_applies_output_and_timeout_caps_for_google(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "google")
    monkeypatch.setenv("GOOGLE_API_KEY", "test-google-key")
    monkeypatch.setenv("LLM_MAX_OUTPUT_TOKENS", "500")
    monkeypatch.setenv("LLM_REQUEST_TIMEOUT_SECONDS", "12")

    client = llm.get_llm()
    assert client.max_output_tokens == 500
    assert client.timeout == 12.0


_FAKE_REQUEST = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")


def _response(status: int) -> httpx.Response:
    return httpx.Response(status, request=_FAKE_REQUEST)


def test_classify_llm_error_rate_limit():
    exc = openai.RateLimitError("rate limited", response=_response(429), body=None)
    assert llm.classify_llm_error(exc) == "rate_limit"


def test_classify_llm_error_timeout():
    exc = openai.APITimeoutError(request=_FAKE_REQUEST)
    assert llm.classify_llm_error(exc) == "timeout"


def test_classify_llm_error_auth():
    exc = openai.AuthenticationError("bad key", response=_response(401), body=None)
    assert llm.classify_llm_error(exc) == "auth"


def test_classify_llm_error_connection_failure_is_provider_unavailable():
    # The strongest single signal of a full outage — the request never even got a
    # response back from the provider.
    exc = openai.APIConnectionError(message="connection failed", request=_FAKE_REQUEST)
    assert llm.classify_llm_error(exc) == "provider_unavailable"


def test_classify_llm_error_internal_server_error_is_provider_unavailable():
    exc = openai.InternalServerError("server error", response=_response(500), body=None)
    assert llm.classify_llm_error(exc) == "provider_unavailable"


def test_classify_llm_error_other_api_error_falls_back_to_provider_error():
    exc = openai.BadRequestError("bad request", response=_response(400), body=None)
    assert llm.classify_llm_error(exc) == "provider_error"


def test_classify_llm_error_non_provider_exception_returns_none():
    # A bug in our own code (e.g. a KeyError) must not be mislabeled as a provider issue.
    assert llm.classify_llm_error(ValueError("something in our own code broke")) is None
