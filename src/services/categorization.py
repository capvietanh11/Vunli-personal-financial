"""AI-assisted category suggestions for CSV rows that didn't exact-match a
category (typical of a real bank statement export, which has no category
column at all — only a raw description). Never writes anything; only returns
suggestions for the caller to attach to preview rows, which the user reviews
and can override before confirming the import.

Fails soft: any missing API key, network error, or malformed model output
just yields no suggestions rather than breaking the CSV preview."""

import logging

from pydantic import BaseModel, Field

from src.db.models import Category, TxType
from src.models.schemas import CsvImportRow
from src.services.llm import get_llm, llm_api_key_configured

logger = logging.getLogger(__name__)

MAX_ROWS_PER_CALL = 200


class _RowSuggestion(BaseModel):
    row_number: int = Field(description="row_number of the transaction being classified")
    category_id: int | None = Field(description="Best-matching category id from the provided list, or null if none fit")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence from 0 to 1 that this category is correct")


class _CategorizationOutput(BaseModel):
    suggestions: list[_RowSuggestion]


def _build_prompt(rows: list[CsvImportRow], categories: list[Category]) -> str:
    cat_lines = "\n".join(f"- id={c.id}, tên=\"{c.name}\", loại={c.type.value}" for c in categories)
    row_lines = "\n".join(
        f"- row_number={r.row_number}, loại={r.type.value if r.type else ''}, "
        f'nội dung="{r.description}", ghi chú="{r.note or ""}"'
        for r in rows
    )
    return (
        "Bạn đang phân loại các giao dịch tài chính từ file sao kê ngân hàng vào danh mục có sẵn.\n"
        "Danh mục có sẵn (chỉ được chọn category_id từ danh sách này, và loại danh mục phải khớp "
        "với loại giao dịch — chi đi với danh mục chi, thu đi với danh mục thu):\n"
        f"{cat_lines}\n\n"
        "Giao dịch cần phân loại:\n"
        f"{row_lines}\n\n"
        "Với mỗi giao dịch, trả về category_id phù hợp nhất, hoặc null nếu không có danh mục nào "
        "phù hợp rõ ràng. Đừng đoán bừa — nếu không chắc, trả về confidence thấp hoặc category_id null."
    )


async def suggest_categories(
    rows: list[CsvImportRow], categories: list[Category]
) -> dict[int, tuple[int, float]]:
    """Returns {row_number: (category_id, confidence)} for rows the model was willing to classify."""
    candidates = [r for r in rows if r.valid and r.matched_category_id is None][:MAX_ROWS_PER_CALL]
    if not candidates:
        return {}

    if not llm_api_key_configured():
        return {}

    try:
        structured_llm = get_llm().with_structured_output(_CategorizationOutput)
        result = await structured_llm.ainvoke(_build_prompt(candidates, categories))
    except Exception:
        logger.warning("AI category suggestion failed; falling back to no suggestions", exc_info=True)
        return {}

    valid_ids = {c.id for c in categories}
    candidate_row_numbers = {r.row_number for r in candidates}
    return {
        s.row_number: (s.category_id, s.confidence)
        for s in result.suggestions
        if s.category_id in valid_ids and s.row_number in candidate_row_numbers
    }


class _SingleCategorization(BaseModel):
    category_id: int | None = Field(description="Best-matching category id from the provided list, or null if none fit")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence from 0 to 1 that this category is correct")


async def suggest_category_for_transaction(
    description: str, tx_type: TxType, categories: list[Category]
) -> tuple[int | None, float]:
    """Single-transaction variant of suggest_categories, used by the SePay webhook
    (src/services/bank_sync.py) to classify one bank-synced transaction at receive
    time rather than in a CSV batch. Same fail-soft contract: returns (None, 0.0)
    on any missing API key, network error, or malformed model output — the caller
    is responsible for marking the transaction needs_review in that case, never for
    dropping it (see src/api/sepay.py)."""
    same_type = [c for c in categories if c.type == tx_type]
    if not same_type or not llm_api_key_configured():
        return None, 0.0

    cat_lines = "\n".join(f'- id={c.id}, tên="{c.name}"' for c in same_type)
    prompt = (
        "Bạn đang phân loại một giao dịch tài chính vào danh mục có sẵn.\n"
        "Danh mục có sẵn (chỉ được chọn category_id từ danh sách này):\n"
        f"{cat_lines}\n\n"
        f'Nội dung giao dịch: "{description}"\n\n'
        "Trả về category_id phù hợp nhất, hoặc null nếu không có danh mục nào phù hợp rõ ràng. "
        "Đừng đoán bừa — nếu không chắc, trả về confidence thấp hoặc category_id null."
    )
    try:
        structured_llm = get_llm().with_structured_output(_SingleCategorization)
        result = await structured_llm.ainvoke(prompt)
    except Exception:
        logger.warning("AI category suggestion failed for a SePay transaction", exc_info=True)
        return None, 0.0

    valid_ids = {c.id for c in same_type}
    if result.category_id not in valid_ids:
        return None, result.confidence
    return result.category_id, result.confidence
