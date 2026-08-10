from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Category, Transaction, TxType
from src.services.period import period_bounds


async def income_expense_totals(session: AsyncSession, user_id: int, period: str) -> tuple[int, int]:
    """(total_income, total_expense) for one calendar month, both summed in SQL —
    the one code path every tool/report that needs a real monthly total should call,
    so the numbers can't drift between callers."""
    start, end = period_bounds(period)
    income = await session.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.user_id == user_id, Transaction.type == TxType.thu, Transaction.tx_date.between(start, end)
        )
    )
    expense = await session.scalar(
        select(func.coalesce(func.sum(func.abs(Transaction.amount)), 0)).where(
            Transaction.user_id == user_id, Transaction.type == TxType.chi, Transaction.tx_date.between(start, end)
        )
    )
    return int(income or 0), int(expense or 0)


async def spending_by_category(session: AsyncSession, user_id: int, period: str) -> list[tuple[str, int, str]]:
    """(category_name, total_expense, color) for one calendar month, sorted by total
    desc. Uncategorized transactions (category_id NULL) group under "Khác", matching
    how the rest of the app treats them."""
    start, end = period_bounds(period)
    rows = (
        await session.execute(
            select(Transaction, Category.name, Category.color)
            .outerjoin(Category, Transaction.category_id == Category.id)
            .where(
                Transaction.user_id == user_id,
                Transaction.type == TxType.chi,
                Transaction.tx_date.between(start, end),
            )
        )
    ).all()

    totals: dict[str, list] = {}
    for tx, cat_name, cat_color in rows:
        name = cat_name or "Khác"
        bucket = totals.setdefault(name, [0, cat_color or "#94a3b8"])
        bucket[0] += abs(tx.amount)

    return sorted(((name, total, color) for name, (total, color) in totals.items()), key=lambda t: -t[1])


async def recent_monthly_averages(
    session: AsyncSession, user_id: int, max_months: int = 3, exclude_period: str | None = None
) -> tuple[list[str], int, dict[str, int]]:
    """Average monthly income and average monthly expense-per-category, over the most
    recent `max_months` calendar months that actually have transaction data — months
    with zero transactions are skipped rather than diluting the average toward zero.

    `exclude_period` ("YYYY-MM") should be the caller's own idea of "today"'s month —
    a still-in-progress month is naturally lower than a complete one, so leaving it in
    would drag a "typical month" baseline down. Deliberately not resolved via
    `date.today()` in here: the caller already knows "today" (and may need to fake it
    in tests), so this stays a pure function of its inputs instead of a second,
    independently-mockable clock.

    Returns (months_used, avg_monthly_income, avg_expense_by_category); an empty
    months_used means there's no transaction history at all to average, which callers
    should surface as "insufficient data" rather than simulating on a made-up baseline."""
    income_rows = (
        await session.execute(
            select(Transaction.tx_date, Transaction.amount).where(
                Transaction.user_id == user_id, Transaction.type == TxType.thu
            )
        )
    ).all()
    expense_rows = (
        await session.execute(
            select(Transaction, Category.name)
            .outerjoin(Category, Transaction.category_id == Category.id)
            .where(Transaction.user_id == user_id, Transaction.type == TxType.chi)
        )
    ).all()

    all_months = {tx_date.strftime("%Y-%m") for tx_date, _ in income_rows} | {
        tx.tx_date.strftime("%Y-%m") for tx, _ in expense_rows
    }
    all_months.discard(exclude_period)
    months_with_data = sorted(all_months)[-max_months:]
    if not months_with_data:
        return [], 0, {}
    month_set = set(months_with_data)

    income_total = sum(amount for tx_date, amount in income_rows if tx_date.strftime("%Y-%m") in month_set)

    expense_totals: dict[str, int] = {}
    for tx, cat_name in expense_rows:
        if tx.tx_date.strftime("%Y-%m") not in month_set:
            continue
        name = cat_name or "Khác"
        expense_totals[name] = expense_totals.get(name, 0) + abs(tx.amount)

    n = len(months_with_data)
    avg_income = round(income_total / n)
    avg_expense_by_category = {name: round(total / n) for name, total in expense_totals.items()}
    return months_with_data, avg_income, avg_expense_by_category
