import pytest

from src.services.health import check_database, check_llm_status


class _BrokenSession:
    async def execute(self, *args, **kwargs):
        raise RuntimeError("connection refused")


@pytest.mark.asyncio
async def test_check_database_returns_false_when_query_fails():
    assert await check_database(_BrokenSession()) is False


def test_check_llm_status_reflects_configured_key(monkeypatch):
    monkeypatch.setattr("src.services.health.llm_api_key_configured", lambda: True)
    assert check_llm_status() == "online"

    monkeypatch.setattr("src.services.health.llm_api_key_configured", lambda: False)
    assert check_llm_status() == "missing_api_key"
