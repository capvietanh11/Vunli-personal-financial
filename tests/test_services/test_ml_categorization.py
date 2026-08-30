"""Real-model tests (no mocking) — the .joblib artifact is a small, fixed, already-
trained file checked into src/ml/save_model/, so calling it directly is fast and
deterministic, same as testing any other pinned fixture data."""

from datetime import date, time

import pytest

from src.services.ml_categorization import predict_category, should_use_prediction


@pytest.mark.asyncio
async def test_predict_category_confident_on_clear_keyword_match():
    cat_id, confidence = predict_category("An trua com ga", 45000, date(2026, 8, 15), time(12, 0), 0, 0)
    assert cat_id == 1  # "Ăn uống"
    assert confidence > 0.8


@pytest.mark.asyncio
async def test_predict_category_out_of_distribution_guard_caps_confidence():
    """Regression test for a real bug caught live: a description matching none of the
    trained keywords could still score a confident-looking prediction purely from
    amount/day features, since a decision tree always emits *some* class."""
    cat_id, confidence = predict_category("xyz random garbage text", 10000, date(2026, 8, 15), time(12, 0), 0, 0)
    assert confidence <= 0.30
    assert should_use_prediction(cat_id, confidence) is False


@pytest.mark.asyncio
async def test_should_use_prediction_excludes_weak_others_category():
    # category_id 7 ("Khác"/Others) is the model's weakest class — never trusted
    # outright even at a confidence that would otherwise clear the threshold.
    assert should_use_prediction(7, 0.95) is False


@pytest.mark.asyncio
async def test_should_use_prediction_respects_configured_threshold(monkeypatch):
    from src.config import get_settings

    monkeypatch.setattr(get_settings(), "classification_confidence_threshold", 0.99)
    assert should_use_prediction(1, 0.9) is False
