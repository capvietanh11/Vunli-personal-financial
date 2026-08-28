from datetime import date

import pytest

from src.db.models import Transaction, TxStatus, TxType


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
    r = await client.post("/api/v1/wallet/transfer", json={"amount": 1_000_000, "direction": "in"})
    assert r.status_code == 200
    assert r.json()["balance"] == 1_000_000

    r2 = await client.post("/api/v1/wallet/transfer", json={"amount": 500_000, "direction": "in"})
    assert r2.status_code == 200
    assert r2.json()["balance"] == 1_500_000


@pytest.mark.asyncio
async def test_topup_wallet_defaults_to_deposit_direction(client_with_db):
    client, _ = client_with_db
    r = await client.post("/api/v1/wallet/transfer", json={"amount": 1_000_000})
    assert r.status_code == 200
    assert r.json()["balance"] == 1_000_000


@pytest.mark.asyncio
async def test_withdraw_wallet_decreases_balance(client_with_db):
    client, _ = client_with_db
    await client.post("/api/v1/wallet/transfer", json={"amount": 1_000_000, "direction": "in"})
    r = await client.post("/api/v1/wallet/transfer", json={"amount": 300_000, "direction": "out"})
    assert r.status_code == 200
    assert r.json()["balance"] == 700_000


@pytest.mark.asyncio
async def test_wallet_balance_excludes_pending_and_failed(client_with_db):
    """No creation path produces a `cho_xu_ly` row today (and hoan_thanh is terminal, so
    the API can't transition an existing row into pending either) — seeded directly at
    the DB layer, standing in for the future active-payment feature that will create
    these for real (see models.py's TxStatus)."""
    client, session_factory = client_with_db
    async with session_factory() as session:
        tx = Transaction(
            user_id=1, tx_date=date(2025, 8, 1), description="Đang xử lý", type=TxType.thu,
            amount=1_000_000, status=TxStatus.cho_xu_ly,
        )
        session.add(tx)
        await session.commit()

    r = await client.get("/api/v1/wallet")
    assert r.json()["balance"] == 0  # not yet settled — shouldn't count toward balance


@pytest.mark.asyncio
async def test_wallet_balance_still_includes_internal_transfer_legs(client_with_db):
    """Unlike income/expense reporting (which excludes internal transfers entirely so
    they don't look like real spend/income), the wallet's own balance must still reflect
    a transfer leg — the money genuinely left this account, regardless of where it went."""
    client, _ = client_with_db
    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Chuyển sang TK khác", "type": "chi", "amount": -400_000},
    )
    tx_id = r.json()["id"]
    r = await client.get("/api/v1/wallet")
    assert r.json()["balance"] == -400_000

    r = await client.put(f"/api/v1/transactions/{tx_id}", json={"is_internal_transfer": True})
    assert r.status_code == 200
    r = await client.get("/api/v1/wallet")
    assert r.json()["balance"] == -400_000  # still reflected — not excluded like a report total would be


@pytest.mark.asyncio
async def test_wallet_transfer_persists_note_on_the_transaction(client_with_db):
    client, _ = client_with_db
    r = await client.post(
        "/api/v1/wallet/transfer", json={"amount": 200_000, "direction": "out", "note": "CK Nguyen Van A"}
    )
    assert r.status_code == 200

    r = await client.get("/api/v1/transactions")
    tx = next(t for t in r.json() if t["description"] == "Rút tiền khỏi ví (mock)")
    assert tx["note"] == "CK Nguyen Van A"
    assert tx["amount"] == -200_000


@pytest.mark.asyncio
async def test_topup_wallet_rejects_non_positive_amount(client_with_db):
    client, _ = client_with_db
    r = await client.post("/api/v1/wallet/transfer", json={"amount": 0})
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_get_wallet_lazily_creates_a_zero_cash_account(client_with_db):
    client, _ = client_with_db
    r = await client.get("/api/v1/wallet")
    assert r.status_code == 200
    cash = r.json()["cash"]
    assert cash["name"] == "Tiền mặt"
    assert cash["opening_balance"] == 0
    assert cash["balance"] == 0


@pytest.mark.asyncio
async def test_update_cash_account_opening_balance_moves_the_total(client_with_db):
    client, _ = client_with_db
    r = await client.put("/api/v1/wallet/cash-account", json={"opening_balance": 2_000_000})
    assert r.status_code == 200
    body = r.json()
    assert body["cash"]["opening_balance"] == 2_000_000
    assert body["cash"]["balance"] == 2_000_000
    # No other transactions yet — the correction alone should be the whole wallet total.
    assert body["balance"] == 2_000_000


