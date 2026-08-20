import pytest

from src.config import get_settings
from src.services.web_research import _extract_grounded_response, research_finance_web


def _text_response(text: str, url: str = "https://example.gov.vn/finance") -> dict:
    return {
        "output": [
            {
                "type": "message",
                "content": [
                    {
                        "type": "output_text",
                        "text": text,
                        "annotations": [
                            {
                                "type": "url_citation",
                                "url": url,
                                "title": "Finance authority",
                                "start_index": 0,
                                "end_index": len(text),
                            }
                        ],
                    }
                ],
            }
        ]
    }


def _no_citation_response(text: str) -> dict:
    return {"output": [{"type": "message", "content": [{"type": "output_text", "text": text, "annotations": []}]}]}


@pytest.fixture(autouse=True)
def clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_research_finance_web_forces_tool_choice_on_every_attempt(monkeypatch):
    """This tool is only ever invoked for time-sensitive facts the model shouldn't
    answer from its own training data (per the agent's system prompt), so tool_choice
    is forced on every attempt — an unforced first attempt would just risk a plain
    untrusted answer with no citations, at the cost of a wasted ~8s round-trip."""
    monkeypatch.setenv("WEB_SEARCH_ENABLED", "true")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")

    calls: list[dict] = []

    class FakeResponses:
        async def create(self, **kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                return _no_citation_response("Cau tra loi khong co trich dan.")
            return _text_response("Lai suat cao nhat la 7.8%/nam.")

    class FakeClient:
        def __init__(self, api_key: str):
            self.responses = FakeResponses()

    async def _no_cache(query: str) -> None:
        return None

    async def _no_op_cache(result) -> None:
        return None

    monkeypatch.setattr("openai.AsyncOpenAI", FakeClient)
    monkeypatch.setattr("src.services.web_research._find_fresh_cache", _no_cache)
    monkeypatch.setattr("src.services.web_research._cache_result", _no_op_cache)

    result = await research_finance_web("lai suat ngan hang nao cao nhat", force_live=True)

    assert result.usable
    assert result.answer == "Lai suat cao nhat la 7.8%/nam."
    assert len(calls) == 2  # web_search_max_attempts default — single citation still usable
    assert calls[0]["tool_choice"] == {"type": "web_search_preview"}
    assert calls[1]["tool_choice"] == {"type": "web_search_preview"}
    assert calls[0]["tools"][0]["search_context_size"] == "medium"


@pytest.mark.asyncio
async def test_research_finance_web_respects_configured_max_attempts(monkeypatch):
    """web_search_max_attempts is a latency/depth tuning knob — lowering it should cap
    the number of OpenAI round-trips even when the result stays under-sourced."""
    monkeypatch.setenv("WEB_SEARCH_ENABLED", "true")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("WEB_SEARCH_MAX_ATTEMPTS", "1")

    calls: list[dict] = []

    class FakeResponses:
        async def create(self, **kwargs):
            calls.append(kwargs)
            return _text_response("Lai suat cao nhat la 7.8%/nam.")

    class FakeClient:
        def __init__(self, api_key: str):
            self.responses = FakeResponses()

    async def _no_cache(query: str) -> None:
        return None

    async def _no_op_cache(result) -> None:
        return None

    monkeypatch.setattr("openai.AsyncOpenAI", FakeClient)
    monkeypatch.setattr("src.services.web_research._find_fresh_cache", _no_cache)
    monkeypatch.setattr("src.services.web_research._cache_result", _no_op_cache)

    result = await research_finance_web("lai suat ngan hang nao cao nhat", force_live=True)

    assert result.usable
    assert len(calls) == 1  # capped even though only 1 citation was ever gathered


@pytest.mark.asyncio
async def test_research_finance_web_merges_citations_across_retries(monkeypatch):
    """A single call often grounds its answer in just one page even after browsing
    several. Citations from separate attempts should be merged (deduped by URL) so the
    final result reflects multiple independent sources instead of discarding earlier ones."""
    monkeypatch.setenv("WEB_SEARCH_ENABLED", "true")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")

    calls: list[dict] = []
    responses = [
        _text_response("Lai suat A la 7.8%/nam.", url="https://bank-a.example/rates"),
        _text_response("Lai suat B la 8.1%/nam.", url="https://bank-b.example/rates"),
    ]

    class FakeResponses:
        async def create(self, **kwargs):
            calls.append(kwargs)
            return responses[len(calls) - 1]

    class FakeClient:
        def __init__(self, api_key: str):
            self.responses = FakeResponses()

    async def _no_cache(query: str) -> None:
        return None

    async def _no_op_cache(result) -> None:
        return None

    monkeypatch.setattr("openai.AsyncOpenAI", FakeClient)
    monkeypatch.setattr("src.services.web_research._find_fresh_cache", _no_cache)
    monkeypatch.setattr("src.services.web_research._cache_result", _no_op_cache)

    result = await research_finance_web("lai suat ngan hang nao cao nhat", force_live=True)

    assert result.usable
    assert len(calls) == 2  # stops as soon as 2 distinct sources are gathered
    assert {c.url for c in result.citations} == {"https://bank-a.example/rates", "https://bank-b.example/rates"}


def test_extract_grounded_response_returns_citations_and_queries():
    response = {
        "output": [
            {"type": "web_search_call", "action": {"type": "search", "query": "quy du phong khan cap viet nam"}},
            {
                "type": "message",
                "content": [
                    {
                        "type": "output_text",
                        "text": "Quy du phong can uu tien chi phi thiet yeu.",
                        "annotations": [
                            {
                                "type": "url_citation",
                                "url": "https://example.gov.vn/finance",
                                "title": "Finance authority",
                                "start_index": 0,
                                "end_index": 14,
                            }
                        ],
                    }
                ],
            },
        ]
    }

    answer, citations, queries = _extract_grounded_response(response)

    assert answer == "Quy du phong can uu tien chi phi thiet yeu."
    assert queries == ["quy du phong khan cap viet nam"]
    assert len(citations) == 1
    assert citations[0].url == "https://example.gov.vn/finance"
    assert citations[0].source_tier == "official"


def test_extract_grounded_response_drops_unsafe_citation_urls():
    response = {
        "output": [
            {
                "type": "message",
                "content": [
                    {
                        "type": "output_text",
                        "text": "Untrusted social content.",
                        "annotations": [
                            {
                                "type": "url_citation",
                                "url": "https://www.reddit.com/r/finance",
                                "title": "Reddit",
                                "start_index": 0,
                                "end_index": 10,
                            }
                        ],
                    }
                ],
            }
        ]
    }

    _, citations, _ = _extract_grounded_response(response)

    assert citations == []
