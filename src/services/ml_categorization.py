"""Cheap, offline pre-filter for transaction category classification — tried before the
LLM-based `suggest_category_for_transaction`/`suggest_categories` (src/services/
categorization.py) for the two sources that carry a real transaction time (CSV import,
SePay webhook). A confident, non-"Others" prediction skips the LLM call entirely; anything
else falls through to the existing LLM path unchanged, so this can only ever reduce LLM
calls, never remove a suggestion the LLM path would have made.

Uses the LightGBM model trained offline in src/ml/ (see src/ml/report/
03_model_training_transactions.md for the full training report: 95.28% test accuracy,
9-class categorization). Two real gaps versus how the model was trained, both because the
live app has no matching data source, documented here rather than silently guessed away:

- `operating_system_*`/`payment_method_name_*` one-hot groups have no live equivalent
  (no OS field exists anywhere in the app; `payment_method` is free text a user rarely
  fills in) — always left at their neutral all-zero default, so these groups contribute
  nothing to any live prediction, unlike in training where they carried real signal.
- The 15 `tfidf_*` features were trained as a blend of a keyword-regex match AND a fitted
  TfidfVectorizer's own column — only the regex half is reproducible here (the fitted
  vectorizer was never exported to the .joblib artifact), so each tfidf_* feature here is
  a 0/1 keyword-presence flag, not the same continuous signal the model saw in training.

category_id 1-9 from the model maps 1:1 onto this app's default Category rows (verified
against the live DB: 1=Ăn uống ... 9=Thưởng) — no translation needed there.

Out-of-distribution guard: a description matching none of the _TFIDF_KEYWORDS patterns
gets its confidence capped at 0.30 regardless of what the tree predicts (see
predict_category) — a decision tree always emits *some* class, so without this, an
unrecognized description could still score a confident-looking prediction from amount/
day features alone.

Fails soft throughout: a missing/corrupt model file, or any exception during feature
build or inference, yields (None, 0.0) — the caller's existing LLM fallback handles it
exactly like today's "LLM found nothing" case."""

import logging
import re
from datetime import date, time
from functools import lru_cache
from pathlib import Path

from src.config import get_settings

logger = logging.getLogger(__name__)

_MODEL_PATH = Path(__file__).resolve().parent.parent / "ml" / "save_model" / "transaction" / "transaction_classifier_model.joblib"

# "Others" (category_id 7) is the model's weakest class by far (66% precision vs 90%+ for
# every other class per the training report's classification report) — a confident-looking
# prediction of "Others" is disproportionately likely to be wrong, so it's treated the same
# as a low-confidence prediction: always deferred to the LLM path instead of trusted outright.
_WEAK_CATEGORY_ID = 7

# Copied verbatim from src/ml/code/generate_ml_dataset.py's keyword list (lines 429-444) —
# only the regex-match half of each tfidf_* feature is reproducible at inference time (see
# module docstring), so this is the exact same patterns, not a re-derivation.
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
# tfidf_salary_income is in the generator's keyword list but was dropped during the
# training pipeline's feature-selection step — not in selected_features, so not built here.

_DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_WEEKEND_DAYS = {"Saturday", "Sunday"}

# Bucket boundaries not encoded in the model artifact (only the fitted column names are) —
# a reasonable, undocumented-elsewhere convention consistent with common Vietnamese daily
# rhythm. "Night" (23:00-04:59) has no column in selected_features (dropped as the implicit
# baseline during training) — leaving all three time_bucket_name_* at 0 correctly encodes it.
def _time_bucket(hour: int) -> str | None:
    if 5 <= hour <= 11:
        return "Morning"
    if 12 <= hour <= 17:
        return "Afternoon"
    if 18 <= hour <= 22:
        return "Evening"
    return None  # Night — no column exists; leaving the group at 0 is the correct encoding


@lru_cache
def _load_model() -> dict | None:
    if not _MODEL_PATH.is_file():
        return None
    import joblib

    try:
        return joblib.load(_MODEL_PATH)
    except Exception:
        logger.warning("Failed to load transaction classifier model artifact", exc_info=True)
        return None


