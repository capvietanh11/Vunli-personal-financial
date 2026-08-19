import pytest

from src.db.models import Role, User, UserMemory


@pytest.mark.asyncio
async def test_list_memories_returns_own_only(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(User(id=2, full_name="Other", email="other@finmate.vn", password_hash="x", role=Role.user))
        session.add(UserMemory(user_id=1, content="Ăn chay"))
        session.add(UserMemory(user_id=2, content="Không phải của tôi"))
        await session.commit()

    r = await client.get("/api/v1/memories")
    assert r.status_code == 200
    contents = [m["content"] for m in r.json()]
    assert contents == ["Ăn chay"]


@pytest.mark.asyncio
async def test_delete_own_memory(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(UserMemory(id=1, user_id=1, content="Ăn chay"))
        await session.commit()

    r = await client.delete("/api/v1/memories/1")
    assert r.status_code == 204

    r = await client.get("/api/v1/memories")
    assert r.json() == []


@pytest.mark.asyncio
async def test_cannot_delete_another_users_memory(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(User(id=2, full_name="Other", email="other@finmate.vn", password_hash="x", role=Role.user))
        session.add(UserMemory(id=1, user_id=2, content="Không phải của tôi"))
        await session.commit()

    r = await client.delete("/api/v1/memories/1")
    assert r.status_code == 404

    async with session_factory() as session:
        assert await session.get(UserMemory, 1) is not None  # untouched


@pytest.mark.asyncio
async def test_delete_unknown_memory_404(client_with_db):
    client, _ = client_with_db
    r = await client.delete("/api/v1/memories/999")
    assert r.status_code == 404
