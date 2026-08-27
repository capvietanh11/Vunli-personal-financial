import time

import pytest

from src.api.routes import (
    _CHAT_MAINTENANCE_DETAIL,
    _CHAT_PROVIDER_DOWN_DETAIL,
    _resolve_chat_route,
)
from src.config import get_settings
from src.services import circuit_breaker as cb
from src.services.system_settings import (
    CHAT_DISABLED_REASON_COST_LIMIT,
    CHAT_DISABLED_REASON_KEY,
    CHAT_DISABLED_REASON_MANUAL,
    CHAT_ENABLED_KEY,
    set_setting,
)


@pytest.fixture(autouse=True)
def reset_state():
    cb.reset()
    get_settings.cache_clear()
    yield
    cb.reset()
    get_settings.cache_clear()


async def _disable_chat(session_factory, reason: str) -> None:
    async with session_factory() as session:
        await set_setting(session, CHAT_ENABLED_KEY, "false", updated_by_user_id=None)
        await set_setting(session, CHAT_DISABLED_REASON_KEY, reason, updated_by_user_id=None)
        await session.commit()


@pytest.mark.asyncio
async def test_manual_disable_always_blocks_regardless_of_fallback(client_with_db, monkeypatch):
    _, session_factory = client_with_db
    await _disable_chat(session_factory, CHAT_DISABLED_REASON_MANUAL)
    monkeypatch.setattr("src.api.routes.fallback_llm_configured", lambda: True)

    async with session_factory() as session:
        route = await _resolve_chat_route(session)
    assert route.blocked_detail == _CHAT_MAINTENANCE_DETAIL
    assert route.use_fallback is False
    assert route.is_primary_probe is False
    assert route.log_circuit_open is False


@pytest.mark.asyncio
async def test_cost_limit_disable_uses_fallback_when_configured(client_with_db, monkeypatch):
    _, session_factory = client_with_db
    await _disable_chat(session_factory, CHAT_DISABLED_REASON_COST_LIMIT)
    monkeypatch.setattr("src.api.routes.fallback_llm_configured", lambda: True)

    async with session_factory() as session:
        route = await _resolve_chat_route(session)
    assert route.blocked_detail is None
    assert route.use_fallback is True
    assert route.is_primary_probe is False


@pytest.mark.asyncio
async def test_cost_limit_disable_blocks_when_no_fallback_configured(client_with_db, monkeypatch):
    _, session_factory = client_with_db
    await _disable_chat(session_factory, CHAT_DISABLED_REASON_COST_LIMIT)
    monkeypatch.setattr("src.api.routes.fallback_llm_configured", lambda: False)

    async with session_factory() as session:
        route = await _resolve_chat_route(session)
    assert route.blocked_detail == _CHAT_MAINTENANCE_DETAIL
    assert route.use_fallback is False


@pytest.mark.asyncio
async def test_closed_circuit_uses_primary(client_with_db):
    _, session_factory = client_with_db
    async with session_factory() as session:
        route = await _resolve_chat_route(session)
    assert route.blocked_detail is None
    assert route.use_fallback is False
    assert route.is_primary_probe is True


@pytest.mark.asyncio
async def test_open_circuit_uses_fallback_when_configured(client_with_db, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "circuit_breaker_failure_threshold", 1)
    cb.record_failure("timeout")
    assert cb.circuit_state() == cb.CircuitState.open
    monkeypatch.setattr("src.api.routes.fallback_llm_configured", lambda: True)

    _, session_factory = client_with_db
    async with session_factory() as session:
        route = await _resolve_chat_route(session)
    assert route.blocked_detail is None
    assert route.use_fallback is True
    assert route.is_primary_probe is False


@pytest.mark.asyncio
async def test_open_circuit_blocks_when_no_fallback_configured(client_with_db, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "circuit_breaker_failure_threshold", 1)
    cb.record_failure("timeout")
    assert cb.circuit_state() == cb.CircuitState.open
    monkeypatch.setattr("src.api.routes.fallback_llm_configured", lambda: False)

    _, session_factory = client_with_db
    async with session_factory() as session:
        route = await _resolve_chat_route(session)
    assert route.blocked_detail == _CHAT_PROVIDER_DOWN_DETAIL
    assert route.log_circuit_open is True
    assert route.use_fallback is False


@pytest.mark.asyncio
async def test_half_open_probe_winner_uses_primary(client_with_db, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "circuit_breaker_failure_threshold", 1)
    monkeypatch.setattr(settings, "circuit_breaker_cooldown_seconds", 0.01)
    cb.record_failure("timeout")
    time.sleep(0.05)
    assert cb.circuit_state() == cb.CircuitState.half_open

    _, session_factory = client_with_db
    async with session_factory() as session:
        route = await _resolve_chat_route(session)
    assert route.blocked_detail is None
    assert route.use_fallback is False
    assert route.is_primary_probe is True


@pytest.mark.asyncio
async def test_half_open_probe_loser_uses_fallback_when_configured(client_with_db, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "circuit_breaker_failure_threshold", 1)
    monkeypatch.setattr(settings, "circuit_breaker_cooldown_seconds", 0.01)
    cb.record_failure("timeout")
    time.sleep(0.05)
    assert cb.circuit_state() == cb.CircuitState.half_open
    cb.should_allow_request()  # consume the one probe slot
    monkeypatch.setattr("src.api.routes.fallback_llm_configured", lambda: True)

    _, session_factory = client_with_db
    async with session_factory() as session:
        route = await _resolve_chat_route(session)
    assert route.blocked_detail is None
    assert route.use_fallback is True
    assert route.is_primary_probe is False
