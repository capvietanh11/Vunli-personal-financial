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
