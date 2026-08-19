import pytest

from src.config import get_settings
from src.services import knowledge_base


@pytest.mark.asyncio
async def test_search_returns_empty_when_index_missing(monkeypatch, tmp_path):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    monkeypatch.setenv("CHROMA_PERSIST_DIR", str(tmp_path / "does-not-exist"))
    get_settings.cache_clear()
    knowledge_base._get_vectorstore.cache_clear()

    results = await knowledge_base.search_knowledge_base("quỹ dự phòng khẩn cấp")
    assert results == []

    get_settings.cache_clear()
    knowledge_base._get_vectorstore.cache_clear()


@pytest.mark.asyncio
async def test_search_returns_empty_when_no_api_key(monkeypatch, tmp_path):
    persist_dir = tmp_path / "chroma"
    persist_dir.mkdir()
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setenv("CHROMA_PERSIST_DIR", str(persist_dir))
    get_settings.cache_clear()
    knowledge_base._get_vectorstore.cache_clear()

    results = await knowledge_base.search_knowledge_base("tiết kiệm")
    assert results == []

    get_settings.cache_clear()
    knowledge_base._get_vectorstore.cache_clear()


@pytest.mark.asyncio
async def test_search_fails_soft_when_query_errors(monkeypatch):
    class _BrokenStore:
        async def asimilarity_search_with_relevance_scores(self, query, k):
            raise RuntimeError("embedding API down")

    knowledge_base._get_vectorstore.cache_clear()
    monkeypatch.setattr(knowledge_base, "_get_vectorstore", lambda: _BrokenStore())

    results = await knowledge_base.search_knowledge_base("trả nợ")
    assert results == []


class _Doc:
    def __init__(self, title, content):
        self.metadata = {"title": title}
        self.page_content = content


@pytest.mark.asyncio
async def test_search_returns_title_content_pairs(monkeypatch):
    class _FakeStore:
        async def asimilarity_search_with_relevance_scores(self, query, k):
            return [(_Doc("Quỹ dự phòng khẩn cấp", "Nội dung mẫu"), 0.9)]

    knowledge_base._get_vectorstore.cache_clear()
    monkeypatch.setattr(knowledge_base, "_get_vectorstore", lambda: _FakeStore())

    results = await knowledge_base.search_knowledge_base("quỹ dự phòng", k=1)
    assert results == [("Quỹ dự phòng khẩn cấp", "Nội dung mẫu")]


@pytest.mark.asyncio
async def test_search_drops_candidates_below_relevance_threshold(monkeypatch):
    """A weak vector match shouldn't pad the result out to k — this is the code-level
    PostRAG gate: a genuine 'nothing relevant found' instead of a forced top-k."""
    settings = get_settings()

    class _FakeStore:
        async def asimilarity_search_with_relevance_scores(self, query, k):
            return [(_Doc("Không liên quan", "Nội dung không khớp"), settings.knowledge_base_relevance_threshold - 0.01)]

    knowledge_base._get_vectorstore.cache_clear()
    monkeypatch.setattr(knowledge_base, "_get_vectorstore", lambda: _FakeStore())

    results = await knowledge_base.search_knowledge_base("câu hỏi bất kỳ")
    assert results == []


@pytest.mark.asyncio
async def test_search_reranks_exact_lexical_match_above_higher_vector_score(monkeypatch):
    """A lower-vector-score doc containing the exact query term should be able to
    out-rank a higher-vector-score doc that doesn't, within the set of candidates that
    already cleared the relevance floor."""
    settings = get_settings()
    floor = settings.knowledge_base_relevance_threshold

    class _FakeStore:
        async def asimilarity_search_with_relevance_scores(self, query, k):
            return [
                (_Doc("Không khớp từ khóa", "Nội dung chung chung"), floor + 0.10),
                (_Doc("Khớp từ khóa chính xác", "avalanche snowball tra no"), floor + 0.01),
            ]

    knowledge_base._get_vectorstore.cache_clear()
    monkeypatch.setattr(knowledge_base, "_get_vectorstore", lambda: _FakeStore())

    results = await knowledge_base.search_knowledge_base("avalanche snowball", k=2)
    assert results[0][0] == "Khớp từ khóa chính xác"
