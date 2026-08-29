from datetime import date

import pytest
from sqlalchemy import select

from src.db.models import Category, Role, Subscription, SubscriptionTier, Transaction, TxSource, TxType, User


def _image_file(content: bytes = b"\xff\xd8\xff\xe0fakejpegbytes", filename: str = "receipt.jpg", content_type: str = "image/jpeg"):
    return {"file": (filename, content, content_type)}


@pytest.mark.asyncio
async def test_preview_does_not_reject_free_tier(client_with_db, monkeypatch):
    # No real payment gateway exists (see src/services/quota.py's module docstring) --
    # check_ocr_allowed is a permanent no-op, so a Free-tier user must reach the same
    # real scan path as anyone else, not get turned away by tier alone.
    client, session_factory = client_with_db
    async with session_factory() as session:
        sub = (await session.scalars(select(Subscription))).one()
        sub.tier = SubscriptionTier.free
        await session.commit()

    from src.api import ocr as ocr_module
    from src.services.ocr import ReceiptExtraction, ReceiptScanResult

    async def _fake_scan(image_bytes, mime_type, categories):
        return ReceiptScanResult(
            extraction=ReceiptExtraction(
                is_receipt=True, merchant="Test", tx_day=1, tx_month=8, tx_year=2025,
                amount=1000, category_id=None, confidence=0.5,
            ),
            tx_date=date(2025, 8, 1),
            prompt_tokens=10, completion_tokens=10,
        )

    monkeypatch.setattr(ocr_module, "scan_receipt", _fake_scan)

    r = await client.post("/api/v1/transactions/ocr/preview", files=_image_file())
    assert r.status_code == 200


async def _seed_other_users_personal_category(session_factory) -> int:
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
async def test_preview_rejects_non_image_file(client_with_db):
    client, _ = client_with_db
    r = await client.post(
        "/api/v1/transactions/ocr/preview",
        files=_image_file(b"not an image", filename="notes.txt", content_type="text/plain"),
    )
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_preview_rejects_empty_file(client_with_db):
    client, _ = client_with_db
    r = await client.post("/api/v1/transactions/ocr/preview", files=_image_file(b""))
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_preview_returns_extraction_with_matched_category(client_with_db, monkeypatch):
    client, _ = client_with_db
    from src.api import ocr as ocr_module
    from src.services.ocr import ReceiptExtraction, ReceiptScanResult

    async def _fake_scan(image_bytes, mime_type, categories):
        return ReceiptScanResult(
            extraction=ReceiptExtraction(
                is_receipt=True,
                merchant="Bún Bò Huế Mẹ Tươi",
                tx_day=1,
                tx_month=8,
                tx_year=2025,
                amount=95000,
                category_id=1,
                confidence=0.94,
            ),
            tx_date=date(2025, 8, 1),
            prompt_tokens=500,
            completion_tokens=50,
        )

    monkeypatch.setattr(ocr_module, "scan_receipt", _fake_scan)

    r = await client.post("/api/v1/transactions/ocr/preview", files=_image_file())
    assert r.status_code == 200
    body = r.json()
    assert body["is_receipt"] is True
    assert body["description"] == "Bún Bò Huế Mẹ Tươi"
    assert body["tx_date"] == "2025-08-01"
    assert body["amount"] == 95000
    assert body["type"] == "chi"
    assert body["suggested_category_id"] == 1
    assert body["suggested_category_name"] == "Ăn uống"
    assert body["confidence"] == 0.94


@pytest.mark.asyncio
async def test_preview_drops_category_id_not_in_db(client_with_db, monkeypatch):
    client, _ = client_with_db
    from src.api import ocr as ocr_module
    from src.services.ocr import ReceiptExtraction, ReceiptScanResult

    async def _fake_scan(image_bytes, mime_type, categories):
        return ReceiptScanResult(
            extraction=ReceiptExtraction(
                is_receipt=True, merchant="Unknown Shop", amount=None, category_id=999, confidence=0.2
            ),
            tx_date=None,
            prompt_tokens=None,
            completion_tokens=None,
        )

    monkeypatch.setattr(ocr_module, "scan_receipt", _fake_scan)

    r = await client.post("/api/v1/transactions/ocr/preview", files=_image_file())
    assert r.status_code == 200
    body = r.json()
    assert body["suggested_category_id"] is None
    assert body["suggested_category_name"] is None


@pytest.mark.asyncio
async def test_preview_flags_non_receipt_image(client_with_db, monkeypatch):
    client, _ = client_with_db
    from src.api import ocr as ocr_module
    from src.services.ocr import ReceiptExtraction, ReceiptScanResult

    async def _fake_scan(image_bytes, mime_type, categories):
        return ReceiptScanResult(
            extraction=ReceiptExtraction(
                is_receipt=False, merchant="", amount=None, category_id=None, confidence=0.1
            ),
            tx_date=None,
            prompt_tokens=400,
            completion_tokens=20,
        )

    monkeypatch.setattr(ocr_module, "scan_receipt", _fake_scan)

    r = await client.post("/api/v1/transactions/ocr/preview", files=_image_file())
    assert r.status_code == 200
    assert r.json()["is_receipt"] is False


