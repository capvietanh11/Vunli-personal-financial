from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import get_db
from src.db.models import Transaction, TxSource, TxType, User
from src.models.schemas import CashAccountOut, CashAccountUpdate, WalletOut, WalletTopupRequest
from src.services.auth import get_current_user
from src.services.wallet import get_cash_balance, get_or_create_cash_account, get_wallet_balance

router = APIRouter()


async def _wallet_out(db: AsyncSession, user_id: int) -> WalletOut:
    cash_account = await get_or_create_cash_account(db, user_id)
    return WalletOut(
        user_id=user_id,
        balance=await get_wallet_balance(db, user_id),
        cash=CashAccountOut(
            id=cash_account.id,
            name=cash_account.name,
            opening_balance=cash_account.opening_balance,
            balance=await get_cash_balance(db, user_id, cash_account),
        ),
    )


@router.get("/wallet", response_model=WalletOut)
async def get_wallet(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    return await _wallet_out(db, user.id)


@router.put("/wallet/cash-account", response_model=WalletOut)
async def update_cash_account(
    payload: CashAccountUpdate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
):
    cash_account = await get_or_create_cash_account(db, user.id)
    cash_account.opening_balance = payload.opening_balance
    await db.commit()
    return await _wallet_out(db, user.id)


@router.post("/wallet/topup", response_model=WalletOut)
async def topup_wallet(
    payload: WalletTopupRequest, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
):
    """MOCK deposit — simulates money arriving into the wallet from outside the app
    (no real payment provider is involved). Recorded as an ordinary income transaction,
    so it shows up in the dashboard/reports exactly like any other income — there's no
    separate "wallet money" that the rest of the app can't see."""
    db.add(
        Transaction(
            user_id=user.id,
            tx_date=date.today(),
            description="Nạp tiền vào ví (mock)",
            type=TxType.thu,
            amount=payload.amount,
            source=TxSource.manual,
        )
    )
    await db.commit()
    return await _wallet_out(db, user.id)
