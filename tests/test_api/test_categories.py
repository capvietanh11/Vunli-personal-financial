import pytest

from src.db.models import Category, Role, TxType, User


@pytest.mark.asyncio
async def test_list_categories_includes_global_and_own_personal_only(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(User(id=2, full_name="Other", email="other@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(user_id=1, name="Trả nợ/mượn bạn bè", icon="🤝", color="#000", type=TxType.chi, is_default=False))
        session.add(Category(user_id=2, name="Danh mục của người khác", icon="🔒", color="#000", type=TxType.chi, is_default=False))
        await session.commit()

    r = await client.get("/api/v1/categories")
    assert r.status_code == 200
    names = {c["name"] for c in r.json()}
    assert "Ăn uống" in names  # global
    assert "Trả nợ/mượn bạn bè" in names  # own personal
    assert "Danh mục của người khác" not in names  # someone else's personal


@pytest.mark.asyncio
async def test_create_category_creates_personal_category(client_with_db):
    client, session_factory = client_with_db
    r = await client.post("/api/v1/categories", json={"name": "Học phí", "icon": "🎓", "type": "chi"})
    assert r.status_code == 201
    body = r.json()
    assert body["name"] == "Học phí"
    assert body["user_id"] == 1
    assert body["is_default"] is False

    async with session_factory() as session:
        cat = await session.get(Category, body["id"])
        assert cat.user_id == 1
        assert cat.is_default is False


@pytest.mark.asyncio
async def test_create_category_rejects_duplicate_of_own_personal(client_with_db):
    client, _ = client_with_db
    r1 = await client.post("/api/v1/categories", json={"name": "Học phí", "type": "chi"})
    assert r1.status_code == 201
    r2 = await client.post("/api/v1/categories", json={"name": "Học phí", "type": "chi"})
    assert r2.status_code == 409


@pytest.mark.asyncio
async def test_create_category_allows_same_name_as_global(client_with_db):
    # "Ăn uống" already exists as a global category (seeded id=1) — a personal category
    # with the same name is a different scope and must be allowed.
    client, _ = client_with_db
    r = await client.post("/api/v1/categories", json={"name": "Ăn uống", "type": "chi"})
    assert r.status_code == 201


@pytest.mark.asyncio
async def test_delete_own_personal_category(client_with_db):
    client, session_factory = client_with_db
    r = await client.post("/api/v1/categories", json={"name": "Học phí", "type": "chi"})
    category_id = r.json()["id"]

    r2 = await client.delete(f"/api/v1/categories/{category_id}")
    assert r2.status_code == 204

    async with session_factory() as session:
        assert await session.get(Category, category_id) is None


@pytest.mark.asyncio
async def test_delete_global_category_not_allowed(client_with_db):
    client, _ = client_with_db
    r = await client.delete("/api/v1/categories/1")  # the seeded global "Ăn uống"
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_delete_another_users_personal_category_not_allowed(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(User(id=2, full_name="Other", email="other@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=99, user_id=2, name="Riêng người khác", icon="🔒", color="#000", type=TxType.chi, is_default=False))
        await session.commit()

    r = await client.delete("/api/v1/categories/99")
    assert r.status_code == 404
