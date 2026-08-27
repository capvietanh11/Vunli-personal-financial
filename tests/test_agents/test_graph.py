import pytest

from src.agents.tools import finance_tools
from src.agents.tools.finance_tools import search_knowledge, simulate


def test_simulate_tool_basic_arithmetic():
    assert simulate.invoke("2 + 3 * 4") == "14"


def test_simulate_tool_rejects_unsafe_expression():
    result = simulate.invoke("__import__('os').system('echo hi')")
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


@pytest.mark.parametrize(
    "message",
    ["chào", "Chào", "hi", "Hello", "hey", "alo", "yo", "ê", "chào bạn", "Xin chào Vunli!", "hi vunli", "chào ai"],
)
def test_is_pure_smalltalk_true_for_pure_greetings(message):
    from src.agents.graph import is_pure_smalltalk

    assert is_pure_smalltalk(message, has_history=False) is True


@pytest.mark.parametrize(
    "message",
    [
        # Greeting word present but real financial content follows — the exact false-positive
        # bug class from the previously-reverted attempt (substring match instead of fullmatch).
        "chào, sao tôi bị trừ tiền",
        "chào bạn, tôi muốn xem ngân sách",
        "hi, tôi chi bao nhiêu tháng này",
        "alo có ai không, giúp tôi với",
        # No greeting at all.
        "tôi muốn xem ngân sách ăn uống",
        "",
        "   ",
    ],
)
def test_is_pure_smalltalk_false_when_message_has_real_content(message):
    from src.agents.graph import is_pure_smalltalk

    assert is_pure_smalltalk(message, has_history=False) is False


def test_is_pure_smalltalk_false_when_session_has_history():
    from src.agents.graph import is_pure_smalltalk

    # Same pure-greeting text that returns True on the first turn must return False once
    # the session already has history — smalltalk filtering only ever applies turn one.
    assert is_pure_smalltalk("chào", has_history=True) is False


def test_is_pure_smalltalk_false_when_message_too_long():
    from src.agents.graph import is_pure_smalltalk

    assert is_pure_smalltalk("chào" + "!" * 30, has_history=False) is False
