from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import CashAccount, Transaction


async def get_or_create_cash_account(db: AsyncSession, user_id: int) -> CashAccount:
    """Lazily provisions the user's single cash pocket on first use — same pattern as
    users.bankhub_company_xid — rather than backfilling one for every existing user at
    migration time."""
    account = await db.scalar(select(CashAccount).where(CashAccount.user_id == user_id))
    if account is not None:
        return account
    account = CashAccount(user_id=user_id)
    db.add(account)
    await db.commit()
    await db.refresh(account)
    return account


async def get_cash_balance(db: AsyncSession, user_id: int, cash_account: CashAccount | None = None) -> int:
    """opening_balance (a one-time correction for cash the user already had before
    tracking it in Vunli) plus every transaction explicitly tagged as cash."""
    account = cash_account or await get_or_create_cash_account(db, user_id)
    tx_sum = await db.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.user_id == user_id, Transaction.cash_account_id == account.id
        )
    )
    return account.opening_balance + int(tx_sum or 0)


async def get_wallet_balance(db: AsyncSession, user_id: int) -> int:
    """The (mocked) wallet balance IS the account balance — once every transaction
    (manual entry, CSV import, OCR, AI-agent proposal, or wallet transfer) is treated as
    money that moved through the wallet, there's no separate ledger left to keep in
    sync. `Transaction.amount` is already signed (positive = thu, negative = chi), so
    the balance is the transaction sum plus the cash account's opening_balance — a
    one-time correction for money the user already had before their first transaction
    in Vunli (otherwise importing e.g. one month of a bank statement would compute a
    balance that's just that month's net flow, not the real account balance). Same
    "compute live, never store a derived number" principle the app already uses for
    `budget.spent`."""
    tx_sum = await db.scalar(select(func.coalesce(func.sum(Transaction.amount), 0)).where(Transaction.user_id == user_id))
    cash_account = await get_or_create_cash_account(db, user_id)
    return int(tx_sum or 0) + cash_account.opening_balance
