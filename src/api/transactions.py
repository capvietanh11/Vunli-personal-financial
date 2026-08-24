from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import get_db
from src.db.models import Transaction, TxType, User
from src.models.schemas import TransactionCreate, TransactionOut, TransactionUpdate
from src.services.auth import get_current_user
from src.services.categories import resolve_owned_category_id
from src.services.notifications import evaluate_budget_notification, evaluate_overall_budget_notification
from src.services.wallet import get_or_create_cash_account

router = APIRouter()


async def _check_budget_notification(db: AsyncSession, tx: Transaction) -> None:
    if tx.type != TxType.chi:
        return
    period = tx.tx_date.strftime("%Y-%m")
    if tx.category_id is not None:
        await evaluate_budget_notification(db, tx.user_id, tx.category_id, period)
    await evaluate_overall_budget_notification(db, tx.user_id, period)


async def _get_owned_transaction(db: AsyncSession, tx_id: int, user_id: int) -> Transaction:
    tx = await db.get(Transaction, tx_id)
    if tx is None or tx.user_id != user_id:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return tx


@router.get("/transactions", response_model=list[TransactionOut])
async def list_transactions(
    type: TxType | None = None,
    category_id: int | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 20,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(Transaction).where(Transaction.user_id == user.id)
    if type is not None:
        stmt = stmt.where(Transaction.type == type)
    if category_id is not None:
        stmt = stmt.where(Transaction.category_id == category_id)
    if search:
        stmt = stmt.where(func.lower(Transaction.description).contains(search.lower()))

    stmt = stmt.order_by(Transaction.tx_date.desc(), Transaction.id.desc())
    stmt = stmt.offset((page - 1) * per_page).limit(per_page)

    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/transactions", response_model=TransactionOut, status_code=201)
async def create_transaction(
    payload: TransactionCreate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
):
    data = payload.model_dump()
    is_cash = data.pop("is_cash")
    data["category_id"] = await resolve_owned_category_id(db, data["category_id"], user.id)
    if is_cash:
        cash_account = await get_or_create_cash_account(db, user.id)
        data["cash_account_id"] = cash_account.id
    tx = Transaction(user_id=user.id, **data)
    db.add(tx)
    await db.commit()
    await db.refresh(tx)
    await _check_budget_notification(db, tx)
    return tx


@router.put("/transactions/{tx_id}", response_model=TransactionOut)
async def update_transaction(
    tx_id: int, payload: TransactionUpdate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
):
    tx = await _get_owned_transaction(db, tx_id, user.id)
    updates = payload.model_dump(exclude_unset=True)
    if "category_id" in updates:
        updates["category_id"] = await resolve_owned_category_id(db, updates["category_id"], user.id)
    if "is_cash" in updates:
        is_cash = updates.pop("is_cash")
        if is_cash:
            cash_account = await get_or_create_cash_account(db, user.id)
            updates["cash_account_id"] = cash_account.id
        else:
            updates["cash_account_id"] = None
    for field, value in updates.items():
        setattr(tx, field, value)
    await db.commit()
    await db.refresh(tx)
    await _check_budget_notification(db, tx)
    return tx


@router.delete("/transactions/{tx_id}", status_code=204)
async def delete_transaction(
    tx_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
):
    tx = await _get_owned_transaction(db, tx_id, user.id)
    await db.delete(tx)
    await db.commit()
