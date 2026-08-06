"""Parses an uploaded transactions CSV into validated preview rows. Expected
columns (matching the format documented on the Import CSV page): date
(DD/MM/YYYY), description, type ("thu"|"chi"), amount (VND integer, sign
implied by type), category (optional), note (optional)."""

import csv
import io
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Category, TxType
from src.models.schemas import CsvImportRow

REQUIRED_COLUMNS = {"date", "description", "type", "amount"}


def _parse_date(raw: str) -> date | None:
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw.strip(), fmt).date()
        except ValueError:
            continue
    return None


def _parse_amount(raw: str) -> int | None:
    cleaned = raw.strip().replace(".", "").replace(",", "").replace("đ", "").replace("VND", "").strip()
    if not cleaned:
        return None
    try:
        value = int(cleaned)
    except ValueError:
        return None
    return value if value > 0 else None


async def parse_csv_preview(db: AsyncSession, content: bytes) -> list[CsvImportRow]:
    text = content.decode("utf-8-sig")  # -sig strips a BOM if Excel added one
    reader = csv.DictReader(io.StringIO(text))

    if reader.fieldnames is None or not REQUIRED_COLUMNS.issubset({f.strip().lower() for f in reader.fieldnames}):
        missing = REQUIRED_COLUMNS - {f.strip().lower() for f in (reader.fieldnames or [])}
        return [
            CsvImportRow(
                row_number=0, tx_date=None, description=None, type=None, amount=None,
                category_name=None, matched_category_id=None, note=None, valid=False,
                error=f"Thiếu cột bắt buộc: {', '.join(sorted(missing))}",
            )
        ]

    categories = (await db.scalars(select(Category))).all()
    category_lookup = {(c.name.lower(), c.type): c.id for c in categories}

    rows: list[CsvImportRow] = []
    for i, raw in enumerate(reader, start=1):
        normalized = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}

        tx_date = _parse_date(normalized.get("date", ""))
        description = normalized.get("description") or None
        type_raw = normalized.get("type", "").lower()
        tx_type = TxType.chi if type_raw == "chi" else TxType.thu if type_raw == "thu" else None
        amount = _parse_amount(normalized.get("amount", ""))
        category_name = normalized.get("category") or None
        note = normalized.get("note") or None

        matched_category_id = None
        if category_name and tx_type is not None:
            matched_category_id = category_lookup.get((category_name.lower(), tx_type))

        error = None
        if normalized.get("date", "") and tx_date is None:
            error = "Ngày giao dịch không hợp lệ (định dạng DD/MM/YYYY)"
        elif not normalized.get("date", ""):
            error = "Thiếu ngày giao dịch"
        elif not description:
            error = "Thiếu nội dung giao dịch"
        elif tx_type is None:
            error = "Loại giao dịch không hợp lệ (phải là 'thu' hoặc 'chi')"
        elif amount is None:
            error = "Số tiền không hợp lệ"

        rows.append(
            CsvImportRow(
                row_number=i,
                tx_date=tx_date,
                description=description,
                type=tx_type,
                amount=amount,
                category_name=category_name,
                matched_category_id=matched_category_id,
                note=note,
                valid=error is None,
                error=error,
            )
        )
    return rows
