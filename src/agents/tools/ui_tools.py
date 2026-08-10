from langchain_core.tools import BaseTool, tool
from sqlalchemy import select

from src.db.base import AsyncSessionLocal
from src.db.models import Transaction
from src.services.analytics import spending_by_category


@tool
def request_user_input(input_type: str, prompt: str, options: list[str] | None = None) -> str:
    """Yêu cầu người dùng cung cấp thông tin qua một giao diện tương tác thật trong khung
    chat (lịch chọn ngày, danh sách lựa chọn dạng nút bấm, ô nhập số tiền, hoặc nút xác
    nhận có/không) — thay vì hỏi bằng văn bản tự do rồi tự đoán câu trả lời.

    Dùng công cụ này khi cần người dùng cung cấp:
    - Một ngày cụ thể (input_type="date", ví dụ hạn hoàn thành mục tiêu tiết kiệm).
    - Chọn 1 trong nhiều lựa chọn liệt kê sẵn (input_type="choice", PHẢI kèm options).
    - Một số tiền (input_type="amount").
    - Xác nhận có/không cho một hành động (input_type="confirm").

    Đây là MỘT công cụ dùng cho cả 4 kiểu nhập liệu — không gọi công cụ khác để hỏi ngày/lựa
    chọn/số tiền/xác nhận. Sau khi gọi, hãy DỪNG LẠI và chờ người dùng trả lời qua giao diện ở
    lượt tiếp theo — KHÔNG tự đoán câu trả lời thay người dùng.

    Args:
        input_type: "date", "choice", "amount", hoặc "confirm".
        prompt: Câu hỏi ngắn gọn hiển thị cho người dùng
            (ví dụ: "Bạn muốn hoàn thành mục tiêu vào ngày nào?").
        options: Danh sách lựa chọn hiển thị dạng nút bấm — CHỈ dùng khi input_type="choice"
            (ví dụ: ["Ăn uống", "Giải trí", "Mua sắm"]). Bỏ trống với các input_type khác.
    """
    if input_type not in ("date", "choice", "amount", "confirm"):
        return f"input_type '{input_type}' không hợp lệ. Dùng 'date', 'choice', 'amount', hoặc 'confirm'."
    return "Đã hiển thị giao diện nhập liệu cho người dùng trong khung chat."


def build_chart_tools(user_id: int) -> list[BaseTool]:
    """Tools that render a real chart in the chat UI instead of a text description.

    The numbers (and category colors) are computed here from the DB, then stashed as
    the ToolMessage's `artifact` — the model never sees or restates them as its own
    content, so the chart the frontend draws can't drift from the model's wording.
    """

    @tool(response_format="content_and_artifact")
    async def request_chart(chart_type: str, period: str = "") -> tuple[str, dict]:
        """Hiển thị một biểu đồ trực quan trong khung chat, dùng số liệu thật tính từ dữ liệu
        của người dùng — KHÔNG phải do bạn ước lượng hay mô tả bằng văn bản.

        Dùng công cụ này khi người dùng muốn "xem biểu đồ", "vẽ biểu đồ", hoặc khi trực quan
        hóa sẽ giúp họ hiểu số liệu rõ hơn là một đoạn văn bản liệt kê con số. Sau khi gọi,
        chỉ cần nhận xét ngắn gọn về biểu đồ đã hiển thị, không cần liệt kê lại toàn bộ số liệu.

        Args:
            chart_type: "spending_by_category" (tỉ lệ chi tiêu theo danh mục, biểu đồ tròn)
                hoặc "income_expense_trend" (thu nhập vs chi tiêu theo tháng, biểu đồ cột,
                luôn lấy 6 tháng gần nhất).
            period: Tháng cần xem cho "spending_by_category", định dạng "YYYY-MM". Bỏ qua
                (không dùng) với "income_expense_trend". Để trống để tự dùng tháng gần nhất
                có giao dịch.
        """
        async with AsyncSessionLocal() as session:
            if chart_type == "spending_by_category":
                resolved_period = period
                if not resolved_period:
                    latest_date = await session.scalar(
                        select(Transaction.tx_date)
                        .where(Transaction.user_id == user_id)
                        .order_by(Transaction.tx_date.desc())
                        .limit(1)
                    )
                    if not latest_date:
                        return "Người dùng chưa có giao dịch nào, không thể vẽ biểu đồ.", {}
                    resolved_period = latest_date.strftime("%Y-%m")

                breakdown = await spending_by_category(session, user_id, resolved_period)
                if not breakdown:
                    return f"Không có chi tiêu nào trong tháng {resolved_period} để vẽ biểu đồ.", {}

                points = [{"label": name, "value": total, "color": color} for name, total, color in breakdown]
                summary = "; ".join(f"{p['label']}: {p['value']:,}đ" for p in points)
                content = f"Đã hiển thị biểu đồ chi tiêu theo danh mục tháng {resolved_period}. Số liệu: {summary}."
                return content, {
                    "chart_type": "pie",
                    "title": f"Chi tiêu theo danh mục — Tháng {resolved_period}",
                    "data": points,
                }

            if chart_type == "income_expense_trend":
                rows = (
                    await session.execute(
                        select(Transaction.tx_date, Transaction.amount).where(Transaction.user_id == user_id)
                    )
                ).all()
                if not rows:
                    return "Người dùng chưa có giao dịch nào, không thể vẽ biểu đồ.", {}

                buckets: dict[str, dict[str, int]] = {}
                for tx_date, amount in rows:
                    key = tx_date.strftime("%Y-%m")
                    bucket = buckets.setdefault(key, {"income": 0, "expense": 0})
                    if amount > 0:
                        bucket["income"] += amount
                    else:
                        bucket["expense"] += abs(amount)

                months = sorted(buckets)[-6:]
                points = [
                    {"label": f"T{int(m.split('-')[1])}", "income": buckets[m]["income"], "expense": buckets[m]["expense"]}
                    for m in months
                ]
                summary = "; ".join(f"{p['label']}: thu {p['income']:,}đ, chi {p['expense']:,}đ" for p in points)
                content = f"Đã hiển thị biểu đồ thu nhập và chi tiêu theo tháng. Số liệu: {summary}."
                return content, {
                    "chart_type": "bar",
                    "title": "Thu nhập vs Chi tiêu theo tháng",
                    "data": points,
                }

            return (
                f"Loại biểu đồ '{chart_type}' không được hỗ trợ. Dùng 'spending_by_category' hoặc "
                "'income_expense_trend'.",
                {},
            )

    return [request_chart]
