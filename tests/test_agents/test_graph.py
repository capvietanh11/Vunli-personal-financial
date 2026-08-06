import pytest

from src.agents.tools import finance_tools
from src.agents.tools.finance_tools import calculate, search_knowledge


def test_calculate_tool_basic_arithmetic():
    assert calculate.invoke("2 + 3 * 4") == "14"


def test_calculate_tool_rejects_unsafe_expression():
    result = calculate.invoke("__import__('os').system('echo hi')")
    assert result.startswith("Lỗi tính toán")


@pytest.mark.asyncio
async def test_search_knowledge_tool_cites_sources(monkeypatch):
    async def _fake_search(query, k=3):
        return [("Quỹ dự phòng khẩn cấp", "Nên để dành 3-6 tháng chi phí thiết yếu.")]

    monkeypatch.setattr(finance_tools, "search_knowledge_base", _fake_search)

    result = await search_knowledge.ainvoke({"query": "quỹ dự phòng nên để bao nhiêu"})
    assert "[Nguồn: Quỹ dự phòng khẩn cấp]" in result
    assert "3-6 tháng" in result


@pytest.mark.asyncio
async def test_search_knowledge_tool_no_results(monkeypatch):
    async def _fake_search(query, k=3):
        return []

    monkeypatch.setattr(finance_tools, "search_knowledge_base", _fake_search)

    result = await search_knowledge.ainvoke({"query": "đầu tư chứng khoán phái sinh"})
    assert "Không tìm thấy tài liệu" in result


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