def _build_features(
    artifact: dict, description: str, amount: int, tx_date: date, tx_time: time | None,
    balance: int, roll_sum_amount_7d: int,
) -> tuple[dict[str, float], int]:
    """Returns (features, matched_keyword_count) — the count feeds predict_category's
    out-of-distribution guard below, since a description matching none of the trained
    keywords is exactly the input this model was never taught to recognize."""
    desc_lower = (description or "").lower()
    features: dict[str, float] = {}
    matched_count = 0

    for name, pattern in _TFIDF_KEYWORDS:
        matched = bool(pattern.search(desc_lower))
        features[name] = 1.0 if matched else 0.0
        matched_count += int(matched)

    features["amount"] = float(abs(amount))
    features["word_count"] = float(len((description or "").split()))
    features["has_account_number"] = 1.0 if re.search(r"\b\d{9,12}\b", description or "") else 0.0
    features["balance"] = float(balance)
    features["roll_sum_amount_7d"] = float(roll_sum_amount_7d)
    features["day_of_month"] = float(tx_date.day)

    day_name = _DAY_NAMES[tx_date.weekday()]
    for name in _DAY_NAMES:
        features[f"day_name_{name}"] = 1.0 if name == day_name else 0.0
    features["is_weekend_No"] = 0.0 if day_name in _WEEKEND_DAYS else 1.0

    for bucket in ("Morning", "Afternoon", "Evening"):
        features[f"time_bucket_name_{bucket}"] = 0.0
    if tx_time is not None:
        bucket = _time_bucket(tx_time.hour)
        if bucket is not None:
            features[f"time_bucket_name_{bucket}"] = 1.0

    # No OS/payment-method signal exists anywhere in the live app (see module docstring) —
    # always the neutral all-zero default, same for every prediction.
    for name in artifact["selected_features"]:
        if name.startswith("operating_system_") or name.startswith("payment_method_name_"):
            features.setdefault(name, 0.0)

    return {name: features.get(name, 0.0) for name in artifact["selected_features"]}, matched_count


def predict_category(
    description: str, amount: int, tx_date: date, tx_time: time | None,
    balance: int, roll_sum_amount_7d: int,
) -> tuple[int | None, float]:
    """(category_id, confidence) from the live-computed feature set, or (None, 0.0) if the
    model isn't available or prediction fails for any reason. Caller decides what "usable"
    means (see should_use_prediction) — this always returns the model's raw best guess.

    Out-of-distribution guard: every _TFIDF_KEYWORDS pattern missing means the description
    has no signal this model was trained to recognize at all — the tree will still emit
    some prediction (decision trees can't say "I don't know"), so it's capped at a
    below-threshold confidence here rather than trusted, forcing the caller's LLM fallback
    instead of a confident-looking guess on unfamiliar input. Caught live: an unrecognized
    description was otherwise scored 0.67 confidence purely from amount/day features."""
    artifact = _load_model()
    if artifact is None:
        return None, 0.0

    try:
        import pandas as pd

        features, matched_count = _build_features(
            artifact, description, amount, tx_date, tx_time, balance, roll_sum_amount_7d
        )
        x_input = pd.DataFrame([features])[artifact["selected_features"]]
        proba = artifact["model"].predict_proba(x_input)[0]
        pred_idx = int(proba.argmax())
        category_id = pred_idx + 1  # model classes are 0-indexed; category_map/DB ids are 1-indexed
        confidence = float(proba[pred_idx])
        if matched_count == 0:
            confidence = min(confidence, 0.30)
        return category_id, confidence
    except Exception:
        logger.warning("ML category prediction failed", exc_info=True)
        return None, 0.0


def should_use_prediction(category_id: int | None, confidence: float) -> bool:
    """Same confidence bar as the LLM path (settings.classification_confidence_threshold —
    one shared threshold, not a separate ML-specific one) plus a hard exclusion for
    "Others", the model's weakest class (66% precision — see module docstring)."""
    if category_id is None or category_id == _WEAK_CATEGORY_ID:
        return False
    return confidence >= get_settings().classification_confidence_threshold
