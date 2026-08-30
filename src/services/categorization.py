"""AI-assisted category suggestions for CSV rows that didn't exact-match a
category (typical of a real bank statement export, which has no category
column at all — only a raw description). Never writes anything; only returns
suggestions for the caller to attach to preview rows, which the user reviews
and can override before confirming the import.

Also extracts a clean merchant/payee name (e.g. "MBBANK.499384.CIRCLEK HCMC"
-> "Circle K") in the same call — piggybacked here rather than a separate LLM
call since every call site already classifies the same description, so this
adds no extra cost or latency. Same discipline as category suggestions: null
rather than a guessed name when the description doesn't clearly identify one.

Fails soft: any missing API key, network error, or malformed model output
just yields no suggestions rather than breaking the CSV preview.

Tier 1 is the offline LightGBM pre-filter (src/services/ml_categorization.py,
kill-switched via settings.ml_categorization_enabled) — a confident,
non-"Others" prediction skips the LLM entirely (no cost, no latency, no merchant
name since the model was never trained to extract one). Only rows it isn't
confident about fall through to Tier 2 (the LLM), same as before this tier
existed."""

import logging
from dataclasses import dataclass
from datetime import date, time
from typing import Literal

from pydantic import BaseModel, Field

from src.config import get_settings
from src.db.models import Category, TxType
from src.models.schemas import CsvImportRow
from src.services.llm import get_llm, llm_api_key_configured
from src.services.ml_categorization import predict_category, should_use_prediction
from src.services.pii import mask_pii

logger = logging.getLogger(__name__)

MAX_ROWS_PER_CALL = 200

_MERCHANT_FIELD = Field(
    default=None,
    description="Tên merchant/người bán sạch, ngắn gọn, rút ra từ nội dung giao dịch gốc "
    '(vd "Circle K", "Highlands Coffee", "Netflix") — null nếu nội dung không xác định rõ ràng '
    "một merchant cụ thể (vd chỉ có số tài khoản, hoặc mô tả chung chung). KHÔNG bịa tên.",
)


class _RowSuggestion(BaseModel):
    row_number: int = Field(description="row_number of the transaction being classified")
    category_id: int | None = Field(description="Best-matching category id from the provided list, or null if none fit")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence from 0 to 1 that this category is correct")
    merchant: str | None = _MERCHANT_FIELD


class _CategorizationOutput(BaseModel):
    suggestions: list[_RowSuggestion]


@dataclass(frozen=True)
class CategorySuggestion:
    category_id: int | None
    confidence: float
    merchant: str | None = None
    # Which tier produced this -- "ml" (Tier 1, src/services/ml_categorization.py) or
    # "llm" (Tier 2). Callers with no human review step before a suggestion is committed
    # (currently only bank_sync.py's SePay webhook) need this: the ML tier's confidence
    # is a raw tree-leaf probability, not a calibrated correctness estimate, so it isn't
    # trusted to auto-commit there no matter how high -- see bank_sync.py.
    source: Literal["ml", "llm"] = "llm"


def _build_prompt(rows: list[CsvImportRow], categories: list[Category]) -> str:
    cat_lines = "\n".join(f"- id={c.id}, tên=\"{c.name}\", loại={c.type.value}" for c in categories)
    row_lines = "\n".join(
        f"- row_number={r.row_number}, loại={r.type.value if r.type else ''}, "
        f'nội dung="{mask_pii(r.description)}", ghi chú="{mask_pii(r.note) or ""}"'
        for r in rows
    )
    return (
        "Bạn đang phân loại các giao dịch tài chính từ file sao kê ngân hàng vào danh mục có sẵn.\n"
        "Danh mục có sẵn (chỉ được chọn category_id từ danh sách này, và loại danh mục phải khớp "
        "với loại giao dịch — chi đi với danh mục chi, thu đi với danh mục thu):\n"
        f"{cat_lines}\n\n"
        "Giao dịch cần phân loại:\n"
        f"{row_lines}\n\n"
        "Với mỗi giao dịch, trả về category_id phù hợp nhất (hoặc null nếu không có danh mục nào "
        "phù hợp rõ ràng — đừng đoán bừa, nếu không chắc thì trả về confidence thấp hoặc category_id "
        "null), và merchant là tên merchant/người bán sạch rút ra được từ nội dung (null nếu không "
        "rõ ràng, không bịa)."
    )


