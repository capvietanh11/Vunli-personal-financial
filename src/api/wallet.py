from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import get_db
from src.db.models import Transaction, TxSource, TxType, User
from src.models.schemas import WalletOut, WalletTopupRequest
from src.services.auth import get_current_user
from src.services.wallet import get_wallet_balance

router = APIRouter()


@router.get("/wallet", response_model=WalletOut)
async def get_wallet(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    return WalletOut(user_id=user.id, balance=await get_wallet_balance(db, user.id))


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
    return WalletOut(user_id=user.id, balance=await get_wallet_balance(db, user.id))
