from datetime import date

import pytest

from src.db.models import Category, Role, Transaction, TxStatus, TxType, User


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


async def _seed_pending_transaction(session_factory, **overrides) -> int:
    """No creation path (API, CSV, OCR, AI agent, SePay) ever produces a `cho_xu_ly` row
    today — and hoan_thanh is terminal, so the API itself can't transition one into
    pending either (see test_status_transition_rejects_leaving_terminal_states). Seeding
    directly at the DB layer is the only way to get a transaction INTO pending state to
    exercise what happens once it resolves — this is standing in for the future
    active-payment feature (see models.py's TxStatus) that will create these for real."""
    fields = {
        "user_id": 1, "tx_date": date(2025, 8, 1), "description": "Đang chờ xử lý",
        "type": TxType.thu, "amount": 100000, "status": TxStatus.cho_xu_ly,
    }
    fields.update(overrides)
    async with session_factory() as session:
        tx = Transaction(**fields)
        session.add(tx)
        await session.commit()
        return tx.id


@pytest.mark.asyncio
async def test_status_transition_pending_to_completed_is_valid(client_with_db):
    client, session_factory = client_with_db
    tx_id = await _seed_pending_transaction(session_factory)

    r = await client.put(f"/api/v1/transactions/{tx_id}", json={"status": "hoan_thanh"})
    assert r.status_code == 200
    assert r.json()["status"] == "hoan_thanh"


@pytest.mark.asyncio
async def test_status_transition_pending_to_failed_is_valid(client_with_db):
    client, session_factory = client_with_db
    tx_id = await _seed_pending_transaction(session_factory)

    r = await client.put(f"/api/v1/transactions/{tx_id}", json={"status": "that_bai"})
    assert r.status_code == 200
    assert r.json()["status"] == "that_bai"


@pytest.mark.asyncio
async def test_status_transition_rejects_leaving_terminal_states(client):
    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Nạp tiền", "type": "thu", "amount": 100000},
    )
    tx_id = r.json()["id"]  # created hoan_thanh — already terminal

    # hoan_thanh can't be moved back to pending or forward to failed.
    r = await client.put(f"/api/v1/transactions/{tx_id}", json={"status": "cho_xu_ly"})
    assert r.status_code == 400
    r = await client.put(f"/api/v1/transactions/{tx_id}", json={"status": "that_bai"})
    assert r.status_code == 400

    # that_bai is likewise terminal — can't be revived back to pending or completed.
    r = await client.put(f"/api/v1/transactions/{tx_id}", json={"status": "cho_xu_ly"})
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_pending_and_failed_transactions_excluded_from_budget_spent(client_with_db):
    client, session_factory = client_with_db
    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Mua sắm", "type": "chi", "category_id": 1, "amount": -300000},
    )
    r = await client.post("/api/v1/budgets", json={"category_id": 1, "period": "2025-08", "limit_amount": 1000000})
    budget_id = r.json()["id"]
    r = await client.get("/api/v1/budgets", params={"period": "2025-08"})
    assert r.json()[0]["spent"] == 300000

    # A pending (not yet settled) expense shouldn't count as real spend at all.
    pending_id = await _seed_pending_transaction(
        session_factory, category_id=1, type=TxType.chi, amount=-50000, description="Đang xử lý"
    )
    r = await client.get("/api/v1/budgets", params={"period": "2025-08"})
    assert r.json()[0]["spent"] == 300000  # unchanged — the pending row doesn't count yet

    # Nor should one that ultimately failed.
    r = await client.put(f"/api/v1/transactions/{pending_id}", json={"status": "that_bai"})
    assert r.status_code == 200
    r = await client.get("/api/v1/budgets", params={"period": "2025-08"})
    assert r.json()[0]["spent"] == 300000

    await client.delete(f"/api/v1/budgets/{budget_id}")


@pytest.mark.asyncio
async def test_internal_transfer_excluded_from_income_and_expense(client):
    """A transfer between two of the user's own accounts must net out of both sides of
    the overall budget's income/expense — it's not real spending or real income."""
    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Chuyển sang TK khác", "type": "chi", "amount": -1000000},
    )
    chi_id = r.json()["id"]
    r = await client.post(
        "/api/v1/transactions",
        json={"tx_date": "2025-08-01", "description": "Nhận từ TK kia", "type": "thu", "amount": 1000000},
    )
    thu_id = r.json()["id"]

    r = await client.put("/api/v1/budgets/overall", json={"period": "2025-08", "limit_amount": 5000000})
    assert r.status_code == 200
    assert r.json()["spent"] == 1000000  # counted as real spend before being flagged

    r = await client.put(f"/api/v1/transactions/{chi_id}", json={"is_internal_transfer": True})
    assert r.status_code == 200
    assert r.json()["is_internal_transfer"] is True
    r = await client.put(f"/api/v1/transactions/{thu_id}", json={"is_internal_transfer": True})
    assert r.status_code == 200

    r = await client.get("/api/v1/budgets/overall", params={"period": "2025-08"})
    assert r.json()["spent"] == 0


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


@pytest.mark.asyncio
async def test_create_goal_without_deadline_has_no_feasibility_warning(client):
    r = await client.post("/api/v1/goals", json={"name": "Quỹ khẩn cấp", "target_amount": 1_000_000})
    assert r.status_code == 201
    assert r.json()["feasibility_warning"] is None


@pytest.mark.asyncio
async def test_create_goal_with_deadline_returns_warning_but_still_creates_it(client):
    # No wallet balance at all (0đ, fixture seeds no transactions) — any positive
    # target with a deadline is immediately infeasible by balance, but creation must
    # never be blocked by this — it's advisory only.
    r = await client.post(
        "/api/v1/goals", json={"name": "Mua nhà", "target_amount": 5_000_000_000, "deadline": "2027-01-01"}
    )
    assert r.status_code == 201
    body = r.json()
    assert body["feasibility_warning"] is not None
    assert "vượt quá số dư ví" in body["feasibility_warning"]
    # Regression: the goal is already committed to the DB by the time feasibility is
    # checked, so the check must exclude the goal's own id — otherwise its remaining
    # amount gets counted twice (once via the DB query, once via the explicit total).
    assert "5,000,000,000đ" in body["feasibility_warning"]
    assert "10,000,000,000đ" not in body["feasibility_warning"]

    # Still actually created despite the warning.
    r2 = await client.get("/api/v1/goals")
    assert len(r2.json()) == 1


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
