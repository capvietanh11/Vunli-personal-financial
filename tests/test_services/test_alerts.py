import pytest
import pytest_asyncio
from sqlalchemy import select

from src.db.models import AgentLog, AgentStatus, AlertHistory, AuditLog, Role, SystemSetting, User
from src.services import alerts as alerts_module
from src.services.system_settings import (
    CHAT_DISABLED_REASON_COST_LIMIT,
    CHAT_DISABLED_REASON_KEY,
    CHAT_ENABLED_KEY,
    DAILY_COST_CIRCUIT_BREAKER_KEY,
    is_chat_enabled,
    set_setting,
)
from tests.conftest import make_test_session_factory


def _llm_status(value: str):
    """check_llm_status is now async (a real live provider ping, cached briefly — see
    src/services/health.py) — this builds an async stand-in returning a fixed value,
    since monkeypatch.setattr needs an actual coroutine function here, not a plain
    callable returning one."""
    async def _check() -> str:
        return value
    return _check


@pytest.fixture(autouse=True)
def _reset_active_alerts():
    """The dedupe state is a module-level set — reset around every test so tests
    don't leak firing/cleared state into each other."""
    alerts_module._active_alerts.clear()
    yield
    alerts_module._active_alerts.clear()


@pytest_asyncio.fixture
async def seeded_session_factory():
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        await session.commit()
    yield test_session_local
    await engine.dispose()


@pytest.fixture
def configured_alert_email(monkeypatch):
    settings = alerts_module.get_settings()
    monkeypatch.setattr(settings, "admin_alert_email", "ops@finmate.vn")
    return settings


async def _db_online(db=None) -> bool:
    return True


async def _db_offline(db=None) -> bool:
    return False


def _capture_sent(monkeypatch, sent: list[str]) -> None:
    async def _fake_send(subject: str, body: str) -> None:
        sent.append(subject)

    monkeypatch.setattr(alerts_module, "_send_alert_email", _fake_send)


@pytest.mark.asyncio
async def test_fires_on_missing_api_key(seeded_session_factory, configured_alert_email, monkeypatch):
    sent: list[str] = []
    monkeypatch.setattr(alerts_module, "check_database", _db_online)
    monkeypatch.setattr(alerts_module, "check_llm_status", _llm_status("missing_api_key"))
    _capture_sent(monkeypatch, sent)

    async with seeded_session_factory() as session:
        await alerts_module.check_and_send_alerts(session)

    assert any("API key" in s for s in sent)
    assert "missing_api_key" in alerts_module._active_alerts


@pytest.mark.asyncio
async def test_does_not_resend_while_still_breaching(seeded_session_factory, configured_alert_email, monkeypatch):
    sent: list[str] = []
    monkeypatch.setattr(alerts_module, "check_database", _db_online)
    monkeypatch.setattr(alerts_module, "check_llm_status", _llm_status("missing_api_key"))
    _capture_sent(monkeypatch, sent)

    async with seeded_session_factory() as session:
        await alerts_module.check_and_send_alerts(session)
        await alerts_module.check_and_send_alerts(session)
        await alerts_module.check_and_send_alerts(session)

    assert len(sent) == 1  # only the transition into breaching sends an email


@pytest.mark.asyncio
async def test_clears_and_can_refire_after_recovery(seeded_session_factory, configured_alert_email, monkeypatch):
    sent: list[str] = []
    monkeypatch.setattr(alerts_module, "check_database", _db_online)
    _capture_sent(monkeypatch, sent)

    monkeypatch.setattr(alerts_module, "check_llm_status", _llm_status("missing_api_key"))
    async with seeded_session_factory() as session:
        await alerts_module.check_and_send_alerts(session)
    assert len(sent) == 1

    monkeypatch.setattr(alerts_module, "check_llm_status", _llm_status("online"))
    async with seeded_session_factory() as session:
        await alerts_module.check_and_send_alerts(session)
    assert "missing_api_key" not in alerts_module._active_alerts

    monkeypatch.setattr(alerts_module, "check_llm_status", _llm_status("missing_api_key"))
    async with seeded_session_factory() as session:
        await alerts_module.check_and_send_alerts(session)
    assert len(sent) == 2  # fired again after recovering and breaching again


