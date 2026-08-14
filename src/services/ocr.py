"""Receipt OCR via Gemini vision. Extracts merchant, date, amount, and a
best-matching category from an uploaded receipt image. Never writes
anything; the caller (src/api/ocr.py) returns the result for the user to
review/edit, and only a subsequent explicit confirm creates the transaction."""

import base64
import logging
from datetime import date

from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field

from src.db.models import Category
from src.services.llm import get_llm

logger = logging.getLogger(__name__)


class ReceiptExtraction(BaseModel):
    merchant: str = Field(description="Tên cửa hàng/merchant trên hóa đơn")
    tx_date: date | None = Field(default=None, description="Ngày giao dịch trên hóa đơn")
    amount: int | None = Field(default=None, description="Tổng số tiền thanh toán trên hóa đơn, đơn vị VND")
    category_id: int | None = Field(default=None, description="category_id phù hợp nhất từ danh sách, hoặc null")
    confidence: float = Field(ge=0.0, le=1.0, description="Độ tin cậy tổng thể của việc trích xuất")


def _build_prompt(categories: list[Category]) -> str:
    cat_lines = "\n".join(f'- id={c.id}, tên="{c.name}"' for c in categories if c.type.value == "chi")
    return (
        "Đây là ảnh chụp một hóa đơn/biên lai thanh toán. Hãy trích xuất thông tin giao dịch từ hóa đơn này.\n\n"
        "Danh mục chi tiêu có sẵn (chỉ được chọn category_id từ danh sách này, hoặc null nếu không có "
        "danh mục nào phù hợp rõ ràng):\n"
        f"{cat_lines}\n\n"
        "Trả về tên cửa hàng/merchant, ngày giao dịch, tổng số tiền thanh toán (đơn vị VND, số nguyên "
        "dương), category_id phù hợp nhất, và độ tin cậy tổng thể từ 0 đến 1. Nếu một trường nào đó "
        "không đọc rõ được trên ảnh, để trống (null) thay vì đoán bừa."
    )


async def scan_receipt(image_bytes: bytes, mime_type: str, categories: list[Category]) -> ReceiptExtraction:
    b64 = base64.b64encode(image_bytes).decode()
    message = HumanMessage(
        content=[
            {"type": "text", "text": _build_prompt(categories)},
            {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
        ]
    )
    structured_llm = get_llm().with_structured_output(ReceiptExtraction)
    return await structured_llm.ainvoke([message])
