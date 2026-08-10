import pytest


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