async def suggest_categories(
    rows: list[CsvImportRow], categories: list[Category]
) -> dict[int, CategorySuggestion]:
    """Returns {row_number: CategorySuggestion} for rows the model was willing to classify."""
    candidates = [r for r in rows if r.valid and r.matched_category_id is None][:MAX_ROWS_PER_CALL]
    if not candidates:
        return {}

    valid_ids = {c.id for c in categories}
    suggestions: dict[int, CategorySuggestion] = {}
    unresolved = candidates
    if get_settings().ml_categorization_enabled:
        unresolved = []
        for r in candidates:
            cat_id, confidence = predict_category(
                description=r.description or "", amount=r.amount or 0, tx_date=r.tx_date or date.today(),
                tx_time=r.tx_time, balance=0, roll_sum_amount_7d=0,
            )
            if should_use_prediction(cat_id, confidence) and cat_id in valid_ids:
                suggestions[r.row_number] = CategorySuggestion(category_id=cat_id, confidence=confidence, source="ml")
            else:
                unresolved.append(r)
        if not unresolved:
            return suggestions

    if not llm_api_key_configured():
        return suggestions

    try:
        structured_llm = get_llm().with_structured_output(_CategorizationOutput)
        result = await structured_llm.ainvoke(_build_prompt(unresolved, categories))
    except Exception:
        logger.warning("AI category suggestion failed; returning whatever Tier 1 already found", exc_info=True)
        return suggestions

    unresolved_row_numbers = {r.row_number for r in unresolved}
    for s in result.suggestions:
        if s.row_number in unresolved_row_numbers:
            suggestions[s.row_number] = CategorySuggestion(
                category_id=s.category_id if s.category_id in valid_ids else None,
                confidence=s.confidence,
                merchant=s.merchant,
                source="llm",
            )
    return suggestions


class _SingleCategorization(BaseModel):
    category_id: int | None = Field(description="Best-matching category id from the provided list, or null if none fit")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence from 0 to 1 that this category is correct")
    merchant: str | None = _MERCHANT_FIELD


async def suggest_category_for_transaction(
    description: str,
    tx_type: TxType,
    categories: list[Category],
    *,
    amount: int = 0,
    tx_date: date | None = None,
    tx_time: time | None = None,
) -> CategorySuggestion:
    """Single-transaction variant of suggest_categories, used by the SePay webhook
    (src/services/bank_sync.py), the agent's propose_create_transaction fallback
    (src/agents/tools/action_tools.py), and the recurring-detection fallback
    (src/services/recurring.py) to classify one transaction at a time rather than in
    a CSV batch. Same fail-soft contract: returns CategorySuggestion(None, 0.0, None)
    on any missing API key, network error, or malformed model output — the caller is
    responsible for marking the transaction needs_review in that case, never for
    dropping it.

    amount/tx_date/tx_time are optional (Tier 1's model features degrade gracefully
    without them, same as an unmatched OS/payment-method field) — pass them when the
    caller already has real values on hand rather than defaulting to 0/today."""
    same_type = [c for c in categories if c.type == tx_type]
    if not same_type:
        return CategorySuggestion(None, 0.0, None)

    if get_settings().ml_categorization_enabled:
        cat_id, confidence = predict_category(
            description=description, amount=amount, tx_date=tx_date or date.today(), tx_time=tx_time,
            balance=0, roll_sum_amount_7d=0,
        )
        valid_ids = {c.id for c in same_type}
        if should_use_prediction(cat_id, confidence) and cat_id in valid_ids:
            return CategorySuggestion(cat_id, confidence, source="ml")

    if not llm_api_key_configured():
        return CategorySuggestion(None, 0.0, None)

    cat_lines = "\n".join(f'- id={c.id}, tên="{c.name}"' for c in same_type)
    prompt = (
        "Bạn đang phân loại một giao dịch tài chính vào danh mục có sẵn.\n"
        "Danh mục có sẵn (chỉ được chọn category_id từ danh sách này):\n"
        f"{cat_lines}\n\n"
        f'Nội dung giao dịch: "{mask_pii(description)}"\n\n'
        "Trả về category_id phù hợp nhất, hoặc null nếu không có danh mục nào phù hợp rõ ràng. "
        "Đừng đoán bừa — nếu không chắc, trả về confidence thấp hoặc category_id null. Trả về thêm "
        "merchant là tên merchant/người bán sạch rút ra được từ nội dung, null nếu không rõ ràng."
    )
    try:
        structured_llm = get_llm().with_structured_output(_SingleCategorization)
        result = await structured_llm.ainvoke(prompt)
    except Exception:
        logger.warning("AI category suggestion failed for a transaction", exc_info=True)
        return CategorySuggestion(None, 0.0, None)

    valid_ids = {c.id for c in same_type}
    category_id = result.category_id if result.category_id in valid_ids else None
    return CategorySuggestion(category_id, result.confidence, result.merchant, source="llm")
