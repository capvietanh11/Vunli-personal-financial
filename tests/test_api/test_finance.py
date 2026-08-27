from datetime import date

import pytest

from src.db.models import Category, Role, Transaction, TxType, User


@pytest.mark.asyncio
async def test_list_categories(client):
    r = await client.get("/api/v1/categories")
    assert r.status_code == 200
    assert len(r.json()) == 1
    assert r.json()[0]["name"] == "Ăn uống"


@pytest.mark.asyncio
async def test_transaction_crud_flow(client):
    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Test", "type": "chi", "category_id": 1, "amount": -50000},
    )
    assert r.status_code == 201
    tx = r.json()
    assert tx["amount"] == -50000
    assert tx["status"] == "hoan_thanh"

    r = await client.get("/api/v1/transactions")
    assert r.status_code == 200
    assert len(r.json()) == 1

    r = await client.put(f"/api/v1/transactions/{tx['id']}", json={"amount": -70000})
    assert r.status_code == 200
    assert r.json()["amount"] == -70000

    r = await client.delete(f"/api/v1/transactions/{tx['id']}")
    assert r.status_code == 204

    r = await client.get("/api/v1/transactions")
    assert len(r.json()) == 0


@pytest.mark.asyncio
async def test_update_unknown_transaction_404(client):
    r = await client.put("/api/v1/transactions/999", json={"amount": -1})
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_transaction_search_and_type_filter(client):
    await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Bún bò Huế", "type": "chi", "category_id": 1, "amount": -65000},
    )
    await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Lương tháng 8", "type": "thu", "amount": 15000000},
    )

    r = await client.get("/api/v1/transactions", params={"search": "bún"})
    assert r.status_code == 200
    assert len(r.json()) == 1

    r = await client.get("/api/v1/transactions", params={"type": "thu"})
    assert len(r.json()) == 1
    assert r.json()[0]["description"] == "Lương tháng 8"


@pytest.mark.asyncio
async def test_budget_flow(client):
    await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-05", "description": "Ăn trưa", "type": "chi", "category_id": 1, "amount": -200000},
    )

    r = await client.post("/api/v1/budgets", json={"category_id": 1, "period": "2025-08", "limit_amount": 1000000})
    assert r.status_code == 201
    assert r.json()["spent"] == 0

    r = await client.get("/api/v1/budgets", params={"period": "2025-08"})
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 1
    assert data[0]["spent"] == 200000
    assert data[0]["category_name"] == "Ăn uống"

    budget_id = data[0]["id"]
    r = await client.put(f"/api/v1/budgets/{budget_id}", json={"limit_amount": 1500000})
    assert r.status_code == 200
    assert r.json()["limit_amount"] == 1500000
    assert r.json()["spent"] == 200000

    r = await client.delete(f"/api/v1/budgets/{budget_id}")
    assert r.status_code == 204
    assert (await client.get("/api/v1/budgets", params={"period": "2025-08"})).json() == []


@pytest.mark.asyncio
async def test_link_refund_nets_budget_spent(client):
    """Reproduces the user-reported bug: buy something, get refunded in full, and the
    category budget must show the purchase netted out (not double-counted as both a
    real expense and unrelated income)."""
    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Mua giày Shopee", "type": "chi", "category_id": 1, "amount": -500000},
    )
    chi_id = r.json()["id"]

    r = await client.post("/api/v1/budgets", json={"category_id": 1, "period": "2025-08", "limit_amount": 1000000})
    budget_id = r.json()["id"]
    r = await client.get("/api/v1/budgets", params={"period": "2025-08"})
    assert r.json()[0]["spent"] == 500000

    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-05", "description": "Hoàn tiền trả giày", "type": "thu", "amount": 500000},
    )
    refund_id = r.json()["id"]
    assert r.json()["linked_transaction_id"] is None

    r = await client.put(f"/api/v1/transactions/{refund_id}", json={"linked_transaction_id": chi_id})
    assert r.status_code == 200
    assert r.json()["linked_transaction_id"] == chi_id

    r = await client.get("/api/v1/budgets", params={"period": "2025-08"})
    assert r.json()[0]["spent"] == 0  # netted, not the double-counted 500,000

    # Unlinking restores the gross amount.
    r = await client.put(f"/api/v1/transactions/{refund_id}", json={"linked_transaction_id": None})
    assert r.json()["linked_transaction_id"] is None
    r = await client.get("/api/v1/budgets", params={"period": "2025-08"})
    assert r.json()[0]["spent"] == 500000

    await client.delete(f"/api/v1/budgets/{budget_id}")