@pytest.mark.asyncio
async def test_update_cash_account_rejects_negative_opening_balance(client_with_db):
    client, _ = client_with_db
    r = await client.put("/api/v1/wallet/cash-account", json={"opening_balance": -1})
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_is_cash_transaction_counts_toward_cash_balance_not_just_wallet_total(client_with_db):
    client, _ = client_with_db
    r = await client.post(
        "/api/v1/transactions",
        json={
            "tx_date": "2025-08-01", "description": "Cà phê", "type": "chi",
            "category_id": 1, "amount": -50_000, "is_cash": True,
        },
    )
    assert r.status_code == 201
    tx = r.json()
    assert tx["cash_account_id"] is not None

    r = await client.get("/api/v1/wallet")
    body = r.json()
    assert body["balance"] == -50_000
    assert body["cash"]["balance"] == -50_000


@pytest.mark.asyncio
async def test_updating_is_cash_to_false_unlinks_the_cash_account(client_with_db):
    client, _ = client_with_db
    r = await client.post(
        "/api/v1/transactions",
        json={
            "tx_date": "2025-08-01", "description": "Cà phê", "type": "chi",
            "category_id": 1, "amount": -50_000, "is_cash": True,
        },
    )
    tx_id = r.json()["id"]
    assert r.json()["cash_account_id"] is not None

    r = await client.put(f"/api/v1/transactions/{tx_id}", json={"is_cash": False})
    assert r.status_code == 200
    assert r.json()["cash_account_id"] is None

    r = await client.get("/api/v1/wallet")
    # Wallet total is unaffected either way (still counted as an ordinary transaction)
    # — only the cash breakdown changes.
    assert r.json()["balance"] == -50_000
    assert r.json()["cash"]["balance"] == 0


@pytest.mark.asyncio
async def test_available_balance_equals_balance_with_no_goals(client_with_db):
    client, _ = client_with_db
    await client.post("/api/v1/wallet/transfer", json={"amount": 1_000_000, "direction": "in"})
    r = await client.get("/api/v1/wallet")
    body = r.json()
    assert body["available_balance"] == body["balance"] == 1_000_000


@pytest.mark.asyncio
async def test_available_balance_ignores_goal_without_deadline(client_with_db):
    client, _ = client_with_db
    await client.post("/api/v1/wallet/transfer", json={"amount": 1_000_000, "direction": "in"})
    await client.post("/api/v1/goals", json={"name": "Không hạn", "target_amount": 800_000})

    r = await client.get("/api/v1/wallet")
    body = r.json()
    assert body["available_balance"] == body["balance"] == 1_000_000


@pytest.mark.asyncio
async def test_available_balance_deducts_remaining_amount_of_goal_with_deadline(client_with_db):
    client, _ = client_with_db
    await client.post("/api/v1/wallet/transfer", json={"amount": 5_000_000, "direction": "in"})
    r = await client.post("/api/v1/goals", json={"name": "Mua xe máy", "target_amount": 2_000_000, "deadline": "2027-01-01"})
    assert r.status_code == 201

    r = await client.get("/api/v1/wallet")
    body = r.json()
    assert body["balance"] == 5_000_000
    # saved_amount is 0 at creation, so the FULL target is reserved — not just what's
    # already saved.
    assert body["available_balance"] == 3_000_000


@pytest.mark.asyncio
async def test_available_balance_increases_after_goal_contribution(client_with_db):
    client, _ = client_with_db
    await client.post("/api/v1/wallet/transfer", json={"amount": 5_000_000, "direction": "in"})
    r = await client.post("/api/v1/goals", json={"name": "Mua xe máy", "target_amount": 2_000_000, "deadline": "2027-01-01"})
    goal_id = r.json()["id"]

    r = await client.get("/api/v1/wallet")
    assert r.json()["available_balance"] == 3_000_000

    # Contributing shrinks the remaining/unfunded amount, which grows the available
    # balance — even though the real wallet balance itself never moves.
    await client.patch(f"/api/v1/goals/{goal_id}/contribute", json={"amount": 500_000})

    r = await client.get("/api/v1/wallet")
    body = r.json()
    assert body["balance"] == 5_000_000
    assert body["available_balance"] == 3_500_000
