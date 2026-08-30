"""Real-model tests (no mocking) — see test_ml_categorization.py's module docstring
for why this is fine (a small, fixed, already-trained artifact)."""

from datetime import date

import pytest

from src.services.ml_spending_risk import predict_spending_risk


@pytest.mark.asyncio
async def test_predict_spending_risk_low_for_small_expense_healthy_balance():
    result = predict_spending_risk(
        description="An trua", amount=45000, balance=5_000_000, roll_sum_amount_7d=300_000, tx_date=date(2026, 8, 15),
    )
    assert result["risk_code"] == "LOW"
    assert result["is_risky"] is False


@pytest.mark.asyncio
async def test_predict_spending_risk_high_when_withdrawal_nearly_empties_balance():
    result = predict_spending_risk(
        description="Rut tien mat lon", amount=3_000_000, balance=3_200_000, roll_sum_amount_7d=2_800_000,
        tx_date=date(2026, 8, 15),
    )
    assert result["risk_code"] == "HIGH"
    assert result["is_risky"] is True
    assert result["risk_probability"] > 0.7


@pytest.mark.asyncio
async def test_predict_spending_risk_kill_switch_returns_safe_default(monkeypatch):
    from src.config import get_settings

    monkeypatch.setattr(get_settings(), "ml_categorization_enabled", False)
    result = predict_spending_risk(
        description="Rut tien mat lon", amount=3_000_000, balance=3_200_000, roll_sum_amount_7d=2_800_000,
    )
    assert result["risk_code"] == "LOW"
    assert result["risk_probability"] == 0.0
