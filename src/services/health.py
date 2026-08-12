import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.services.llm import llm_api_key_configured

logger = logging.getLogger(__name__)


async def check_database(db: AsyncSession) -> bool:
    """Live DB connectivity check — a trivial round-trip query, not a schema check.
    Shared by /health and the admin stats endpoint so both report the same live state
    instead of a hardcoded 'online' string."""
    try:
        await db.execute(text("SELECT 1"))
        return True
    except Exception:
        logger.error("Database health check failed", exc_info=True)
        return False


def check_llm_status() -> str:
    """'online' if an API key is configured for the active LLM provider, else
    'missing_api_key' — same signal admin's AI Model status card has always shown,
    just centralized so /health can report it too."""
    return "online" if llm_api_key_configured() else "missing_api_key"
