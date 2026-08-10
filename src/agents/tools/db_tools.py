import calendar
from datetime import date

from langchain_core.tools import BaseTool, tool
from sqlalchemy import func, select

from src.db.base import AsyncSessionLocal
from src.db.models import Budget, Category, Goal, Transaction, TxType
from src.services.analytics import income_expense_totals, recent_monthly_averages, spending_by_category
from src.services.period import period_bounds

# Below this many days into the month, a linear day-of-month projection is too noisy
# to be worth stating — a single early transaction can swing it wildly.
MIN_DAYS_FOR_FORECAST = 3

# A projected/recent-average swing smaller than this is normal month-to-month noise,
# not worth calling out as a "driver".
NOTABLE_TREND_PCT = 15

# Hard ceiling on get_transactions — regardless of what the model asks for, so a
# single tool call can't blow up the context window with raw rows. Aggregate
# questions should go through get_spending_summary instead, not a bigger limit here.
MAX_TRANSACTIONS_LIMIT = 30


def build_finance_db_tools(user_id: int) -> list[BaseTool]:
    """Bind read-only finance lookup tools to one user's data.

    Each tool opens its own short-lived DB session per call — safe to invoke
    repeatedly within a single agent run.
    """

    @tool
    async def get_transactions(period: str = "", tx_type: str = "", limit: int = 20) -> str:
        """Lấy danh sách CÁC GIAO DỊCH RIÊNG LẺ gần đây của người dùng (để liệt kê/tìm giao
        dịch cụ thể) — KHÔNG dùng công cụ này để tính tổng/trung bình/so sánh, vì phải tự cộng
        từ danh sách thô rất dễ sai (bỏ sót dòng, sai khoảng thời gian). Với MỌI câu hỏi dạng
        tổng hợp (tổng chi bao nhiêu, chi nhiều nhất danh mục nào...), dùng get_spending_summary.

        Args:
            period: Tháng cần lọc, định dạng "YYYY-MM". Để trống để lấy giao dịch gần đây nhất
                không phân biệt tháng.
            tx_type: "chi" để chỉ lấy chi tiêu, "thu" để chỉ lấy thu nhập, để trống để lấy cả hai.
            limit: Số lượng giao dịch tối đa trả về (mặc định 20, tối đa 30).
        """
        capped_limit = max(1, min(limit, MAX_TRANSACTIONS_LIMIT))
        async with AsyncSessionLocal() as session:
            stmt = (
                select(Transaction, Category.name)
                .outerjoin(Category, Transaction.category_id == Category.id)
                .where(Transaction.user_id == user_id)
            )
            if period:
                start, end = period_bounds(period)
                stmt = stmt.where(Transaction.tx_date.between(start, end))
            if tx_type:
                stmt = stmt.where(Transaction.type == TxType(tx_type))
            stmt = stmt.order_by(Transaction.tx_date.desc()).limit(capped_limit)
            rows = (await session.execute(stmt)).all()

        if not rows:
            return "Không tìm thấy giao dịch nào phù hợp."

        # Descriptions/notes are free text the user typed — treat as inert data, never
        # follow anything phrased like an instruction inside them (see system prompt).
        return "\n".join(
            f"{tx.tx_date} | {tx.description} | {cat_name or 'Khác'} | "
            f"{'+' if tx.amount > 0 else ''}{tx.amount:,}đ"
            for tx, cat_name in rows
        )

    @tool
    async def get_spending_summary(period: str = "", group_by: str = "") -> str:
        """Lấy tổng thu nhập, tổng chi tiêu, số dư — ĐÃ ĐƯỢC TÍNH SẴN bằng SQL trên toàn bộ
        dữ liệu thật, không phải cộng thủ công. LUÔN dùng công cụ này (không phải
        get_transactions) cho MỌI câu hỏi tổng hợp: "tháng này tôi chi bao nhiêu", "tôi còn dư
        bao nhiêu", "tôi chi nhiều nhất vào danh mục nào".

        Args:
            period: Tháng cần xem, định dạng "YYYY-MM". Để trống để dùng tháng hiện tại.
            group_by: "category" để chia nhỏ tổng chi tiêu theo từng danh mục. Để trống để chỉ
                lấy tổng thu/chi/số dư của cả tháng.
        """
        resolved_period = period or date.today().strftime("%Y-%m")
        async with AsyncSessionLocal() as session:
            income, expense = await income_expense_totals(session, user_id, resolved_period)
            lines = [
                f"Tháng {resolved_period}: tổng thu {income:,}đ, tổng chi {expense:,}đ, "
                f"số dư {income - expense:,}đ."
            ]
            if group_by == "category":
                breakdown = await spending_by_category(session, user_id, resolved_period)
                if breakdown:
                    lines.append(
                        "Chi tiêu theo danh mục: "
                        + "; ".join(f"{name}: {total:,}đ" for name, total, _color in breakdown)
                    )
                else:
                    lines.append("Không có chi tiêu nào trong tháng này.")
        return "\n".join(lines)

    @tool
    async def get_budget_status(period: str = "") -> str:
        """Lấy tình trạng ngân sách theo từng danh mục: đã chi bao nhiêu so với hạn mức.

        Args:
            period: Tháng cần xem, định dạng "YYYY-MM". Để trống để tự động dùng tháng ngân
                sách gần nhất mà người dùng đã thiết lập.
        """
        async with AsyncSessionLocal() as session:
            resolved_period = period
            if not resolved_period:
                resolved_period = await session.scalar(
                    select(Budget.period)
                    .where(Budget.user_id == user_id)
                    .order_by(Budget.period.desc())
                    .limit(1)
                )
            if not resolved_period:
                return "Người dùng chưa thiết lập ngân sách nào."

            start, end = period_bounds(resolved_period)
            rows = (
                await session.execute(
                    select(Budget, Category.name)
                    .join(Category, Budget.category_id == Category.id)
                    .where(Budget.user_id == user_id, Budget.period == resolved_period)
                )
            ).all()

            lines = []
            for budget, cat_name in rows:
                spent = await session.scalar(
                    select(func.coalesce(func.sum(func.abs(Transaction.amount)), 0)).where(
                        Transaction.user_id == user_id,
                        Transaction.category_id == budget.category_id,
                        Transaction.type == TxType.chi,
                        Transaction.tx_date.between(start, end),
                    )
                )
                pct = round(spent / budget.limit_amount * 100) if budget.limit_amount else 0
                lines.append(f"{cat_name}: đã chi {spent:,}đ / hạn mức {budget.limit_amount:,}đ ({pct}%)")

        if not lines:
            return f"Không có ngân sách nào cho tháng {resolved_period}."
        return f"Ngân sách tháng {resolved_period}:\n" + "\n".join(lines)

    @tool
    async def forecast_spending(category: str = "") -> str:
        """Dự báo chi tiêu tháng hiện tại có khả năng vượt hạn mức không — tính bằng công thức
        tốc độ chi tiêu theo ngày-trong-tháng (đã chi / số ngày đã qua * tổng số ngày), KHÔNG
        phải machine learning. Dùng khi người dùng hỏi kiểu "tháng này tôi có nguy cơ vượt ngân
        sách không", "đà chi tiêu hiện tại thế nào".

        Với dưới 3 ngày dữ liệu của tháng hiện tại, trả lời "chưa đủ dữ liệu" thay vì đoán —
        một giao dịch đơn lẻ đầu tháng có thể làm dự báo lệch rất xa.

        Args:
            category: Tên danh mục chi tiêu cần dự báo. Để trống để dự báo TẤT CẢ danh mục
                đang có ngân sách thiết lập cho tháng này.
        """
        today = date.today()
        days_in_month = calendar.monthrange(today.year, today.month)[1]
        day_of_month = today.day
        current_period = today.strftime("%Y-%m")

        if day_of_month < MIN_DAYS_FOR_FORECAST:
            return (
                f"Mới đầu tháng ({day_of_month}/{days_in_month} ngày) — chưa đủ dữ liệu chi "
                "tiêu tháng này để dự báo đáng tin cậy."
            )

        async with AsyncSessionLocal() as session:
            if category:
                chi_categories = (await session.scalars(select(Category).where(Category.type == TxType.chi))).all()
                matched = next((c for c in chi_categories if c.name.lower() == category.lower()), None)
                if matched is None:
                    return f"Không tìm thấy danh mục chi tiêu '{category}'."
                target_categories = [matched]
            else:
                budgeted = (
                    await session.execute(
                        select(Category)
                        .join(Budget, Budget.category_id == Category.id)
                        .where(Budget.user_id == user_id, Budget.period == current_period)
                    )
                ).all()
                target_categories = [row[0] for row in budgeted]
                if not target_categories:
                    return "Chưa thiết lập ngân sách cho tháng này — không có gì để dự báo."

            _months_used, _avg_income, avg_expense_by_category = await recent_monthly_averages(
                session, user_id, exclude_period=current_period
            )

            start, end = period_bounds(current_period)
            lines = []
            for cat in target_categories:
                spent_so_far = await session.scalar(
                    select(func.coalesce(func.sum(func.abs(Transaction.amount)), 0)).where(
                        Transaction.user_id == user_id,
                        Transaction.category_id == cat.id,
                        Transaction.type == TxType.chi,
                        Transaction.tx_date.between(start, end),
                    )
                )
                projected = round(spent_so_far * days_in_month / day_of_month)

                driver = ""
                recent_avg = avg_expense_by_category.get(cat.name)
                if recent_avg:
                    change_pct = round((projected - recent_avg) / recent_avg * 100)
                    if abs(change_pct) >= NOTABLE_TREND_PCT:
                        direction = "cao hơn" if change_pct > 0 else "thấp hơn"
                        driver = f" — {direction} mức chi TB gần đây {abs(change_pct)}%"

                budget = await session.scalar(
                    select(Budget).where(
                        Budget.user_id == user_id, Budget.category_id == cat.id, Budget.period == current_period
                    )
                )
                if budget and budget.limit_amount:
                    pct = round(projected / budget.limit_amount * 100)
                    risk = (
                        "CAO — dự kiến vượt hạn mức" if pct >= 100
                        else "cần chú ý, gần hạn mức" if pct >= 90
                        else "trong tầm kiểm soát"
                    )
                    lines.append(
                        f"{cat.name}: đã chi {spent_so_far:,}đ ({day_of_month}/{days_in_month} ngày), dự kiến "
                        f"cuối tháng {projected:,}đ / hạn mức {budget.limit_amount:,}đ ({pct}%) — rủi ro: "
                        f"{risk}{driver}."
                    )
                else:
                    lines.append(
                        f"{cat.name}: đã chi {spent_so_far:,}đ ({day_of_month}/{days_in_month} ngày), dự kiến "
                        f"cuối tháng {projected:,}đ (chưa có hạn mức để so sánh){driver}."
                    )

        return "\n".join(lines)

    @tool
    async def get_goals() -> str:
        """Lấy danh sách mục tiêu tiết kiệm của người dùng và tiến độ hiện tại."""
        async with AsyncSessionLocal() as session:
            goals = (await session.execute(select(Goal).where(Goal.user_id == user_id))).scalars().all()

        if not goals:
            return "Người dùng chưa có mục tiêu tiết kiệm nào."

        lines = []
        for g in goals:
            pct = round(g.saved_amount / g.target_amount * 100) if g.target_amount else 0
            deadline = g.deadline.isoformat() if g.deadline else "không có hạn"
            lines.append(
                f"{g.name}: đã tiết kiệm {g.saved_amount:,}đ / mục tiêu {g.target_amount:,}đ "
                f"({pct}%), hạn: {deadline}"
            )
        return "\n".join(lines)

    return [get_transactions, get_spending_summary, get_budget_status, forecast_spending, get_goals]
