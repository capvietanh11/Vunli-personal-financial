from datetime import UTC, datetime, timedelta

import pytest

from src.db.models import AgentLog
from src.services import health as health_module
from src.services.health import check_database, check_llm_status, latency_percentile, recent_agent_latencies_ms


class _BrokenSession:
    async def execute(self, *args, **kwargs):
        raise RuntimeError("connection refused")


@pytest.mark.asyncio
async def test_check_database_returns_false_when_query_fails():
    assert await check_database(_BrokenSession()) is False


def test_latency_percentile_empty_list_returns_none():
    assert latency_percentile([], 0.95) is None


def test_latency_percentile_interpolates():
    values = sorted([100, 200, 300, 400, 500])
    assert latency_percentile(values, 0.50) == 300


@pytest.mark.asyncio
async def test_recent_agent_latencies_ms_excludes_calls_outside_the_window(client_with_db, monkeypatch):
    """The whole point of switching from 'last 100 calls' to a time window: an old
    latency value must not count toward "recent" no matter how few rows exist since,
    or it's not actually measuring anything close to "right now"."""
    _, session_factory = client_with_db
    monkeypatch.setattr(health_module.get_settings(), "latency_window_minutes", 30)

    now = datetime.now(UTC).replace(tzinfo=None)
    async with session_factory() as session:
        session.add(AgentLog(request_type="chat", model="gpt-4o-mini", latency_ms=100, created_at=now))
        session.add(
            AgentLog(
                request_type="chat", model="gpt-4o-mini", latency_ms=9999,
                created_at=now - timedelta(minutes=45),  # outside the 30-minute window
            )
        )
        await session.commit()

    async with session_factory() as session:
        values = await recent_agent_latencies_ms(session)
    assert values == [100]


class _FakeSettings:
    def __init__(self, llm_provider: str = "openai"):
        self.llm_provider = llm_provider
        self.openai_api_key = "sk-test"
        self.openai_compatible_api_key = ""
        self.openai_compatible_base_url = ""


@pytest.fixture(autouse=True)
def _reset_llm_health_cache():
    """The live-check result is cached in a module-level global (see
    _LLM_LIVE_CHECK_CACHE_SECONDS in health.py) — reset it around every test so one
    test's cached result can't leak into the next."""
    health_module._llm_live_check_cache = None
    yield
    health_module._llm_live_check_cache = None


@pytest.mark.asyncio
async def test_check_llm_status_missing_api_key_skips_live_check(monkeypatch):
    monkeypatch.setattr(health_module, "llm_api_key_configured", lambda: False)

    async def _should_not_be_called():
        raise AssertionError("live check must not run when no key is configured")

    monkeypatch.setattr(health_module, "_live_check_openai_family", _should_not_be_called)
    assert await check_llm_status() == "missing_api_key"


@pytest.mark.asyncio
async def test_check_llm_status_google_provider_skips_live_check(monkeypatch):
    # "google" isn't the provider actually deployed and its live-check hasn't been
    # verified, so it keeps the old key-only signal rather than guessing.
    monkeypatch.setattr(health_module, "llm_api_key_configured", lambda: True)
    monkeypatch.setattr(health_module, "get_settings", lambda: _FakeSettings(llm_provider="google"))

    async def _should_not_be_called():
        raise AssertionError("live check isn't implemented for the google provider")

    monkeypatch.setattr(health_module, "_live_check_openai_family", _should_not_be_called)
    assert await check_llm_status() == "online"


@pytest.mark.asyncio
async def test_check_llm_status_reflects_live_check_result(monkeypatch):
    monkeypatch.setattr(health_module, "llm_api_key_configured", lambda: True)
    monkeypatch.setattr(health_module, "get_settings", lambda: _FakeSettings(llm_provider="openai"))

    async def _offline():
        return "offline"

    monkeypatch.setattr(health_module, "_live_check_openai_family", _offline)
    assert await check_llm_status() == "offline"


@pytest.mark.asyncio
async def test_check_llm_status_caches_live_check_briefly(monkeypatch):
    monkeypatch.setattr(health_module, "llm_api_key_configured", lambda: True)
    monkeypatch.setattr(health_module, "get_settings", lambda: _FakeSettings(llm_provider="openai"))

    call_count = 0

    async def _online():
        nonlocal call_count
        call_count += 1
        return "online"

    monkeypatch.setattr(health_module, "_live_check_openai_family", _online)

    assert await check_llm_status() == "online"
    assert await check_llm_status() == "online"
    assert call_count == 1  # second call served from the cache, no second live ping
