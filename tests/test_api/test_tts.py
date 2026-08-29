import httpx
import pytest
from sqlalchemy import select

from src.db.models import Subscription, SubscriptionTier


async def _set_tier(session_factory, tier: SubscriptionTier):
    async with session_factory() as session:
        sub = (await session.scalars(select(Subscription))).one()
        sub.tier = tier
        await session.commit()


@pytest.mark.asyncio
async def test_tts_does_not_reject_non_pro_tier(client_with_db, monkeypatch):
    # No real payment gateway exists (see src/services/quota.py's module docstring) --
    # check_voice_quota is a permanent no-op, so Plus (and Free) must get real audio
    # back too, not a 403.
    client, session_factory = client_with_db
    from src.api import tts as tts_module

    async def _fake_synthesize(text: str) -> bytes:
        return b"abc"

    monkeypatch.setattr(tts_module, "synthesize_speech", _fake_synthesize)
    await _set_tier(session_factory, SubscriptionTier.plus)

    r = await client.post("/api/v1/tts", json={"text": "Xin chào"})
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_tts_returns_audio_bytes(client_with_db, monkeypatch):
    client, _ = client_with_db
    from src.api import tts as tts_module

    async def _fake_synthesize(text: str) -> bytes:
        assert text == "Xin chào"
        return b"fake-mp3-bytes"

    monkeypatch.setattr(tts_module, "synthesize_speech", _fake_synthesize)

    r = await client.post("/api/v1/tts", json={"text": "Xin chào"})
    assert r.status_code == 200
    assert r.headers["content-type"] == "audio/mpeg"
    assert r.content == b"fake-mp3-bytes"


@pytest.mark.asyncio
async def test_tts_logs_agent_log_row(client_with_db, monkeypatch):
    client, session_factory = client_with_db
    from sqlalchemy import select

    from src.api import tts as tts_module
    from src.db.models import AgentLog

    async def _fake_synthesize(text: str) -> bytes:
        return b"abc"

    monkeypatch.setattr(tts_module, "synthesize_speech", _fake_synthesize)

    r = await client.post("/api/v1/tts", json={"text": "Tháng này bạn chi hơi nhiều đó"})
    assert r.status_code == 200

    async with session_factory() as session:
        rows = (await session.scalars(select(AgentLog).where(AgentLog.request_type == "tts"))).all()
    assert len(rows) == 1
    assert rows[0].tokens == len("Tháng này bạn chi hơi nhiều đó")


@pytest.mark.asyncio
async def test_tts_returns_502_on_synthesis_failure(client_with_db, monkeypatch):
    client, _ = client_with_db
    from src.api import tts as tts_module

    async def _fake_fail(text: str) -> bytes:
        raise httpx.HTTPStatusError("boom", request=httpx.Request("POST", "https://x"), response=httpx.Response(500))

    monkeypatch.setattr(tts_module, "synthesize_speech", _fake_fail)

    r = await client.post("/api/v1/tts", json={"text": "Xin chào"})
    assert r.status_code == 502


@pytest.mark.asyncio
async def test_tts_disabled_returns_503(client_with_db, monkeypatch):
    client, _ = client_with_db
    from src.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "tts_enabled", False)

    r = await client.post("/api/v1/tts", json={"text": "Xin chào"})
    assert r.status_code == 503


@pytest.mark.asyncio
async def test_tts_rejects_empty_text(client_with_db):
    client, _ = client_with_db
    r = await client.post("/api/v1/tts", json={"text": ""})
    assert r.status_code == 422
