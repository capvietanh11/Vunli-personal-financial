from datetime import date, timedelta

import pytest

from src.services.ocr import ReceiptExtraction, _build_tx_date, _is_plausible_receipt_date, scan_receipt


def test_is_plausible_receipt_date_accepts_today_and_recent_past():
    today = date.today()
    assert _is_plausible_receipt_date(today) is True
    assert _is_plausible_receipt_date(today.replace(year=today.year - 1)) is True


def test_is_plausible_receipt_date_rejects_implausibly_old_year():
    assert _is_plausible_receipt_date(date(809, 9, 25)) is False


def test_is_plausible_receipt_date_rejects_future_date():
    assert _is_plausible_receipt_date(date.today() + timedelta(days=1)) is False


def _extraction(**overrides) -> ReceiptExtraction:
    defaults = dict(is_receipt=True, merchant="WinMart", tx_day=8, tx_month=9, tx_year=2025, amount=147900, confidence=0.9)
    defaults.update(overrides)
    return ReceiptExtraction(**defaults)


def test_build_tx_date_assembles_a_valid_date():
    assert _build_tx_date(_extraction()) == date(2025, 9, 8)


def test_build_tx_date_returns_none_when_any_part_is_missing():
    assert _build_tx_date(_extraction(tx_year=None)) is None
    assert _build_tx_date(_extraction(tx_month=None)) is None
    assert _build_tx_date(_extraction(tx_day=None)) is None


def test_build_tx_date_returns_none_for_an_impossible_calendar_date():
    # Day 31 doesn't exist in April — a bad OCR read, not a real date.
    assert _build_tx_date(_extraction(tx_day=31, tx_month=4)) is None


def test_build_tx_date_returns_none_for_an_implausible_year():
    # Reproduces the real bug this schema targets: OCR previously garbled a receipt
    # dated 15/03/2026 into a compound date where the day+month digits ("15"+"03")
    # landed in the year slot. Splitting into 3 separate ints fixes the garbling itself
    # (live-verified against the real model), but an implausible year is still worth
    # guarding against defensively.
    assert _build_tx_date(_extraction(tx_year=809)) is None


class _FakeRaw:
    usage_metadata = {"input_tokens": 10, "output_tokens": 5}


class _FakeStructuredLLM:
    def __init__(self, parsed: ReceiptExtraction):
        self._parsed = parsed

    async def ainvoke(self, messages):
        return {"parsed": self._parsed, "raw": _FakeRaw()}


class _FakeLLM:
    def __init__(self, parsed: ReceiptExtraction):
        self._parsed = parsed

    def with_structured_output(self, schema, include_raw=False):
        return _FakeStructuredLLM(self._parsed)


@pytest.mark.asyncio
async def test_scan_receipt_assembles_tx_date_from_day_month_year(monkeypatch):
    from src.services import ocr as ocr_module

    extraction = _extraction(tx_day=15, tx_month=3, tx_year=2026, merchant="CIRCLE K", amount=68000)
    monkeypatch.setattr(ocr_module, "get_llm", lambda: _FakeLLM(extraction))

    result = await scan_receipt(b"fake-bytes", "image/jpeg", categories=[])

    assert result.tx_date == date(2026, 3, 15)
    # The rest of the extraction passes through unchanged.
    assert result.extraction.merchant == "CIRCLE K"
    assert result.extraction.amount == 68000


@pytest.mark.asyncio
async def test_scan_receipt_discards_implausible_date(monkeypatch):
    from src.services import ocr as ocr_module

    extraction = _extraction(tx_year=809)
    monkeypatch.setattr(ocr_module, "get_llm", lambda: _FakeLLM(extraction))

    result = await scan_receipt(b"fake-bytes", "image/jpeg", categories=[])

    assert result.tx_date is None
    # Only the date is discarded — the rest of the real extraction stays.
    assert result.extraction.merchant == "WinMart"
    assert result.extraction.amount == 147900


@pytest.mark.asyncio
async def test_scan_receipt_leaves_tx_date_none_when_model_left_it_blank(monkeypatch):
    from src.services import ocr as ocr_module

    extraction = _extraction(tx_day=None, tx_month=None, tx_year=None)
    monkeypatch.setattr(ocr_module, "get_llm", lambda: _FakeLLM(extraction))

    result = await scan_receipt(b"fake-bytes", "image/jpeg", categories=[])

    assert result.tx_date is None
