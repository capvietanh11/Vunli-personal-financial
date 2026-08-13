from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Transaction


async def get_wallet_balance(db: AsyncSession, user_id: int) -> int:
    """The (mocked) wallet balance IS the account balance — once every transaction
    (manual entry, CSV import, OCR, AI-agent proposal, or wallet transfer) is treated as
    money that moved through the wallet, there's no separate ledger left to keep in
    sync. `Transaction.amount` is already signed (positive = thu, negative = chi), so
    the balance is just its sum — same "compute live, never store a derived number"
    principle the app already uses for `budget.spent`."""
    total = await db.scalar(select(func.coalesce(func.sum(Transaction.amount), 0)).where(Transaction.user_id == user_id))
    return int(total or 0)
