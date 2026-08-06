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
        async def asimilarity_search(self, query, k):
            raise RuntimeError("embedding API down")

    knowledge_base._get_vectorstore.cache_clear()
    monkeypatch.setattr(knowledge_base, "_get_vectorstore", lambda: _BrokenStore())

    results = await knowledge_base.search_knowledge_base("trả nợ")
    assert results == []


@pytest.mark.asyncio
async def test_search_returns_title_content_pairs(monkeypatch):
    class _Doc:
        def __init__(self, title, content):
            self.metadata = {"title": title}
            self.page_content = content

    class _FakeStore:
        async def asimilarity_search(self, query, k):
            return [_Doc("Quỹ dự phòng khẩn cấp", "Nội dung mẫu")][:k]

    knowledge_base._get_vectorstore.cache_clear()
    monkeypatch.setattr(knowledge_base, "_get_vectorstore", lambda: _FakeStore())

    results = await knowledge_base.search_knowledge_base("quỹ dự phòng", k=1)
    assert results == [("Quỹ dự phòng khẩn cấp", "Nội dung mẫu")]