@pytest.mark.asyncio
async def test_link_refund_rejects_wrong_direction(client):
    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Chi A", "type": "chi", "category_id": 1, "amount": -100000},
    )
    chi_a_id = r.json()["id"]
    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-02", "description": "Chi B", "type": "chi", "category_id": 1, "amount": -200000},
    )
    chi_b_id = r.json()["id"]

    # A `chi` transaction can't itself be marked as a refund of another chi.
    r = await client.put(f"/api/v1/transactions/{chi_a_id}", json={"linked_transaction_id": chi_b_id})
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_link_refund_rejects_linking_to_a_thu_original(client):
    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Lương", "type": "thu", "amount": 15000000},
    )
    salary_id = r.json()["id"]
    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-05", "description": "Thu khác", "type": "thu", "amount": 500000},
    )
    other_thu_id = r.json()["id"]

    # The "original" being refunded must be a `chi`, not another `thu`.
    r = await client.put(f"/api/v1/transactions/{other_thu_id}", json={"linked_transaction_id": salary_id})
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_link_refund_rejects_self_link(client):
    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-05", "description": "Thu", "type": "thu", "amount": 500000},
    )
    thu_id = r.json()["id"]
    r = await client.put(f"/api/v1/transactions/{thu_id}", json={"linked_transaction_id": thu_id})
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_link_refund_rejects_other_users_transaction(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        victim = User(full_name="Victim", email="victim2@finmate.vn", password_hash="x", role=Role.user)
        session.add(victim)
        await session.flush()
        victim_chi = Transaction(
            user_id=victim.id, tx_date=date(2025, 8, 1), description="Victim's purchase",
            type=TxType.chi, amount=-500000,
        )
        session.add(victim_chi)
        await session.commit()
        victim_chi_id = victim_chi.id

    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-05", "description": "Hoàn tiền", "type": "thu", "amount": 500000},
    )
    thu_id = r.json()["id"]

    r = await client.put(f"/api/v1/transactions/{thu_id}", json={"linked_transaction_id": victim_chi_id})
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_overall_budget_flow(client):
    r = await client.get("/api/v1/budgets/overall", params={"period": "2025-08"})
    assert r.status_code == 200
    assert r.json() is None

    await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-05", "description": "Ăn trưa", "type": "chi", "category_id": 1, "amount": -200000},
    )

    r = await client.put("/api/v1/budgets/overall", json={"period": "2025-08", "limit_amount": 5_000_000})
    assert r.status_code == 200
    body = r.json()
    assert body["limit_amount"] == 5_000_000
    assert body["spent"] == 200000
    overall_id = body["id"]

    # Upsert: same period again updates in place instead of creating a second row.
    r = await client.put("/api/v1/budgets/overall", json={"period": "2025-08", "limit_amount": 6_000_000})
    assert r.status_code == 200
    assert r.json()["id"] == overall_id
    assert r.json()["limit_amount"] == 6_000_000

    r = await client.get("/api/v1/budgets/overall", params={"period": "2025-08"})
    assert r.status_code == 200
    assert r.json()["limit_amount"] == 6_000_000

    r = await client.delete(f"/api/v1/budgets/overall/{overall_id}")
    assert r.status_code == 204
    assert (await client.get("/api/v1/budgets/overall", params={"period": "2025-08"})).json() is None


@pytest.mark.asyncio
async def test_goal_flow(client):
    r = await client.post("/api/v1/goals", json={"name": "Mua xe", "target_amount": 1000000})
    assert r.status_code == 201
    goal_id = r.json()["id"]
    assert r.json()["saved_amount"] == 0

    r = await client.patch(f"/api/v1/goals/{goal_id}/contribute", json={"amount": 200000})
    assert r.status_code == 200
    assert r.json()["saved_amount"] == 200000

    r = await client.get("/api/v1/goals")
    assert len(r.json()) == 1

    r = await client.put(
        f"/api/v1/goals/{goal_id}",
        json={"name": "Mua xe máy", "target_amount": 2000000, "deadline": "2026-12-31"},
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Mua xe máy"
    assert r.json()["target_amount"] == 2000000
    assert r.json()["saved_amount"] == 200000

    r = await client.delete(f"/api/v1/goals/{goal_id}")
    assert r.status_code == 204
    assert (await client.get("/api/v1/goals")).json() == []


async def _seed_other_users_personal_category(session_factory) -> int:
    """A personal category owned by a second, unrelated user — returns its id.
    `client_with_db`'s authenticated demo_user is always a different row (seeded
    first), so referencing this id as that user is exactly the IDOR scenario."""
    async with session_factory() as session:
        victim = User(full_name="Victim", email="victim@finmate.vn", password_hash="x", role=Role.user)
        session.add(victim)
        await session.flush()
        category = Category(
            name="Quỹ đen bí mật", icon="🤫", color="#000", type=TxType.chi, is_default=False, user_id=victim.id
        )
        session.add(category)
        await session.commit()
        return category.id


@pytest.mark.asyncio
async def test_create_budget_rejects_other_users_personal_category(client_with_db):
    client, session_factory = client_with_db
    other_category_id = await _seed_other_users_personal_category(session_factory)

    r = await client.post(
        "/api/v1/budgets", json={"category_id": other_category_id, "period": "2025-08", "limit_amount": 1_000_000}
    )
    assert r.status_code == 404
    # Also confirms the category's name never leaks back to the caller anywhere.
    assert "Quỹ đen bí mật" not in r.text


@pytest.mark.asyncio
async def test_create_transaction_rejects_other_users_personal_category(client_with_db):
    client, session_factory = client_with_db
    other_category_id = await _seed_other_users_personal_category(session_factory)

    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Test", "type": "chi", "category_id": other_category_id, "amount": -50000},
    )
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_update_transaction_rejects_other_users_personal_category(client_with_db):
    client, session_factory = client_with_db
    other_category_id = await _seed_other_users_personal_category(session_factory)

    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Test", "type": "chi", "category_id": 1, "amount": -50000},
    )
    tx_id = r.json()["id"]

    r = await client.put(f"/api/v1/transactions/{tx_id}", json={"category_id": other_category_id})
    assert r.status_code == 404

    # The original, legitimate category must be untouched by the rejected update.
    r = await client.get("/api/v1/transactions")
    assert r.json()[0]["category_id"] == 1


@pytest.mark.asyncio
async def test_create_transaction_allows_global_category(client_with_db):
    """Sanity check the fix isn't overly strict: a global (admin-managed) category —
    user_id NULL — must still work for everyone, exactly as before this change."""
    client, _ = client_with_db
    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Test", "type": "chi", "category_id": 1, "amount": -50000},
    )
    assert r.status_code == 201
    assert r.json()["category_id"] == 1
