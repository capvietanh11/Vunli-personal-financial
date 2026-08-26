"""Receipt OCR via Gemini vision. Extracts merchant, date, amount, and a
best-matching category from an uploaded receipt image. Never writes
anything; the caller (src/api/ocr.py) returns the result for the user to
review/edit, and only a subsequent explicit confirm creates the transaction."""

import base64
import logging
from dataclasses import dataclass
from datetime import date

from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field

from src.db.models import Category
from src.services.llm import get_llm

logger = logging.getLogger(__name__)


class ReceiptExtraction(BaseModel):
    is_receipt: bool = Field(
        description="true nếu ảnh này thực sự là hóa đơn/biên lai thanh toán có thể đọc được nội dung; "
        "false nếu ảnh không phải hóa đơn (ảnh khác không liên quan, ảnh mờ/trống không đọc được gì)"
    )
    merchant: str = Field(description="Tên cửa hàng/merchant trên hóa đơn — để trống nếu is_receipt=false")
    tx_date: date | None = Field(default=None, description="Ngày giao dịch trên hóa đơn")
    amount: int | None = Field(default=None, description="Tổng số tiền thanh toán trên hóa đơn, đơn vị VND")
    category_id: int | None = Field(default=None, description="category_id phù hợp nhất từ danh sách, hoặc null")
    confidence: float = Field(ge=0.0, le=1.0, description="Độ tin cậy tổng thể của việc trích xuất")


def _build_prompt(categories: list[Category]) -> str:
    cat_lines = "\n".join(f'- id={c.id}, tên="{c.name}"' for c in categories if c.type.value == "chi")
    return (
        "Ảnh này ĐƯỢC NGƯỜI DÙNG KHAI là hóa đơn/biên lai thanh toán, nhưng bạn PHẢI tự xác minh thật "
        "kỹ trước khi tin — đừng mặc định đúng. Đặt is_receipt=true CHỈ KHI ảnh thực sự là hóa đơn/biên "
        "lai/sao kê thanh toán có thể đọc được nội dung; đặt is_receipt=false nếu ảnh là thứ khác (ảnh "
        "chân dung, phong cảnh, ảnh chụp màn hình không liên quan, tài liệu khác...) hoặc quá mờ/thiếu "
        "để xác định là hóa đơn. Khi is_receipt=false, để merchant rỗng và các trường số/ngày là null — "
        "ĐỪNG bịa thông tin cho một ảnh không phải hóa đơn.\n\n"
        "Nếu is_receipt=true, hãy trích xuất thông tin giao dịch từ hóa đơn.\n\n"
        "Danh mục chi tiêu có sẵn (chỉ được chọn category_id từ danh sách này, hoặc null nếu không có "
        "danh mục nào phù hợp rõ ràng):\n"
        f"{cat_lines}\n\n"
        "Trả về tên cửa hàng/merchant, ngày giao dịch, tổng số tiền thanh toán (đơn vị VND, số nguyên "
        "dương), category_id phù hợp nhất, và độ tin cậy tổng thể từ 0 đến 1. Nếu một trường nào đó "
        "không đọc rõ được trên ảnh, để trống (null) thay vì đoán bừa."
    )


@dataclass
class ReceiptScanResult:
    extraction: ReceiptExtraction
    # Token usage off the underlying model call, for cost tracking (src/api/ocr.py logs
    # an AgentLog row from these) — None when the provider doesn't report usage_metadata.
    prompt_tokens: int | None
    completion_tokens: int | None


async def scan_receipt(image_bytes: bytes, mime_type: str, categories: list[Category]) -> ReceiptScanResult:
    b64 = base64.b64encode(image_bytes).decode()
    message = HumanMessage(
        content=[
            {"type": "text", "text": _build_prompt(categories)},
            {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
        ]
    )
    # include_raw=True to also get the raw AIMessage (and its usage_metadata) alongside
    # the parsed extraction — with the default include_raw=False, token usage is thrown
    # away with no way to recover it, which is exactly the cost-tracking gap this fixes.
    structured_llm = get_llm().with_structured_output(ReceiptExtraction, include_raw=True)
    result = await structured_llm.ainvoke([message])
    if result["parsed"] is None:
        raise ValueError(f"OCR structured output parsing failed: {result.get('parsing_error')}")

    usage = getattr(result["raw"], "usage_metadata", None) or {}
    return ReceiptScanResult(
        extraction=result["parsed"],
        prompt_tokens=usage.get("input_tokens"),
        completion_tokens=usage.get("output_tokens"),
    )
