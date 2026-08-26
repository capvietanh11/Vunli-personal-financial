import pytest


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
