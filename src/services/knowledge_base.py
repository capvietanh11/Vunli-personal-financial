"""Retrieval over a small, real, git-tracked corpus of budgeting knowledge docs
(`knowledge_base/*.md`) — used to ground the agent's general financial-advice
answers instead of letting the model answer from unverified parametric knowledge.
The persisted Chroma index (`Settings.chroma_persist_dir`) is gitignored and
rebuilt from the source docs by `scripts/ingest_knowledge.py`.

Fails soft throughout: no index built yet, no API key, or any embedding/query
error just yields no results rather than breaking the chat turn."""

import logging
from functools import lru_cache

from src.config import get_settings

logger = logging.getLogger(__name__)

COLLECTION_NAME = "finance_knowledge"


def _embeddings():
    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    settings = get_settings()
    return GoogleGenerativeAIEmbeddings(model=settings.embedding_model_name, google_api_key=settings.google_api_key)


@lru_cache
def _get_vectorstore():
    import os

    settings = get_settings()
    if not settings.google_api_key or not os.path.isdir(settings.chroma_persist_dir):
        return None

    from langchain_chroma import Chroma

    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=_embeddings(),
        persist_directory=settings.chroma_persist_dir,
    )


async def search_knowledge_base(query: str, k: int = 3) -> list[tuple[str, str]]:
    """Returns up to k (title, content) pairs, most relevant first. Empty list if the
    index isn't built, no API key is configured, or the query fails for any reason."""
    store = _get_vectorstore()
    if store is None:
        return []

    try:
        docs = await store.asimilarity_search(query, k=k)
    except Exception:
        logger.warning("Knowledge base search failed; returning no results", exc_info=True)
        return []

    return [(d.metadata.get("title", "Không rõ nguồn"), d.page_content) for d in docs]
