"""Parses an uploaded transactions statement (CSV, Excel .xlsx/.xls, or plain-text
.txt) into validated preview rows.

Two shapes are understood:
- The app's own simple template: date, description, type ("thu"|"chi"), amount,
  category (optional), note (optional) — header on row 1.
- Real Vietnamese bank statement exports (MB Bank, and others using the same
  convention): several title/metadata rows before the real header, Vietnamese column
  names (Ngày giao dịch, Nội dung...), and a separate Nợ/Có (debit/credit) column pair
  instead of one signed amount + type column.

Both are handled by scanning the first rows for whichever one actually looks like a
header (via _COLUMN_ALIASES), then reading positionally from there — no assumption
that row 1 is the header or that column names are exactly "date"/"description"/etc.

.txt is treated as delimited text with an unknown separator (some banks export
comma/semicolon/tab/pipe-delimited statements with a .txt extension instead of .csv)
— the delimiter is sniffed per file, falling back to comma, then fed through the exact
same grid pipeline as .csv. It is NOT for free-form notes/prose; a .txt file still
needs the same row/column shape as a CSV to be parsed.
"""

import csv
import io
from datetime import date, datetime, time

from openpyxl import load_workbook
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Category, TxType
from src.models.schemas import CsvImportRow

# How many leading rows to scan for a real header — real bank exports pad a handful
# of title/customer-info rows before the actual table.
HEADER_SEARCH_ROWS = 30

_COLUMN_ALIASES: dict[str, set[str]] = {
    "date": {"date", "ngày", "ngày giao dịch", "ngày gd", "transaction date", "ngày hạch toán", "accounting date"},
    "description": {"description", "nội dung", "diễn giải", "nội dung giao dịch", "details"},
    "debit": {"phát sinh nợ", "nợ", "debit", "ghi nợ"},
    "credit": {"phát sinh có", "có", "credit", "ghi có"},
    "amount": {"amount", "số tiền"},
    "type": {"type", "loại", "loại giao dịch"},
    "category": {"category", "danh mục"},
    "note": {"note", "ghi chú"},
}


def _parse_date(raw: str) -> date | None:
    raw = raw.strip()
    if not raw:
        return None
    date_part = raw.split(" ")[0].split("T")[0]  # bank exports often append a time, e.g. "07/11/2025 09:24:04"
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(date_part, fmt).date()
        except ValueError:
            continue
    return None


