import pytest
from sqlalchemy import select

from src.db.models import Goal, Notification, Transaction, TxSource


@pytest.mark.asyncio
async def test_get_wallet_has_zero_balance_with_no_transactions(client_with_db):
    client, _ = client_with_db
    r = await client.get("/api/v1/wallet")
    assert r.status_code == 200
    body = r.json()
    assert body["balance"] == 0
    assert body["user_id"] == 1


@pytest.mark.asyncio
async def test_topup_wallet_increases_balance(client_with_db):
    client, _ = client_with_db
    r = await client.post("/api/v1/wallet/topup", json={"amount": 1_000_000})
    assert r.status_code == 200
    assert r.json()["balance"] == 1_000_000

    r2 = await client.post("/api/v1/wallet/topup", json={"amount": 500_000})
    assert r2.status_code == 200
    assert r2.json()["balance"] == 1_500_000


@pytest.mark.asyncio
async def test_topup_wallet_rejects_non_positive_amount(client_with_db):
    client, _ = client_with_db
    r = await client.post("/api/v1/wallet/topup", json={"amount": 0})
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_transfer_to_goal_debits_wallet_and_credits_goal(client_with_db):
    client, session_factory = client_with_db
    await client.post("/api/v1/wallet/topup", json={"amount": 1_000_000})

    async with session_factory() as session:
        session.add(Goal(user_id=1, name="Mua laptop", target_amount=20_000_000, saved_amount=0))
        await session.commit()

    r = await client.post("/api/v1/wallet/transfer-to-goal", json={"goal_id": 1, "amount": 500_000})
    assert r.status_code == 200
    assert r.json()["balance"] == 500_000

    async with session_factory() as session:
        goal = await session.get(Goal, 1)
        assert goal.saved_amount == 500_000

        tx = (
            await session.execute(select(Transaction).where(Transaction.amount == -500_000))
        ).scalar_one()
        assert tx.source == TxSource.manual
        assert "Mua laptop" in tx.description


@pytest.mark.asyncio
async def test_transfer_to_goal_insufficient_balance_returns_400(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(Goal(user_id=1, name="Mua laptop", target_amount=20_000_000, saved_amount=0))
        await session.commit()

    r = await client.post("/api/v1/wallet/transfer-to-goal", json={"goal_id": 1, "amount": 500_000})
    assert r.status_code == 400

    async with session_factory() as session:
        goal = await session.get(Goal, 1)
        assert goal.saved_amount == 0


@pytest.mark.asyncio
async def test_transfer_to_goal_not_found(client_with_db):
    client, _ = client_with_db
    await client.post("/api/v1/wallet/topup", json={"amount": 1_000_000})
    r = await client.post("/api/v1/wallet/transfer-to-goal", json={"goal_id": 999, "amount": 100_000})
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_transfer_to_goal_triggers_milestone_notification(client_with_db):
    client, session_factory = client_with_db
    await client.post("/api/v1/wallet/topup", json={"amount": 10_000_000})
    async with session_factory() as session:
        session.add(Goal(user_id=1, name="Mua xe", target_amount=1_000_000, saved_amount=0))
        await session.commit()

    # 500,000 / 1,000,000 = 50% -> crosses the milestone tier.
    r = await client.post("/api/v1/wallet/transfer-to-goal", json={"goal_id": 1, "amount": 500_000})
    assert r.status_code == 200

    async with session_factory() as session:
        notification = (await session.execute(select(Notification))).scalar_one()
        assert notification.type == "goal_milestone"


@pytest.mark.asyncio
async def test_transfer_to_person_debits_wallet_and_creates_transaction(client_with_db):
    client, session_factory = client_with_db
    await client.post("/api/v1/wallet/topup", json={"amount": 1_000_000})

    r = await client.post("/api/v1/wallet/transfer-to-person", json={"recipient_name": "Nam", "amount": 200_000})
    assert r.status_code == 200
    assert r.json()["balance"] == 800_000

    async with session_factory() as session:
        tx = (
            await session.execute(select(Transaction).where(Transaction.amount == -200_000))
        ).scalar_one()
        assert "Nam" in tx.description
        assert tx.source == TxSource.manual


@pytest.mark.asyncio
async def test_transfer_to_person_insufficient_balance_returns_400(client_with_db):
    client, _ = client_with_db
    r = await client.post("/api/v1/wallet/transfer-to-person", json={"recipient_name": "Nam", "amount": 200_000})
    assert r.status_code == 400