@pytest.mark.asyncio
async def test_database_offline_fires(seeded_session_factory, configured_alert_email, monkeypatch):
    sent: list[str] = []
    monkeypatch.setattr(alerts_module, "check_database", _db_offline)
    monkeypatch.setattr(alerts_module, "check_llm_status", _llm_status("online"))
    _capture_sent(monkeypatch, sent)

    async with seeded_session_factory() as session:
        await alerts_module.check_and_send_alerts(session)

    assert any("Database" in s for s in sent)


@pytest.mark.asyncio
async def test_error_rate_alert_fires_above_threshold(seeded_session_factory, configured_alert_email, monkeypatch):
    sent: list[str] = []
    monkeypatch.setattr(alerts_module, "check_database", _db_online)
    monkeypatch.setattr(alerts_module, "check_llm_status", _llm_status("online"))
    _capture_sent(monkeypatch, sent)
    monkeypatch.setattr(alerts_module.get_settings(), "error_rate_alert_threshold", 20.0)

    async with seeded_session_factory() as session:
        # 3 errors / 5 calls = 60% >= 20% threshold
        for _ in range(3):
            session.add(AgentLog(user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.error))
        for _ in range(2):
            session.add(AgentLog(user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.success))
        await session.commit()

        await alerts_module.check_and_send_alerts(session)

    assert any("lỗi" in s.lower() for s in sent)


@pytest.mark.asyncio
async def test_no_error_rate_alert_with_insufficient_data(seeded_session_factory, configured_alert_email, monkeypatch):
    sent: list[str] = []
    monkeypatch.setattr(alerts_module, "check_database", _db_online)
    monkeypatch.setattr(alerts_module, "check_llm_status", _llm_status("online"))
    _capture_sent(monkeypatch, sent)

    async with seeded_session_factory() as session:
        # Only 2 calls total — below the minimum sample size, must not fire regardless of rate.
        session.add(AgentLog(user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.error))
        session.add(AgentLog(user_id=1, request_type="chat", model="gemini-3.1-flash-lite", status=AgentStatus.error))
        await session.commit()

        await alerts_module.check_and_send_alerts(session)

    assert sent == []


@pytest.mark.asyncio
async def test_records_fired_history_row_on_transition(seeded_session_factory, configured_alert_email, monkeypatch):
    monkeypatch.setattr(alerts_module, "check_database", _db_offline)
    monkeypatch.setattr(alerts_module, "check_llm_status", _llm_status("online"))
    _capture_sent(monkeypatch, [])

    async with seeded_session_factory() as session:
        await alerts_module.check_and_send_alerts(session)
        # Still breaching on the next tick — must not write a second "fired" row.
        await alerts_module.check_and_send_alerts(session)

        rows = (await session.scalars(select(AlertHistory))).all()

    assert len(rows) == 1
    assert rows[0].key == "database_offline"
    assert rows[0].event == "fired"
    assert rows[0].status == "critical"


@pytest.mark.asyncio
async def test_records_cleared_history_row_on_recovery(seeded_session_factory, configured_alert_email, monkeypatch):
    monkeypatch.setattr(alerts_module, "check_database", _db_offline)
    monkeypatch.setattr(alerts_module, "check_llm_status", _llm_status("online"))
    _capture_sent(monkeypatch, [])

    async with seeded_session_factory() as session:
        await alerts_module.check_and_send_alerts(session)

    monkeypatch.setattr(alerts_module, "check_database", _db_online)
    async with seeded_session_factory() as session:
        await alerts_module.check_and_send_alerts(session)
        rows = (await session.scalars(select(AlertHistory).order_by(AlertHistory.id))).all()

    assert [r.event for r in rows] == ["fired", "cleared"]


@pytest.mark.asyncio
async def test_no_history_row_when_never_fired(seeded_session_factory, configured_alert_email, monkeypatch):
    """A condition that's normal from the start must not write a spurious 'cleared'
    row — only a real fired->cleared transition counts as history."""
    monkeypatch.setattr(alerts_module, "check_database", _db_online)
    monkeypatch.setattr(alerts_module, "check_llm_status", _llm_status("online"))
    _capture_sent(monkeypatch, [])

    async with seeded_session_factory() as session:
        await alerts_module.check_and_send_alerts(session)
        rows = (await session.scalars(select(AlertHistory))).all()

    assert rows == []