@pytest.mark.asyncio
async def test_preview_returns_502_when_extraction_fails(client_with_db, monkeypatch):
    client, _ = client_with_db
    from src.api import ocr as ocr_module

    async def _fail(image_bytes, mime_type, categories):
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(ocr_module, "scan_receipt", _fail)

    r = await client.post("/api/v1/transactions/ocr/preview", files=_image_file())
    assert r.status_code == 502


@pytest.mark.asyncio
async def test_preview_logs_agent_log_with_cost_on_success(client_with_db, monkeypatch):
    client, session_factory = client_with_db
    from src.api import ocr as ocr_module
    from src.db.models import AgentLog, AgentStatus
    from src.services.ocr import ReceiptExtraction, ReceiptScanResult

    async def _fake_scan(image_bytes, mime_type, categories):
        return ReceiptScanResult(
            extraction=ReceiptExtraction(
                is_receipt=True, merchant="Circle K", tx_day=1, tx_month=8, tx_year=2025,
                amount=45000, category_id=1, confidence=0.9,
            ),
            tx_date=date(2025, 8, 1),
            prompt_tokens=1000,
            completion_tokens=100,
        )

    monkeypatch.setattr(ocr_module, "scan_receipt", _fake_scan)
    monkeypatch.setattr(ocr_module, "resolved_llm_model_name", lambda: "gpt-4o-mini")

    r = await client.post("/api/v1/transactions/ocr/preview", files=_image_file())
    assert r.status_code == 200

    async with session_factory() as session:
        rows = (await session.execute(select(AgentLog).where(AgentLog.request_type == "ocr"))).scalars().all()
    assert len(rows) == 1
    assert rows[0].status == AgentStatus.success
    assert rows[0].prompt_tokens == 1000
    assert rows[0].completion_tokens == 100
    assert rows[0].tokens == 1100
    assert rows[0].cost_usd == pytest.approx((1000 / 1_000_000) * 0.15 + (100 / 1_000_000) * 0.60)


@pytest.mark.asyncio
async def test_preview_logs_agent_log_on_failure(client_with_db, monkeypatch):
    client, session_factory = client_with_db
    from src.api import ocr as ocr_module
    from src.db.models import AgentLog, AgentStatus

    async def _fail(image_bytes, mime_type, categories):
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(ocr_module, "scan_receipt", _fail)

    r = await client.post("/api/v1/transactions/ocr/preview", files=_image_file())
    assert r.status_code == 502

    async with session_factory() as session:
        rows = (await session.execute(select(AgentLog).where(AgentLog.request_type == "ocr"))).scalars().all()
    assert len(rows) == 1
    assert rows[0].status == AgentStatus.error


@pytest.mark.asyncio
async def test_confirm_creates_expense_transaction_with_ocr_source(client_with_db):
    client, session_factory = client_with_db
    r = await client.post(
        "/api/v1/transactions/ocr/confirm",
        json={"tx_date": "2025-08-01", "description": "Bún Bò Huế", "type": "chi", "amount": 95000, "category_id": 1},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["amount"] == -95000
    assert body["source"] == "ocr"

    async with session_factory() as session:
        rows = (await session.execute(select(Transaction).where(Transaction.source == TxSource.ocr))).scalars().all()
        assert len(rows) == 1
        assert rows[0].amount == -95000


@pytest.mark.asyncio
async def test_confirm_triggers_budget_notification(client_with_db):
    client, _ = client_with_db
    await client.post("/api/v1/budgets", json={"category_id": 1, "period": "2025-08", "limit_amount": 50000})

    r = await client.post(
        "/api/v1/transactions/ocr/confirm",
        json={"tx_date": "2025-08-01", "description": "Bún Bò Huế", "type": "chi", "amount": 95000, "category_id": 1},
    )
    assert r.status_code == 201

    r = await client.get("/api/v1/notifications")
    assert len(r.json()) == 1
    assert r.json()[0]["type"] == "budget_exceeded"


@pytest.mark.asyncio
async def test_confirm_rejects_zero_amount(client_with_db):
    client, _ = client_with_db
    r = await client.post(
        "/api/v1/transactions/ocr/confirm",
        json={"tx_date": "2025-08-01", "description": "Test", "type": "chi", "amount": 0},
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_confirm_rejects_other_users_personal_category(client_with_db):
    client, session_factory = client_with_db
    other_category_id = await _seed_other_users_personal_category(session_factory)

    r = await client.post(
        "/api/v1/transactions/ocr/confirm",
        json={"tx_date": "2025-08-01", "description": "Test", "type": "chi", "amount": 95000, "category_id": other_category_id},
    )
    assert r.status_code == 404
