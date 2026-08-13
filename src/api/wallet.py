from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import get_db
from src.db.models import Goal, Transaction, TxSource, TxType, User
from src.models.schemas import (
    WalletOut,
    WalletTopupRequest,
    WalletTransferToGoalRequest,
    WalletTransferToPersonRequest,
)
from src.services.auth import get_current_user
from src.services.notifications import evaluate_goal_notification
from src.services.wallet import get_wallet_balance

# These endpoints are the direct, user-initiated counterpart to the agent's HITL
# propose_wallet_transfer_to_goal/propose_wallet_transfer_to_person tools
# (src/agents/tools/wallet_tools.py) — same effect (credit/debit the wallet by writing
# a real transaction), applied instantly because the user is acting directly here, not
# through an AI interpretation of natural language that needs a confirm step.
#
# The wallet has no balance column of its own — see src/services/wallet.py — so every
# action here works by writing a Transaction and letting the balance be recomputed.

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


@router.post("/wallet/transfer-to-goal", response_model=WalletOut)
async def transfer_wallet_to_goal(
    payload: WalletTransferToGoalRequest, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
):
    balance = await get_wallet_balance(db, user.id)
    if balance < payload.amount:
        raise HTTPException(status_code=400, detail=f"Số dư ví không đủ ({balance:,}đ) để chuyển {payload.amount:,}đ.")

    goal = await db.get(Goal, payload.goal_id)
    if goal is None or goal.user_id != user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy mục tiêu")

    goal.saved_amount += payload.amount
    db.add(
        Transaction(
            user_id=user.id,
            tx_date=date.today(),
            description=f"Chuyển tiền từ ví vào mục tiêu '{goal.name}'",
            type=TxType.chi,
            amount=-payload.amount,
            note=payload.note,
            source=TxSource.manual,
        )
    )
    await db.commit()
    await evaluate_goal_notification(db, user.id, goal.id)
    return WalletOut(user_id=user.id, balance=await get_wallet_balance(db, user.id))


@router.post("/wallet/transfer-to-person", response_model=WalletOut)
async def transfer_wallet_to_person(
    payload: WalletTransferToPersonRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    balance = await get_wallet_balance(db, user.id)
    if balance < payload.amount:
        raise HTTPException(status_code=400, detail=f"Số dư ví không đủ ({balance:,}đ) để chuyển {payload.amount:,}đ.")

    db.add(
        Transaction(
            user_id=user.id,
            tx_date=date.today(),
            description=f"Chuyển tiền cho {payload.recipient_name}",
            type=TxType.chi,
            amount=-payload.amount,
            note=payload.note,
            source=TxSource.manual,
        )
    )
    await db.commit()
    return WalletOut(user_id=user.id, balance=await get_wallet_balance(db, user.id))
