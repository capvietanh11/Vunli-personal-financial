"""Offline spending-risk scorer — a 3-level (LOW/MEDIUM/HIGH) estimate of how close a
user's recent spending pace is to a real cash-flow problem, backing the agent's
`evaluate_spending_risk` tool (src/agents/tools/db_tools.py).

Uses the XGBoost model trained offline in src/ml/ (see src/ml/report/
02_model_training_spending_risk_report.md: 0.9025 test ROC-AUC, 0.32 optimal decision
threshold). Same keyword-regex approach as src/services/ml_categorization.py for the
tfidf_* features (only the regex half of each is reproducible at inference time — see
that module's docstring for why), and the same real gap: `operating_system_*`/
`payment_method_name_*` one-hot groups have no live equivalent, always left at their
neutral all-zero default.

Fails soft throughout: a missing/corrupt model file, or any exception during feature
build or inference, yields a LOW/0.0 result rather than ever blocking the chat reply
this feeds into."""

import logging
import re
from datetime import date, time
from functools import lru_cache
from pathlib import Path
from typing import TypedDict

from src.config import get_settings

logger = logging.getLogger(__name__)

_MODEL_PATH = Path(__file__).resolve().parent.parent / "ml" / "save_model" / "spending_risk" / "spending_risk_model.joblib"

# Same regex list as ml_categorization.py's _TFIDF_KEYWORDS — the two models were
# trained on the same keyword-engineering pass, kept as two copies (not a shared
# import) so each module stays independently readable, same precedent as that
# module's own "copied verbatim" docstring note.
_TFIDF_KEYWORDS: list[tuple[str, re.Pattern]] = [
    (name, re.compile(pattern))
    for name, pattern in [
        ("tfidf_rice_meal", r"\b(?:com|cơm|phở|pho|bun|bún)\b"),
        ("tfidf_breakfast_food", r"\b(?:xoi|xôi|banh mi|bánh mì)\b"),
        ("tfidf_water_utility", r"\b(?:nuoc|nước|cafe|cà phê|coffee)\b"),
        ("tfidf_momo_wallet", r"\b(?:momo)\b"),
        ("tfidf_vnpay_qr", r"\b(?:vnpay)\b"),
        ("tfidf_money_transfer", r"\b(?:chuyen tien|chuyển tiền|ct tu|ct toi)\b"),
        ("tfidf_atm_cash", r"\b(?:atm|rutieng)\b"),
        ("tfidf_pos_terminal", r"\b(?:pos|posretail)\b"),
        ("tfidf_phone_topup", r"\b(?:nap|nạp|topup|cashin)\b"),
        ("tfidf_electricity_bill", r"\b(?:dien|điện|power)\b"),
        ("tfidf_internet_bill", r"\b(?:internet|wifi|viettel|vnpt)\b"),
        ("tfidf_purchase_buy", r"\b(?:mua|shopee|tiki|lazada)\b"),
        ("tfidf_debt_payment", r"\b(?:tra|trả|hoan|hoàn)\b"),
        ("tfidf_receive_money", r"\b(?:nhan|nhận|receive)\b"),
    ]
]

_DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


class SpendingRiskResult(TypedDict):
    risk_probability: float
    risk_code: str  # "LOW" | "MEDIUM" | "HIGH"
    risk_label: str
    is_risky: bool


_DEFAULT_RESULT: SpendingRiskResult = {
    "risk_probability": 0.0, "risk_code": "LOW", "risk_label": "🟢 An toàn", "is_risky": False,
}


@lru_cache
def _load_model() -> dict | None:
    if not _MODEL_PATH.is_file():
        return None
    import joblib

    try:
        return joblib.load(_MODEL_PATH)
    except Exception:
        logger.warning("Failed to load spending risk model artifact", exc_info=True)
        return None


def _build_features(
    artifact: dict, description: str, amount: int, balance: int, roll_sum_amount_7d: int,
    tx_date: date, tx_time: time | None,
) -> dict[str, float]:
    desc_lower = (description or "").lower()
    features: dict[str, float] = {}

    for name, pattern in _TFIDF_KEYWORDS:
        features[name] = 1.0 if pattern.search(desc_lower) else 0.0

    abs_amount = float(abs(amount))
    safe_balance = max(float(balance), 1.0)
    features["desc_length"] = float(len(description or ""))
    features["has_account_number"] = 1.0 if re.search(r"\b\d{9,12}\b", description or "") else 0.0
    features["amount_to_balance_ratio"] = min(abs_amount / safe_balance, 1.0)
    features["roll_sum_amount_7d"] = float(roll_sum_amount_7d)
    features["balance_drop_ratio"] = min(abs_amount / safe_balance, 1.0)
    features["day_of_month"] = float(tx_date.day)
    features["hour_of_day"] = float(tx_time.hour if tx_time else 12)

    day_name = _DAY_NAMES[tx_date.weekday()]
    for name in _DAY_NAMES:
        features[f"day_name_{name}"] = 1.0 if name == day_name else 0.0
    features["is_weekend_No"] = 0.0 if day_name in ("Saturday", "Sunday") else 1.0

    # No OS/payment-method/night-transaction-count signal exists anywhere in the live
    # app — always the neutral all-zero default, same convention as
    # ml_categorization.py's OS/payment-method groups.
    for name in artifact["selected_features"]:
        if (
            name.startswith("operating_system_")
            or name.startswith("payment_method_name_")
            or name.startswith("time_bucket_name_")
            or name == "night_tx_count_3d"
        ):
            features.setdefault(name, 0.0)

    return features


def predict_spending_risk(
    description: str, amount: int, balance: int, roll_sum_amount_7d: int,
    tx_date: date | None = None, tx_time: time | None = None,
) -> SpendingRiskResult:
    """3-level spending-risk estimate for one recent transaction in the context of the
    user's balance and last-7-days spending pace. Returns the LOW/0.0 default if the
    model isn't available or prediction fails for any reason."""
    if not get_settings().ml_categorization_enabled:  # same kill switch as ml_categorization.py
        return dict(_DEFAULT_RESULT)

    artifact = _load_model()
    if artifact is None:
        return dict(_DEFAULT_RESULT)

    try:
        import pandas as pd

        threshold = float(artifact.get("optimal_threshold", 0.32))
        features = _build_features(
            artifact, description, amount, balance, roll_sum_amount_7d, tx_date or date.today(), tx_time,
        )
        train_medians = artifact.get("train_medians", {})
        for col in artifact["selected_features"]:
            if col not in features:
                features[col] = float(train_medians.get(col, 0.0))

        x_input = pd.DataFrame([features])[artifact["selected_features"]]
        risk_prob = float(artifact["model"].predict_proba(x_input)[0, 1])

        if risk_prob >= 0.70:
            risk_code, risk_label = "HIGH", "🔴 Rủi ro cao"
        elif risk_prob >= threshold:
            risk_code, risk_label = "MEDIUM", "🟡 Rủi ro trung bình"
        else:
            risk_code, risk_label = "LOW", "🟢 An toàn"

        return {
            "risk_probability": round(risk_prob, 4),
            "risk_code": risk_code,
            "risk_label": risk_label,
            "is_risky": risk_prob >= threshold,
        }
    except Exception:
        logger.warning("ML spending risk prediction failed", exc_info=True)
        return dict(_DEFAULT_RESULT)
