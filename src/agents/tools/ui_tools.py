from datetime import date

from langchain_core.tools import BaseTool, tool
from sqlalchemy import func, select

from src.db.base import AsyncSessionLocal
from src.db.models import Budget, Category, Goal, Transaction, TxType
from src.services.analytics import income_expense_totals, spending_by_category
from src.services.period import period_bounds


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


@tool
def suggest_replies(suggestions: list[str]) -> str:
    """Gợi ý 2-4 câu tiếp theo ngắn gọn, đúng ngữ cảnh nội dung vừa trao đổi, hiển thị dưới
    dạng nút bấm để người dùng chọn nhanh thay vì phải tự gõ — ví dụ sau khi trả lời về ngân
    sách một danh mục, gợi ý 'Nhắc khi gần hết ngân sách', 'Thêm ngân sách mục khác'.

    Chỉ gọi công cụ này khi có gợi ý THẬT SỰ liên quan trực tiếp tới nội dung vừa trả lời —
    không gọi cho lời chào chung chung, và không bịa gợi ý không liên quan tới cuộc trò chuyện.
    Mỗi gợi ý PHẢI là một câu người dùng có thể bấm để gửi thẳng làm tin nhắn tiếp theo (viết
    ở ngôi thứ nhất, ngắn gọn, tối đa khoảng 6 từ nếu có thể).

    Args:
        suggestions: Danh sách 2-4 gợi ý ngắn gọn.
    """
    return "Đã hiển thị các gợi ý tiếp theo cho người dùng."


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


def build_dashboard_tools(user_id: int) -> list[BaseTool]:
    """Tool that renders a compact financial overview widget in the chat UI — every
    number computed here from the DB the same way the full /user/dashboard page is,
    stashed as the ToolMessage's artifact so the model can't restate a drifted figure."""

    @tool(response_format="content_and_artifact")
    async def request_dashboard_summary(period: str = "") -> tuple[str, dict]:
        """Hiển thị một widget tổng quan tài chính thu gọn ngay trong khung chat: thu/chi/số
        dư, tỉ lệ tiết kiệm, danh mục chi nhiều nhất, tình trạng ngân sách, và tiến độ mục tiêu
        tiết kiệm — tất cả tính thẳng từ dữ liệu thật của người dùng.

        Dùng công cụ này khi người dùng hỏi tổng quan kiểu "tình hình tài chính tháng này thế
        nào", "cho tôi xem tổng quan/dashboard", thay vì liệt kê từng con số rời rạc bằng văn
        bản dài dòng. Nếu người dùng chỉ hỏi MỘT khía cạnh cụ thể (chỉ ngân sách, chỉ mục
        tiêu, chỉ biểu đồ), dùng công cụ chuyên biệt tương ứng thay vì công cụ này.

        Args:
            period: Tháng cần xem, định dạng "YYYY-MM". Để trống để dùng tháng hiện tại.
        """
        resolved_period = period or date.today().strftime("%Y-%m")
        async with AsyncSessionLocal() as session:
            income, expense = await income_expense_totals(session, user_id, resolved_period)
            balance = income - expense
            savings_rate = round((income - expense) / income * 100, 1) if income > 0 else None

            breakdown = await spending_by_category(session, user_id, resolved_period)
            top_category = {"name": breakdown[0][0], "amount": breakdown[0][1]} if breakdown else None

            start, end = period_bounds(resolved_period)
            budgets = (
                await session.execute(select(Budget).where(Budget.user_id == user_id, Budget.period == resolved_period))
            ).scalars().all()
            over_limit = 0
            for b in budgets:
                spent = await session.scalar(
                    select(func.coalesce(func.sum(func.abs(Transaction.amount)), 0)).where(
                        Transaction.user_id == user_id,
                        Transaction.category_id == b.category_id,
                        Transaction.type == TxType.chi,
                        Transaction.tx_date.between(start, end),
                    )
                )
                if b.limit_amount and spent > b.limit_amount:
                    over_limit += 1

            goals = (await session.execute(select(Goal).where(Goal.user_id == user_id))).scalars().all()

        artifact = {
            "period": resolved_period,
            "income": income,
            "expense": expense,
            "balance": balance,
            "savings_rate": savings_rate,
            "top_category": top_category,
            "budget": {"total": len(budgets), "over_limit": over_limit},
            "goals": {
                "count": len(goals),
                "total_saved": sum(g.saved_amount for g in goals),
                "total_target": sum(g.target_amount for g in goals),
            },
        }
        content = (
            f"Đã hiển thị tổng quan tài chính tháng {resolved_period}: thu {income:,}đ, chi {expense:,}đ, "
            f"số dư {balance:,}đ."
        )
        return content, artifact

    return [request_dashboard_summary]


