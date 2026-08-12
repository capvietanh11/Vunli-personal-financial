from datetime import date

import pytest

from src.db.models import RecurringFrequency, RecurringTransaction, Role, TxType, User


@pytest.mark.asyncio
async def test_list_recurring_transactions_scoped_to_current_user(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(User(id=2, full_name="Other", email="other@finmate.vn", password_hash="x", role=Role.user))
        await session.commit()
        session.add(
            RecurringTransaction(
                user_id=1, normalized_key="chi:netflix", description="Netflix", type=TxType.chi, amount=260000,
                frequency=RecurringFrequency.monthly, occurrence_count=3,
                last_transaction_date=date(2026, 3, 6), next_expected_date=date(2026, 4, 6),
            )
        )
        session.add(
            RecurringTransaction(
                user_id=2, normalized_key="chi:spotify", description="Spotify", type=TxType.chi, amount=59000,
                frequency=RecurringFrequency.monthly, occurrence_count=3,
                last_transaction_date=date(2026, 3, 6), next_expected_date=date(2026, 4, 6),
            )
        )
        await session.commit()

    r = await client.get("/api/v1/recurring-transactions")
    assert r.status_code == 200
    rows = r.json()
    assert len(rows) == 1
    assert rows[0]["description"] == "Netflix"


@pytest.mark.asyncio
async def test_confirm_and_dismiss_recurring_transaction(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(
            RecurringTransaction(
                id=1, user_id=1, normalized_key="chi:netflix", description="Netflix", type=TxType.chi, amount=260000,
                frequency=RecurringFrequency.monthly, occurrence_count=3,
                last_transaction_date=date(2026, 3, 6), next_expected_date=date(2026, 4, 6),
            )
        )
        session.add(
            RecurringTransaction(
                id=2, user_id=1, normalized_key="chi:gym", description="Gym", type=TxType.chi, amount=500000,
                frequency=RecurringFrequency.monthly, occurrence_count=3,
                last_transaction_date=date(2026, 3, 6), next_expected_date=date(2026, 4, 6),
            )
        )
        await session.commit()

    r = await client.patch("/api/v1/recurring-transactions/1/confirm")
    assert r.status_code == 200
    assert r.json()["status"] == "confirmed"

    r = await client.patch("/api/v1/recurring-transactions/2/dismiss")
    assert r.status_code == 200
    assert r.json()["status"] == "dismissed"

    r = await client.get("/api/v1/recurring-transactions", params={"status": "confirmed"})
    assert len(r.json()) == 1
    assert r.json()[0]["id"] == 1


@pytest.mark.asyncio
async def test_confirm_recurring_transaction_belonging_to_another_user_is_404(client_with_db):
    client, session_factory = client_with_db
    async with session_factory() as session:
        session.add(User(id=2, full_name="Other", email="other@finmate.vn", password_hash="x", role=Role.user))
        await session.commit()
        session.add(
            RecurringTransaction(
                id=1, user_id=2, normalized_key="chi:netflix", description="Netflix", type=TxType.chi, amount=260000,
                frequency=RecurringFrequency.monthly, occurrence_count=3,
                last_transaction_date=date(2026, 3, 6), next_expected_date=date(2026, 4, 6),
            )
        )
        await session.commit()

    r = await client.patch("/api/v1/recurring-transactions/1/confirm")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_confirm_nonexistent_recurring_transaction_is_404(client_with_db):
    client, _ = client_with_db
    r = await client.patch("/api/v1/recurring-transactions/999/confirm")
    assert r.status_code == 404