@pytest.mark.asyncio
async def test_no_email_attempt_when_admin_alert_email_unset(seeded_session_factory, monkeypatch):
    settings = alerts_module.get_settings()
    monkeypatch.setattr(settings, "admin_alert_email", "")
    monkeypatch.setattr(alerts_module, "check_database", _db_offline)
    monkeypatch.setattr(alerts_module, "check_llm_status", _llm_status("online"))

    called = []
    monkeypatch.setattr(alerts_module, "send_email_sync", lambda *a, **k: called.append(a))

    async with seeded_session_factory() as session:
        await alerts_module.check_and_send_alerts(session)

    assert called == []  # logs a warning instead of attempting to send
    assert "database_offline" in alerts_module._active_alerts


@pytest.mark.asyncio
async def test_cost_circuit_breaker_disables_chat_when_limit_exceeded(
    seeded_session_factory, configured_alert_email, monkeypatch
):
    monkeypatch.setattr(alerts_module, "check_database", _db_online)
    monkeypatch.setattr(alerts_module, "check_llm_status", _llm_status("online"))
    sent: list[str] = []
    _capture_sent(monkeypatch, sent)

    async with seeded_session_factory() as session:
        await set_setting(session, DAILY_COST_CIRCUIT_BREAKER_KEY, "5.0", updated_by_user_id=None)
        session.add(AgentLog(user_id=1, request_type="chat", model="gpt-4o-mini", status=AgentStatus.success, cost_usd=6.0))
        await session.commit()

        await alerts_module.check_and_send_alerts(session)

        assert await is_chat_enabled(session) is False
        reason_row = await session.get(SystemSetting, CHAT_DISABLED_REASON_KEY)
        assert reason_row.value == CHAT_DISABLED_REASON_COST_LIMIT
        audit = (await session.scalars(select(AuditLog).where(AuditLog.action.like("%Tự động tắt AI chat%")))).all()
        assert len(audit) == 1
        assert audit[0].actor_user_id is None

    assert any("TỰ ĐỘNG TẮT" in s for s in sent)


@pytest.mark.asyncio
async def test_cost_circuit_breaker_does_nothing_when_not_configured(
    seeded_session_factory, configured_alert_email, monkeypatch
):
    monkeypatch.setattr(alerts_module, "check_database", _db_online)
    monkeypatch.setattr(alerts_module, "check_llm_status", _llm_status("online"))
    _capture_sent(monkeypatch, [])

    async with seeded_session_factory() as session:
        # No DAILY_COST_CIRCUIT_BREAKER_KEY row at all — fail open, per every other
        # SystemSetting default in this codebase.
        session.add(AgentLog(user_id=1, request_type="chat", model="gpt-4o-mini", status=AgentStatus.success, cost_usd=999.0))
        await session.commit()

        await alerts_module.check_and_send_alerts(session)

        assert await is_chat_enabled(session) is True


@pytest.mark.asyncio
async def test_cost_circuit_breaker_does_not_refire_when_already_disabled(
    seeded_session_factory, configured_alert_email, monkeypatch
):
    monkeypatch.setattr(alerts_module, "check_database", _db_online)
    monkeypatch.setattr(alerts_module, "check_llm_status", _llm_status("online"))
    _capture_sent(monkeypatch, [])

    async with seeded_session_factory() as session:
        await set_setting(session, DAILY_COST_CIRCUIT_BREAKER_KEY, "5.0", updated_by_user_id=None)
        await set_setting(session, CHAT_ENABLED_KEY, "false", updated_by_user_id=1)  # e.g. an admin already disabled it
        session.add(AgentLog(user_id=1, request_type="chat", model="gpt-4o-mini", status=AgentStatus.success, cost_usd=6.0))
        await session.commit()

        await alerts_module.check_and_send_alerts(session)

        audit = (await session.scalars(select(AuditLog).where(AuditLog.action.like("%Tự động tắt AI chat%")))).all()
        assert audit == []  # never fired — chat was already off