def build_budget_card_tools(user_id: int) -> list[BaseTool]:
    """Tool that renders a single-category budget status card in the chat UI — computed
    from the DB the same way /user/budget is, stashed as the ToolMessage's artifact."""

    @tool(response_format="content_and_artifact")
    async def request_budget_card(category: str, period: str = "") -> tuple[str, dict]:
        """Hiển thị một thẻ ngân sách thu gọn ngay trong khung chat cho MỘT danh mục cụ thể:
        đã chi bao nhiêu / hạn mức, còn lại bao nhiêu, còn bao nhiêu ngày trong kỳ.

        Dùng công cụ này khi người dùng hỏi về ngân sách của MỘT danh mục cụ thể (ví dụ "ngân
        sách ăn uống thế nào", "tôi còn bao nhiêu tiền cho mua sắm tháng này") — thay vì trả
        lời bằng văn bản. Nếu người dùng hỏi về nhiều danh mục hoặc toàn bộ ngân sách cùng lúc,
        dùng `get_budget_status` thay vì công cụ này.

        Args:
            category: Tên danh mục chi tiêu cần xem (ví dụ "Ăn uống").
            period: Tháng cần xem, định dạng "YYYY-MM". Để trống để dùng tháng hiện tại.
        """
        resolved_period = period or date.today().strftime("%Y-%m")
        async with AsyncSessionLocal() as session:
            # Matched in Python, not SQL — SQLite's LOWER() doesn't fold Vietnamese
            # diacritics, so func.lower() would silently never match here.
            chi_categories = (await session.scalars(select(Category).where(Category.type == TxType.chi))).all()
            cat = next((c for c in chi_categories if c.name.lower() == category.lower()), None)
            if cat is None:
                return f"Không tìm thấy danh mục chi tiêu '{category}'.", {}

            budget = await session.scalar(
                select(Budget).where(
                    Budget.user_id == user_id, Budget.category_id == cat.id, Budget.period == resolved_period
                )
            )
            if budget is None:
                return f"Chưa có ngân sách cho danh mục '{cat.name}' trong tháng {resolved_period}.", {}

            start, end = period_bounds(resolved_period)
            spent = await session.scalar(
                select(func.coalesce(func.sum(func.abs(Transaction.amount)), 0)).where(
                    Transaction.user_id == user_id,
                    Transaction.category_id == cat.id,
                    Transaction.type == TxType.chi,
                    Transaction.tx_date.between(start, end),
                )
            )

        remaining = budget.limit_amount - spent
        days_left = max(0, (end - date.today()).days)

        artifact = {
            "category": cat.name,
            "icon": cat.icon,
            "color": cat.color,
            "period": resolved_period,
            "spent": spent,
            "limit": budget.limit_amount,
            "remaining": remaining,
            "days_left": days_left,
        }
        content = (
            f"Đã hiển thị thẻ ngân sách '{cat.name}' tháng {resolved_period}: đã chi {spent:,}đ / "
            f"hạn mức {budget.limit_amount:,}đ, còn lại {remaining:,}đ."
        )
        return content, artifact

    return [request_budget_card]
