import pytest
from sqlalchemy import select

from src.db.models import Notification, NotificationType, User


@pytest.mark.asyncio
async def test_transaction_crossing_90pct_creates_warning(client_with_db):
    client, _ = client_with_db
    await client.post("/api/v1/budgets", json={"category_id": 1, "period": "2025-08", "limit_amount": 100_000})

    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Ăn trưa", "type": "chi", "category_id": 1, "amount": -95_000},
    )
    assert r.status_code == 201

    r = await client.get("/api/v1/notifications")
    assert r.status_code == 200
    assert len(r.json()) == 1
    assert r.json()[0]["type"] == "budget_warning"
    assert r.json()[0]["severity"] == "warning"
    assert r.json()[0]["read_at"] is None


@pytest.mark.asyncio
async def test_crossing_100pct_upgrades_to_exceeded_without_duplicate_warning(client_with_db):
    client, _ = client_with_db
    await client.post("/api/v1/budgets", json={"category_id": 1, "period": "2025-08", "limit_amount": 100_000})

    await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Ăn trưa", "type": "chi", "category_id": 1, "amount": -95_000},
    )
    await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-02", "description": "Ăn tối", "type": "chi", "category_id": 1, "amount": -20_000},
    )

    r = await client.get("/api/v1/notifications")
    body = r.json()
    assert len(body) == 2
    types = {n["type"] for n in body}
    assert types == {"budget_warning", "budget_exceeded"}


@pytest.mark.asyncio
async def test_staying_in_same_tier_does_not_duplicate(client_with_db):
    client, _ = client_with_db
    await client.post("/api/v1/budgets", json={"category_id": 1, "period": "2025-08", "limit_amount": 100_000})

    await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Ăn trưa", "type": "chi", "category_id": 1, "amount": -150_000},
    )
    r = await client.get("/api/v1/notifications")
    assert len(r.json()) == 1  # jumped straight to "exceeded", one notification

    await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-02", "description": "Vẫn quá hạn mức", "type": "chi", "category_id": 1, "amount": -10_000},
    )
    r = await client.get("/api/v1/notifications")
    assert len(r.json()) == 1  # still "exceeded" — no duplicate


@pytest.mark.asyncio
async def test_overall_budget_crossing_90pct_creates_warning(client_with_db):
    client, _ = client_with_db
    await client.put("/api/v1/budgets/overall", json={"period": "2025-08", "limit_amount": 100_000})

    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Ăn trưa", "type": "chi", "category_id": 1, "amount": -95_000},
    )
    assert r.status_code == 201

    r = await client.get("/api/v1/notifications")
    assert r.status_code == 200
    assert len(r.json()) == 1
    assert r.json()[0]["type"] == "budget_warning"


@pytest.mark.asyncio
async def test_overall_budget_fires_even_without_category(client_with_db):
    client, _ = client_with_db
    await client.put("/api/v1/budgets/overall", json={"period": "2025-08", "limit_amount": 100_000})

    # No category_id — still counts toward the overall total, unlike per-category alerts.
    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Chưa phân loại", "type": "chi", "amount": -150_000},
    )
    assert r.status_code == 201

    r = await client.get("/api/v1/notifications")
    body = r.json()
    assert len(body) == 1
    assert body[0]["type"] == "budget_exceeded"
    assert body[0]["ref_type"] == "overall_budget"


@pytest.mark.asyncio
async def test_no_budget_no_notification(client_with_db):
    client, _ = client_with_db
    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Không có ngân sách", "type": "chi", "category_id": 1, "amount": -500_000},
    )
    assert r.status_code == 201
    r = await client.get("/api/v1/notifications")
    assert r.json() == []


@pytest.mark.asyncio
async def test_goal_contribution_milestone_and_completed(client_with_db):
    client, _ = client_with_db
    goal = (await client.post("/api/v1/goals", json={"name": "Mua xe", "target_amount": 1_000_000})).json()

    await client.patch(f"/api/v1/goals/{goal['id']}/contribute", json={"amount": 600_000})
    r = await client.get("/api/v1/notifications")
    assert len(r.json()) == 1
    assert r.json()[0]["type"] == "goal_milestone"

    await client.patch(f"/api/v1/goals/{goal['id']}/contribute", json={"amount": 500_000})
    r = await client.get("/api/v1/notifications")
    types = {n["type"] for n in r.json()}
    assert types == {"goal_milestone", "goal_completed"}


@pytest.mark.asyncio
async def test_mark_read_and_read_all(client_with_db):
    client, _ = client_with_db
    await client.post("/api/v1/budgets", json={"category_id": 1, "period": "2025-08", "limit_amount": 100_000})
    await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Ăn trưa", "type": "chi", "category_id": 1, "amount": -150_000},
    )

    r = await client.get("/api/v1/notifications", params={"unread_only": True})
    assert len(r.json()) == 1
    notif_id = r.json()[0]["id"]

    r = await client.patch(f"/api/v1/notifications/{notif_id}/read")
    assert r.status_code == 200
    assert r.json()["read_at"] is not None

    r = await client.get("/api/v1/notifications", params={"unread_only": True})
    assert r.json() == []

    # read-all is idempotent / safe with nothing unread
    r = await client.patch("/api/v1/notifications/read-all")
    assert r.status_code == 204


@pytest.mark.asyncio
async def test_cannot_read_other_users_notification(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        other = User(full_name="Other", email="other@example.com", password_hash="x")
        session.add(other)
        await session.flush()
        session.add(Notification(
            user_id=other.id, type=NotificationType.budget_warning, title="t", body="b",
            ref_type="budget", ref_id=1,
        ))
        await session.commit()
        other_notif_id = (await session.execute(
            select(Notification.id).where(Notification.user_id == other.id)
        )).scalar_one()

    r = await client.patch(f"/api/v1/notifications/{other_notif_id}/read")
    assert r.status_code == 404
