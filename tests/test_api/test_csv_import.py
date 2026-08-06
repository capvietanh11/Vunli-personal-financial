import pytest
from sqlalchemy import select

from src.db.models import Transaction, TxSource


def _csv_file(content: str, filename: str = "transactions.csv"):
    return {"file": (filename, content.encode("utf-8"), "text/csv")}


def _no_category_csv():
    return (
        "date,description,type,amount\n"
        "01/08/2025,CT DEN:NGUYEN VAN A MUA HANG SHOPEE,chi,150000\n"
    )


@pytest.mark.asyncio
async def test_preview_valid_rows_with_category_match(client_with_db):
    client, _ = client_with_db
    csv_content = (
        "date,description,type,amount,category,note\n"
        "01/08/2025,Bún bò Huế,chi,65000,Ăn uống,trưa\n"
        "01/08/2025,Lương tháng 8,thu,15000000,,\n"
    )
    r = await client.post("/api/v1/transactions/import-csv/preview", files=_csv_file(csv_content))
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2
    assert body["valid_count"] == 2
    assert body["invalid_count"] == 0
    assert body["rows"][0]["matched_category_id"] == 1
    assert body["rows"][1]["matched_category_id"] is None


@pytest.mark.asyncio
async def test_preview_flags_invalid_rows(client_with_db):
    client, _ = client_with_db
    csv_content = (
        "date,description,type,amount\n"
        ",Chuyển tiền,chi,50000\n"
        "01/08/2025,,chi,50000\n"
        "01/08/2025,Test,invalid,50000\n"
        "01/08/2025,Test,chi,0\n"
        "01/08/2025,Test,chi,-5000\n"
    )
    r = await client.post("/api/v1/transactions/import-csv/preview", files=_csv_file(csv_content))
    assert r.status_code == 200
    body = r.json()
    assert body["valid_count"] == 0
    assert body["invalid_count"] == 5
    errors = [row["error"] for row in body["rows"]]
    assert "Thiếu ngày giao dịch" in errors
    assert "Thiếu nội dung giao dịch" in errors
    assert "Loại giao dịch không hợp lệ (phải là 'thu' hoặc 'chi')" in errors
    assert errors.count("Số tiền không hợp lệ") == 2


@pytest.mark.asyncio
async def test_preview_missing_required_columns(client_with_db):
    client, _ = client_with_db
    r = await client.post("/api/v1/transactions/import-csv/preview", files=_csv_file("foo,bar\n1,2\n"))
    assert r.status_code == 200
    body = r.json()
    assert body["invalid_count"] == 1
    assert "Thiếu cột bắt buộc" in body["rows"][0]["error"]


@pytest.mark.asyncio
async def test_preview_rejects_non_csv_file(client_with_db):
    client, _ = client_with_db
    r = await client.post("/api/v1/transactions/import-csv/preview", files=_csv_file("not a csv", filename="notes.txt"))
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_confirm_creates_transactions_with_correct_sign(client_with_db):
    client, session_factory = client_with_db
    r = await client.post(
        "/api/v1/transactions/import-csv/confirm",
        json={"rows": [
            {"tx_date": "2025-08-01", "description": "Ăn trưa", "type": "chi", "amount": 65000, "category_id": 1},
            {"tx_date": "2025-08-01", "description": "Lương", "type": "thu", "amount": 15000000},
        ]},
    )
    assert r.status_code == 201
    assert r.json()["imported"] == 2

    r = await client.get("/api/v1/transactions")
    amounts = {tx["description"]: tx["amount"] for tx in r.json()}
    assert amounts["Ăn trưa"] == -65000
    assert amounts["Lương"] == 15000000

    async with session_factory() as session:
        rows = (await session.execute(select(Transaction).where(Transaction.source == TxSource.csv_import))).scalars().all()
        assert len(rows) == 2


@pytest.mark.asyncio
async def test_preview_skips_ai_categorization_by_default(client_with_db, monkeypatch):
    client, _ = client_with_db
    from src.api import csv_import as csv_import_module

    async def _fail_if_called(rows, categories):
        raise AssertionError("suggest_categories must not run when auto_categorize is omitted")

    monkeypatch.setattr(csv_import_module, "suggest_categories", _fail_if_called)

    r = await client.post("/api/v1/transactions/import-csv/preview", files=_csv_file(_no_category_csv()))
    assert r.status_code == 200
    assert r.json()["rows"][0]["suggested_category_id"] is None


@pytest.mark.asyncio
async def test_preview_applies_ai_category_suggestion_when_requested(client_with_db, monkeypatch):
    client, _ = client_with_db
    from src.api import csv_import as csv_import_module

    async def _fake_suggest(rows, categories):
        return {rows[0].row_number: (1, 0.87)}

    monkeypatch.setattr(csv_import_module, "suggest_categories", _fake_suggest)

    r = await client.post(
        "/api/v1/transactions/import-csv/preview",
        files=_csv_file(_no_category_csv()),
        data={"auto_categorize": "true"},
    )
    assert r.status_code == 200
    row = r.json()["rows"][0]
    assert row["matched_category_id"] is None
    assert row["suggested_category_id"] == 1
    assert row["suggestion_confidence"] == 0.87


@pytest.mark.asyncio
async def test_confirm_triggers_budget_notification(client_with_db):
    client, _ = client_with_db
    await client.post("/api/v1/budgets", json={"category_id": 1, "period": "2025-08", "limit_amount": 100000})

    r = await client.post(
        "/api/v1/transactions/import-csv/confirm",
        json={"rows": [
            {"tx_date": "2025-08-01", "description": "Ăn trưa", "type": "chi", "amount": 150000, "category_id": 1},
        ]},
    )
    assert r.status_code == 201

    r = await client.get("/api/v1/notifications")
    assert len(r.json()) == 1
    assert r.json()[0]["type"] == "budget_exceeded"
