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