def _parse_time(raw: str) -> time | None:
    """The time-of-day real bank exports append after the date in the same cell (e.g.
    "07/11/2025 09:24:04") — captured for spending-pattern analysis (time-of-day signals
    like late-night spending), discarded silently before this. None for the app's own
    simple template, which is date-only."""
    raw = raw.strip()
    if " " not in raw:
        return None
    time_part = raw.split(" ", 1)[1].strip()
    for fmt in ("%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(time_part, fmt).time()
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


def _cell_to_str(value: object) -> str:
    """Excel cells come back as native Python types (numbers, datetimes), not
    strings — normalize everything to strings up front so the rest of the pipeline
    (header matching, row parsing) never has to care which file format it came from."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _read_csv_grid(content: bytes) -> list[list[str]]:
    text = content.decode("utf-8-sig")  # -sig strips a BOM if Excel added one
    return list(csv.reader(io.StringIO(text)))


def _read_txt_grid(content: bytes) -> list[list[str]]:
    """.txt bank exports use whatever delimiter that bank's software happened to pick
    (comma, semicolon, tab, pipe) — sniff it from a sample instead of assuming comma,
    falling back to comma if the sample is too small/regular for Sniffer to tell."""
    text = content.decode("utf-8-sig")
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    return list(csv.reader(io.StringIO(text), dialect))


def _read_xlsx_grid(content: bytes) -> list[list[str]]:
    workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        sheet = workbook.active
        return [[_cell_to_str(v) for v in row] for row in sheet.iter_rows(values_only=True)]
    finally:
        workbook.close()


def _match_header(cells: list[str]) -> dict[str, int] | None:
    """Whether this row's cells look like a real header — needs a date, a
    description, and some way to get an amount (either one amount column, or a
    debit+credit pair). Returns {field: column_index} if so."""
    mapping: dict[str, int] = {}
    for idx, cell in enumerate(cells):
        normalized = cell.strip().lower()
        if not normalized:
            continue
        for field, aliases in _COLUMN_ALIASES.items():
            if field not in mapping and normalized in aliases:
                mapping[field] = idx
                break

    has_amount_source = "amount" in mapping or ("debit" in mapping and "credit" in mapping)
    if "date" in mapping and "description" in mapping and has_amount_source:
        return mapping
    return None


def _find_header(grid: list[list[str]]) -> tuple[dict[str, int], int] | None:
    for i, row in enumerate(grid[:HEADER_SEARCH_ROWS]):
        mapping = _match_header(row)
        if mapping is not None:
            return mapping, i
    return None


def _cell(row: list[str], column_map: dict[str, int], field: str) -> str:
    idx = column_map.get(field)
    if idx is None or idx >= len(row):
        return ""
    return row[idx].strip()


async def parse_csv_preview(db: AsyncSession, content: bytes, user_id: int, filename: str = "") -> list[CsvImportRow]:
    lower_name = filename.lower()
    try:
        if lower_name.endswith((".xlsx", ".xls")):
            grid = _read_xlsx_grid(content)
        elif lower_name.endswith(".txt"):
            grid = _read_txt_grid(content)
        else:
            grid = _read_csv_grid(content)
    except Exception:
        return [
            CsvImportRow(
                row_number=0, tx_date=None, description=None, type=None, amount=None,
                category_name=None, matched_category_id=None, note=None, valid=False,
                error="Không đọc được file — hãy kiểm tra định dạng (.csv, .xlsx hoặc .txt) và thử lại.",
            )
        ]

    header = _find_header(grid)
    if header is None:
        return [
            CsvImportRow(
                row_number=0, tx_date=None, description=None, type=None, amount=None,
                category_name=None, matched_category_id=None, note=None, valid=False,
                error=(
                    "Thiếu cột bắt buộc: cần có cột ngày giao dịch, nội dung, và số tiền "
                    "(hoặc hai cột Nợ/Có riêng biệt)."
                ),
            )
        ]
    column_map, header_row_index = header
    has_debit_credit = "debit" in column_map and "credit" in column_map

    categories = (
        await db.scalars(select(Category).where(or_(Category.user_id.is_(None), Category.user_id == user_id)))
    ).all()
    category_lookup = {(c.name.lower(), c.type): c.id for c in categories}

    rows: list[CsvImportRow] = []
    row_number = 0
    for raw_row in grid[header_row_index + 1 :]:
        if not any(cell.strip() for cell in raw_row):
            continue  # bank exports often pad blank spacer/footer rows
        row_number += 1

        date_raw = _cell(raw_row, column_map, "date")
        description = _cell(raw_row, column_map, "description") or None
        category_name = _cell(raw_row, column_map, "category") or None
        note = _cell(raw_row, column_map, "note") or None
        tx_date = _parse_date(date_raw)
        tx_time = _parse_time(date_raw)

        if has_debit_credit:
            debit = _parse_amount(_cell(raw_row, column_map, "debit"))
            credit = _parse_amount(_cell(raw_row, column_map, "credit"))
            if debit:
                tx_type, amount = TxType.chi, debit
            elif credit:
                tx_type, amount = TxType.thu, credit
            else:
                tx_type, amount = None, None
        else:
            type_raw = _cell(raw_row, column_map, "type").lower()
            tx_type = TxType.chi if type_raw == "chi" else TxType.thu if type_raw == "thu" else None
            amount = _parse_amount(_cell(raw_row, column_map, "amount"))

        matched_category_id = None
        if category_name and tx_type is not None:
            matched_category_id = category_lookup.get((category_name.lower(), tx_type))

        error = None
        if date_raw and tx_date is None:
            error = "Ngày giao dịch không hợp lệ (định dạng DD/MM/YYYY)"
        elif not date_raw:
            error = "Thiếu ngày giao dịch"
        elif not description:
            error = "Thiếu nội dung giao dịch"
        elif tx_type is None:
            error = (
                "Không xác định được là ghi Nợ hay Có (cả hai cột đều trống)"
                if has_debit_credit
                else "Loại giao dịch không hợp lệ (phải là 'thu' hoặc 'chi')"
            )
        elif amount is None:
            error = "Số tiền không hợp lệ"

        rows.append(
            CsvImportRow(
                row_number=row_number,
                tx_date=tx_date,
                tx_time=tx_time,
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
