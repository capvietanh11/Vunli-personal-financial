import pytest

from src.config import get_settings
from src.services.web_research import _citations_from_results, research_finance_web


def _tavily_result(url: str = "https://example.gov.vn/finance", title: str = "Finance authority", content: str = "Lai suat 7.8%/nam.") -> dict:
    return {"url": url, "title": title, "content": content, "score": 0.9}


class _FakeAIMessage:
    def __init__(self, content: str):
        self.content = content


class _FakeLLM:
    def __init__(self, answer: str):
        self._answer = answer

    def bind(self, **kwargs):
        return self

    async def ainvoke(self, messages):
        return _FakeAIMessage(self._answer)


@pytest.fixture(autouse=True)
def clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _patch_no_cache(monkeypatch):
    async def _no_cache(query: str) -> None:
        return None

    async def _no_op_cache(result) -> None:
        return None

    monkeypatch.setattr("src.services.web_research._find_fresh_cache", _no_cache)
    monkeypatch.setattr("src.services.web_research._cache_result", _no_op_cache)


@pytest.mark.asyncio
async def test_research_finance_web_searches_then_synthesizes(monkeypatch):
    monkeypatch.setenv("WEB_SEARCH_ENABLED", "true")
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-test")
    _patch_no_cache(monkeypatch)

    search_calls: list[dict] = []

    async def _fake_search(query, api_key, depth, max_results=5):
        search_calls.append({"query": query, "api_key": api_key, "depth": depth})
        return [
            _tavily_result("https://bank-a.example/rates", content="Lai suat A la 7.8%/nam."),
            _tavily_result("https://bank-b.example/rates", content="Lai suat B la 8.1%/nam."),
        ]

    monkeypatch.setattr("src.services.web_research._tavily_search", _fake_search)
    monkeypatch.setattr(
        "src.services.web_research.get_llm", lambda model=None: _FakeLLM("Lai suat cao nhat khoang 7.8-8.1%/nam.")
    )

    result = await research_finance_web("lai suat ngan hang nao cao nhat", force_live=True)

    assert result.usable
    assert result.answer == "Lai suat cao nhat khoang 7.8-8.1%/nam."
    assert len(search_calls) == 1  # 2 sources on first try — no retry needed
    assert search_calls[0]["api_key"] == "tvly-test"
    assert {c.url for c in result.citations} == {"https://bank-a.example/rates", "https://bank-b.example/rates"}


@pytest.mark.asyncio
async def test_research_finance_web_retries_when_undersourced(monkeypatch):
    monkeypatch.setenv("WEB_SEARCH_ENABLED", "true")
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-test")
    _patch_no_cache(monkeypatch)

    call_count = 0

    async def _fake_search(query, api_key, depth, max_results=5):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return [_tavily_result("https://bank-a.example/rates")]  # only 1 source
        return [
            _tavily_result("https://bank-a.example/rates"),
            _tavily_result("https://bank-b.example/rates"),
        ]

    monkeypatch.setattr("src.services.web_research._tavily_search", _fake_search)
    monkeypatch.setattr("src.services.web_research.get_llm", lambda model=None: _FakeLLM("Tong hop tu 2 nguon."))

    result = await research_finance_web("lai suat ngan hang nao cao nhat", force_live=True)

    assert result.usable
    assert call_count == 2  # default web_search_max_attempts


@pytest.mark.asyncio
async def test_research_finance_web_respects_configured_max_attempts(monkeypatch):
    monkeypatch.setenv("WEB_SEARCH_ENABLED", "true")
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-test")
    monkeypatch.setenv("WEB_SEARCH_MAX_ATTEMPTS", "1")
    _patch_no_cache(monkeypatch)

    call_count = 0

    async def _fake_search(query, api_key, depth, max_results=5):
        nonlocal call_count
        call_count += 1
        return [_tavily_result()]  # always under-sourced (1 result)

    monkeypatch.setattr("src.services.web_research._tavily_search", _fake_search)
    monkeypatch.setattr("src.services.web_research.get_llm", lambda model=None: _FakeLLM("Mot nguon duy nhat."))

    result = await research_finance_web("lai suat ngan hang nao cao nhat", force_live=True)

    assert call_count == 1  # capped even though still under-sourced
    assert result.usable  # 1 citation is still usable, just not ideal


@pytest.mark.asyncio
async def test_research_finance_web_no_results_is_a_miss(monkeypatch):
    monkeypatch.setenv("WEB_SEARCH_ENABLED", "true")
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-test")
    _patch_no_cache(monkeypatch)

    async def _fake_search(query, api_key, depth, max_results=5):
        return []

    monkeypatch.setattr("src.services.web_research._tavily_search", _fake_search)

    result = await research_finance_web("cau hoi khong co nguon nao", force_live=True)

    assert not result.usable
    assert result.error is not None


@pytest.mark.asyncio
async def test_research_finance_web_requires_tavily_key(monkeypatch):
    monkeypatch.setenv("WEB_SEARCH_ENABLED", "true")
    monkeypatch.setenv("TAVILY_API_KEY", "")

    result = await research_finance_web("lai suat ngan hang nao cao nhat")

    assert not result.usable
    assert result.cache_status == "disabled"


def test_citations_from_results_drops_unsafe_hosts():
    results = [_tavily_result("https://www.reddit.com/r/finance", title="Reddit")]

    citations = _citations_from_results(results)

    assert citations == []


def test_citations_from_results_classifies_source_tier():
    results = [_tavily_result("https://example.gov.vn/finance")]

    citations = _citations_from_results(results)

    assert len(citations) == 1
    assert citations[0].source_tier == "official"
    assert citations[0].cited_text == "Lai suat 7.8%/nam."
