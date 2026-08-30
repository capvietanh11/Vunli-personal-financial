"""Tests for the Tier 1 (offline ML) / Tier 2 (LLM) wiring in suggest_categories/
suggest_category_for_transaction. predict_category/should_use_prediction/get_llm/
llm_api_key_configured are all mocked here for determinism and speed — the ML model
itself is covered directly in test_ml_categorization.py."""

from datetime import date

import pytest

from src.db.models import Category, TxType
from src.models.schemas import CsvImportRow
from src.services import categorization as categorization_module
from src.services.categorization import suggest_categories, suggest_category_for_transaction

_CATEGORIES = [
    Category(id=1, name="Ăn uống", icon="🍜", color="#f59e0b", type=TxType.chi),
    Category(id=2, name="Di chuyển", icon="🚗", color="#3b82f6", type=TxType.chi),
]


def _row(row_number: int, description: str, amount: int = 10000) -> CsvImportRow:
    return CsvImportRow(
        row_number=row_number, tx_date=date(2026, 8, 15), description=description, type=TxType.chi,
        amount=amount, category_name=None, matched_category_id=None, note=None, valid=True, error=None,
    )


def _fail_if_llm_called(*_args, **_kwargs):
    raise AssertionError("LLM must not be called when Tier 1 (ML) was already confident")


@pytest.mark.asyncio
async def test_suggest_categories_confident_ml_skips_llm_entirely(monkeypatch):
    monkeypatch.setattr(categorization_module, "predict_category", lambda **kw: (1, 0.9))
    monkeypatch.setattr(categorization_module, "should_use_prediction", lambda cat_id, conf: True)
    monkeypatch.setattr(categorization_module, "get_llm", _fail_if_llm_called)

    result = await suggest_categories([_row(1, "Bún bò Huế")], _CATEGORIES)
    assert result[1].category_id == 1
    assert result[1].confidence == 0.9
    assert result[1].merchant is None  # Tier 1 never extracts a merchant name
    assert result[1].source == "ml"


@pytest.mark.asyncio
async def test_suggest_categories_unconfident_ml_falls_through_to_llm(monkeypatch):
    monkeypatch.setattr(categorization_module, "predict_category", lambda **kw: (2, 0.3))
    monkeypatch.setattr(categorization_module, "should_use_prediction", lambda cat_id, conf: False)
    monkeypatch.setattr(categorization_module, "llm_api_key_configured", lambda: True)

    class _Suggestion:
        def __init__(self, row_number, category_id, confidence, merchant):
            self.row_number, self.category_id, self.confidence, self.merchant = (
                row_number, category_id, confidence, merchant,
            )

    class _Output:
        def __init__(self, suggestions):
            self.suggestions = suggestions

    class _FakeStructuredLLM:
        async def ainvoke(self, prompt):
            return _Output([_Suggestion(1, 1, 0.75, "Highlands Coffee")])

    class _FakeLLM:
        def with_structured_output(self, schema):
            return _FakeStructuredLLM()

    monkeypatch.setattr(categorization_module, "get_llm", lambda: _FakeLLM())

    result = await suggest_categories([_row(1, "cf highlands")], _CATEGORIES)
    assert result[1].category_id == 1
    assert result[1].confidence == 0.75
    assert result[1].merchant == "Highlands Coffee"
    assert result[1].source == "llm"


@pytest.mark.asyncio
async def test_suggest_categories_ml_disabled_goes_straight_to_llm(monkeypatch):
    from src.config import get_settings

    monkeypatch.setattr(get_settings(), "ml_categorization_enabled", False)

    def _fail_if_ml_called(**kw):
        raise AssertionError("ML tier must not run when ml_categorization_enabled is False")

    monkeypatch.setattr(categorization_module, "predict_category", _fail_if_ml_called)
    monkeypatch.setattr(categorization_module, "llm_api_key_configured", lambda: False)

    result = await suggest_categories([_row(1, "Bún bò Huế")], _CATEGORIES)
    assert result == {}


@pytest.mark.asyncio
async def test_suggest_category_for_transaction_confident_ml_skips_llm(monkeypatch):
    monkeypatch.setattr(categorization_module, "predict_category", lambda **kw: (2, 0.88))
    monkeypatch.setattr(categorization_module, "should_use_prediction", lambda cat_id, conf: True)
    monkeypatch.setattr(categorization_module, "get_llm", _fail_if_llm_called)

    result = await suggest_category_for_transaction("Grab xe om", TxType.chi, _CATEGORIES, amount=30000)
    assert result.category_id == 2
    assert result.confidence == 0.88
    assert result.source == "ml"


@pytest.mark.asyncio
async def test_suggest_category_for_transaction_ml_result_outside_valid_ids_falls_through(monkeypatch):
    # The model's raw category_id (7, "Khác") isn't in this transaction's actual
    # category list at all -- must not be trusted just because should_use_prediction
    # would otherwise allow it.
    monkeypatch.setattr(categorization_module, "predict_category", lambda **kw: (99, 0.95))
    monkeypatch.setattr(categorization_module, "should_use_prediction", lambda cat_id, conf: True)
    monkeypatch.setattr(categorization_module, "llm_api_key_configured", lambda: False)

    result = await suggest_category_for_transaction("Bún bò Huế", TxType.chi, _CATEGORIES)
    assert result.category_id is None
