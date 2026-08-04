import pytest

from src.agents.tools.finance_tools import calculate


def test_calculate_tool_basic_arithmetic():
    assert calculate.invoke("2 + 3 * 4") == "14"


def test_calculate_tool_rejects_unsafe_expression():
    result = calculate.invoke("__import__('os').system('echo hi')")
    assert result.startswith("Lỗi tính toán")


def test_get_agent_requires_api_key(monkeypatch):
    from src.agents.graph import get_agent
    from src.config import get_settings

    monkeypatch.setenv("LLM_PROVIDER", "google")
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    get_settings.cache_clear()
    get_agent.cache_clear()

    with pytest.raises(Exception):
        get_agent()

    get_settings.cache_clear()
    get_agent.cache_clear()
