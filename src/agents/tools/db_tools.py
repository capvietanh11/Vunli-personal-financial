from langchain_core.tools import BaseTool, tool
from sqlalchemy import func, select

from src.db.base import AsyncSessionLocal
from src.db.models import Budget, Category, Goal, Transaction, TxType
from src.services.period import period_bounds


def build_finance_db_tools(user_id: int) -> list[BaseTool]:
    """Bind read-only finance lookup tools to one user's data.

    Each tool opens its own short-lived DB session per call — safe to invoke
    repeatedly within a single agent run.
    """

    @tool
    async def get_transactions(period: str = "", tx_type: str = "", limit: int = 20) -> str:
        """Lấy danh sách giao dịch gần đây của người dùng.

        Args:
            period: Tháng cần lọc, định dạng "YYYY-MM". Để trống để lấy giao dịch gần đây nhất
                không phân biệt tháng.
            tx_type: "chi" để chỉ lấy chi tiêu, "thu" để chỉ lấy thu nhập, để trống để lấy cả hai.
            limit: Số lượng giao dịch tối đa trả về (mặc định 20).
        """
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
            stmt = stmt.order_by(Transaction.tx_date.desc()).limit(limit)
            rows = (await session.execute(stmt)).all()

        if not rows:
            return "Không tìm thấy giao dịch nào phù hợp."

        return "\n".join(
            f"{tx.tx_date} | {tx.description} | {cat_name or 'Khác'} | "
            f"{'+' if tx.amount > 0 else ''}{tx.amount:,}đ"
            for tx, cat_name in rows
        )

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

    return [get_transactions, get_budget_status, get_goals]
