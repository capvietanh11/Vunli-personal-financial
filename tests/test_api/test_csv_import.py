import io

import pytest
from openpyxl import Workbook
from sqlalchemy import select

from src.db.models import Category, Role, Transaction, TxSource, TxType, User
from src.services.categorization import CategorySuggestion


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


def _csv_file(content: str, filename: str = "transactions.csv"):
    return {"file": (filename, content.encode("utf-8"), "text/csv")}


def _xlsx_file(rows: list[list], filename: str = "transactions.xlsx"):
    workbook = Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return {
        "file": (
            filename,
            buffer.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    }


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
async def test_preview_missing_required_columns(client_with_db, monkeypatch):
    client, _ = client_with_db
    from src.services import csv_import as csv_import_module

    async def _no_llm_fallback(grid):
        return None

    monkeypatch.setattr(csv_import_module, "_llm_detect_header", _no_llm_fallback)

    r = await client.post("/api/v1/transactions/import-csv/preview", files=_csv_file("foo,bar\n1,2\n"))
    assert r.status_code == 200
    body = r.json()
    assert body["invalid_count"] == 1
    assert "Thiếu cột bắt buộc" in body["rows"][0]["error"]


@pytest.mark.asyncio
async def test_preview_rejects_unsupported_file_type(client_with_db):
    client, _ = client_with_db
    r = await client.post("/api/v1/transactions/import-csv/preview", files=_csv_file("not a statement", filename="notes.pdf"))
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_preview_accepts_xlsx_file(client_with_db):
    client, _ = client_with_db
    rows = [
        ["date", "description", "type", "amount", "category", "note"],
        ["01/08/2025", "Bún bò Huế", "chi", 65000, "Ăn uống", "trưa"],
        ["01/08/2025", "Lương tháng 8", "thu", 15000000, "", ""],
    ]
    r = await client.post("/api/v1/transactions/import-csv/preview", files=_xlsx_file(rows))
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2
    assert body["valid_count"] == 2
    assert body["rows"][0]["matched_category_id"] == 1
    assert body["rows"][0]["amount"] == 65000


@pytest.mark.asyncio
async def test_preview_xlsx_missing_required_columns(client_with_db, monkeypatch):
    client, _ = client_with_db
    from src.services import csv_import as csv_import_module

    async def _no_llm_fallback(grid):
        return None

    monkeypatch.setattr(csv_import_module, "_llm_detect_header", _no_llm_fallback)

    r = await client.post(
        "/api/v1/transactions/import-csv/preview",
        files=_xlsx_file([["foo", "bar"], [1, 2]]),
    )
    assert r.status_code == 200
    body = r.json()
    assert body["invalid_count"] == 1
    assert "Thiếu cột bắt buộc" in body["rows"][0]["error"]


@pytest.mark.asyncio
async def test_preview_reads_real_bank_statement_shape(client_with_db):
    """Mirrors a real MB Bank export: title/customer-info rows before the real
    header, Vietnamese column names, a date+time value, and separate debit/credit
    columns instead of one signed amount + type column."""
    client, _ = client_with_db
    rows = [
        [None, "SỔ PHỤ CHI TIẾT KIÊM BÁO NỢ/BÁO CÓ", None, "NGÂN HÀNG TMCP QUÂN ĐỘI"],
        ["Tên khách hàng/ Customer name: NGUYEN VAN A", None, None, None],
        ["Số dư đầu kỳ/ Opening Balance: 52,640 VND", None, None, None],
        [],
        ["Ngày giao dịch", "Ngày hạch toán", "Phát sinh nợ", "Phát sinh có", "Nội dung"],
        ["Transaction date", "Accounting Date", "Debit", "Credit", "Details"],
        ["07/11/2025 09:24:04", "07/11/2025", 8000, "", "CUSTOMER chuyen tien"],
        ["10/11/2025 21:34:54", "10/11/2025", "", 120000, "CUSTOMER nhan tien"],
        [],
        ["Số dư cuối kỳ/ Closing Balance: 164,640 VND", None, None, None],
    ]
    r = await client.post("/api/v1/transactions/import-csv/preview", files=_xlsx_file(rows))
    assert r.status_code == 200
    body = r.json()

    valid_rows = [row for row in body["rows"] if row["valid"]]
    assert len(valid_rows) == 2
    assert valid_rows[0]["tx_date"] == "2025-11-07"
    assert valid_rows[0]["type"] == "chi"
    assert valid_rows[0]["amount"] == 8000
    assert valid_rows[1]["type"] == "thu"
    assert valid_rows[1]["amount"] == 120000

    # The bilingual repeat header and the closing-balance footer row are correctly
    # flagged invalid rather than silently misread as transactions.
    invalid_rows = [row for row in body["rows"] if not row["valid"]]
    assert len(invalid_rows) == 2


@pytest.mark.asyncio
async def test_preview_accepts_txt_comma_delimited(client_with_db):
    txt_content = (
        "date,description,type,amount,category,note\n"
        "01/08/2025,Bún bò Huế,chi,65000,Ăn uống,trưa\n"
        "01/08/2025,Lương tháng 8,thu,15000000,,\n"
    )
    client, _ = client_with_db
    r = await client.post("/api/v1/transactions/import-csv/preview", files=_csv_file(txt_content, filename="sao_ke.txt"))
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2
    assert body["valid_count"] == 2
    assert body["rows"][0]["matched_category_id"] == 1


@pytest.mark.asyncio
async def test_preview_accepts_txt_semicolon_delimited(client_with_db):
    # Some bank .txt exports use ; instead of , — the delimiter is sniffed per file.
    txt_content = (
        "date;description;type;amount\n"
        "01/08/2025;Bún bò Huế;chi;65000\n"
        "01/08/2025;Lương tháng 8;thu;15000000\n"
    )
    client, _ = client_with_db
    r = await client.post("/api/v1/transactions/import-csv/preview", files=_csv_file(txt_content, filename="sao_ke.txt"))
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2
    assert body["valid_count"] == 2
    assert body["rows"][0]["amount"] == 65000
    assert body["rows"][1]["amount"] == 15000000


@pytest.mark.asyncio
async def test_preview_txt_missing_required_columns(client_with_db, monkeypatch):
    client, _ = client_with_db
    from src.services import csv_import as csv_import_module

    async def _no_llm_fallback(grid):
        return None

    monkeypatch.setattr(csv_import_module, "_llm_detect_header", _no_llm_fallback)

    r = await client.post(
        "/api/v1/transactions/import-csv/preview",
        files=_csv_file("foo,bar\n1,2\n", filename="sao_ke.txt"),
    )
    assert r.status_code == 200
    body = r.json()
    assert body["invalid_count"] == 1
    assert "Thiếu cột bắt buộc" in body["rows"][0]["error"]


@pytest.mark.asyncio
async def test_preview_rejects_corrupted_xlsx(client_with_db):
    client, _ = client_with_db
    r = await client.post(
        "/api/v1/transactions/import-csv/preview",
        files={"file": ("transactions.xlsx", b"not a real xlsx file", "application/octet-stream")},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["invalid_count"] == 1
    assert "Không đọc được file" in body["rows"][0]["error"]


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
async def test_confirm_rejects_whole_batch_if_any_row_references_other_users_category(client_with_db):
    """Atomic rejection: mixing one legitimate row with one referencing another
    user's private category fails the entire batch (404), not a partial import —
    consistent with the single-row endpoints, and nothing gets committed either way."""
    client, session_factory = client_with_db
    other_category_id = await _seed_other_users_personal_category(session_factory)

    r = await client.post(
        "/api/v1/transactions/import-csv/confirm",
        json={"rows": [
            {"tx_date": "2025-08-01", "description": "Ăn trưa", "type": "chi", "amount": 65000, "category_id": 1},
            {"tx_date": "2025-08-01", "description": "Sneaky", "type": "chi", "amount": 50000, "category_id": other_category_id},
        ]},
    )
    assert r.status_code == 404

    async with session_factory() as session:
        rows = (await session.execute(select(Transaction))).scalars().all()
        assert len(rows) == 0


@pytest.mark.asyncio
async def test_confirm_reports_recurring_detected_count(client_with_db):
    client, _ = client_with_db
    r = await client.post(
        "/api/v1/transactions/import-csv/confirm",
        json={"rows": [
            {"tx_date": "2026-01-05", "description": "Netflix subscription", "type": "chi", "amount": 260000, "category_id": 1},
            {"tx_date": "2026-02-04", "description": "Netflix subscription", "type": "chi", "amount": 260000, "category_id": 1},
            {"tx_date": "2026-03-06", "description": "Netflix subscription", "type": "chi", "amount": 260000, "category_id": 1},
        ]},
    )
    assert r.status_code == 201
    assert r.json()["recurring_detected"] == 1

    r = await client.get("/api/v1/recurring-transactions")
    assert len(r.json()) == 1
    assert r.json()[0]["status"] == "pending_confirmation"
    assert r.json()[0]["frequency"] == "monthly"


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
        return {rows[0].row_number: CategorySuggestion(1, 0.87, "Circle K")}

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
    assert row["suggested_merchant"] == "Circle K"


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


@pytest.mark.asyncio
async def test_preview_extracts_time_when_bank_export_appends_it(client_with_db):
    """Real bank exports append a time after the date in the same cell (e.g. MB Bank's
    "07/11/2025 09:24:04") — must be captured, not just silently dropped like the date
    parser already discarded it before this."""
    client, _ = client_with_db
    csv_content = (
        "date,description,type,amount\n"
        "01/08/2025 23:47:10,Trà sữa lúc nửa đêm,chi,45000\n"
        "01/08/2025,Lương tháng 8 (không kèm giờ),thu,15000000\n"
    )
    r = await client.post("/api/v1/transactions/import-csv/preview", files=_csv_file(csv_content))
    assert r.status_code == 200
    rows = r.json()["rows"]
    assert rows[0]["tx_date"] == "2025-08-01"
    assert rows[0]["tx_time"] == "23:47:10"
    assert rows[1]["tx_time"] is None


@pytest.mark.asyncio
async def test_confirm_persists_tx_time(client_with_db):
    client, session_factory = client_with_db
    r = await client.post(
        "/api/v1/transactions/import-csv/confirm",
        json={"rows": [
            {"tx_date": "2025-08-01", "tx_time": "23:47:10", "description": "Trà sữa", "type": "chi", "amount": 45000},
            {"tx_date": "2025-08-01", "description": "Lương", "type": "thu", "amount": 15000000},
        ]},
    )
    assert r.status_code == 201

    async with session_factory() as session:
        rows = (
            await session.execute(select(Transaction).where(Transaction.source == TxSource.csv_import).order_by(Transaction.id))
        ).scalars().all()
        assert str(rows[0].tx_time) == "23:47:10"
        assert rows[1].tx_time is None


class _FakeStructuredLLM:
    def __init__(self, response):
        self._response = response

    async def ainvoke(self, prompt):
        return self._response


class _FakeLLM:
    def __init__(self, response):
        self._response = response

    def with_structured_output(self, schema):
        return _FakeStructuredLLM(self._response)


@pytest.mark.asyncio
async def test_preview_uses_llm_fallback_for_unrecognized_column_names(client_with_db, monkeypatch):
    """A bank export using column wording _COLUMN_ALIASES doesn't know (e.g. "THOI GIAN"
    instead of any recognized date alias) fails the deterministic match — the LLM
    fallback should still locate the real header and parse the row correctly."""
    client, _ = client_with_db
    from src.services import csv_import as csv_import_module
    from src.services.csv_import import _HeaderDetection

    csv_content = (
        "SAO KE NGAN HANG XYZ\n"
        "THOI GIAN,DIEN GIAI GIAO DICH,GHI NO,GHI CO\n"
        "01/08/2025,An trua quan com,65000,\n"
    )

    detection = _HeaderDetection(
        found=True, header_row_index=1, date_column=0, description_column=1, amount_column=None,
        debit_column=2, credit_column=3, type_column=None, category_column=None, note_column=None,
    )
    monkeypatch.setattr(csv_import_module, "llm_api_key_configured", lambda: True)
    monkeypatch.setattr(csv_import_module, "get_llm", lambda: _FakeLLM(detection))

    r = await client.post("/api/v1/transactions/import-csv/preview", files=_csv_file(csv_content))
    assert r.status_code == 200
    body = r.json()
    assert body["invalid_count"] == 0
    assert body["rows"][0]["tx_date"] == "2025-08-01"
    assert body["rows"][0]["description"] == "An trua quan com"
    assert body["rows"][0]["amount"] == 65000
    assert body["rows"][0]["type"] == "chi"


@pytest.mark.asyncio
async def test_llm_header_fallback_rejects_incomplete_detection(client_with_db, monkeypatch):
    """found=true but missing a required field (e.g. no amount/debit-credit source at
    all) must not be trusted — falls through to the same 'thieu cot bat buoc' error as
    a fully failed detection, not a half-parsed row."""
    client, _ = client_with_db
    from src.services import csv_import as csv_import_module
    from src.services.csv_import import _HeaderDetection

    csv_content = "THOI GIAN,DIEN GIAI\n01/08/2025,Something\n"

    detection = _HeaderDetection(
        found=True, header_row_index=0, date_column=0, description_column=1,
        amount_column=None, debit_column=None, credit_column=None,
        type_column=None, category_column=None, note_column=None,
    )
    monkeypatch.setattr(csv_import_module, "llm_api_key_configured", lambda: True)
    monkeypatch.setattr(csv_import_module, "get_llm", lambda: _FakeLLM(detection))

    r = await client.post("/api/v1/transactions/import-csv/preview", files=_csv_file(csv_content))
    assert r.status_code == 200
    body = r.json()
    assert body["invalid_count"] == 1
    assert "Thiếu cột bắt buộc" in body["rows"][0]["error"]


@pytest.mark.asyncio
async def test_llm_header_fallback_skipped_without_api_key(client_with_db, monkeypatch):
    client, _ = client_with_db
    from src.services import csv_import as csv_import_module

    monkeypatch.setattr(csv_import_module, "llm_api_key_configured", lambda: False)

    def _fail_if_called():
        raise AssertionError("get_llm should not be called when no API key is configured")

    monkeypatch.setattr(csv_import_module, "get_llm", _fail_if_called)

    r = await client.post("/api/v1/transactions/import-csv/preview", files=_csv_file("foo,bar\n1,2\n"))
    assert r.status_code == 200
    assert "Thiếu cột bắt buộc" in r.json()["rows"][0]["error"]
