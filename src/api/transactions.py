from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import get_db
from src.db.models import Transaction, TxType
from src.models.schemas import TransactionCreate, TransactionOut, TransactionUpdate
from src.services.current_user import resolve_user_id

router = APIRouter()


async def _get_owned_transaction(db: AsyncSession, tx_id: int, user_id: int) -> Transaction:
    tx = await db.get(Transaction, tx_id)
    if tx is None or tx.user_id != user_id:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return tx


@router.get("/transactions", response_model=list[TransactionOut])
async def list_transactions(
    user_id: int | None = None,
    type: TxType | None = None,
    category_id: int | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 20,
    db: AsyncSession = Depends(get_db),
):
    uid = await resolve_user_id(db, user_id)
    stmt = select(Transaction).where(Transaction.user_id == uid)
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
    payload: TransactionCreate, user_id: int | None = None, db: AsyncSession = Depends(get_db)
):
    uid = await resolve_user_id(db, user_id)
    tx = Transaction(user_id=uid, **payload.model_dump())
    db.add(tx)
    await db.commit()
    await db.refresh(tx)
    return tx


@router.put("/transactions/{tx_id}", response_model=TransactionOut)
async def update_transaction(
    tx_id: int, payload: TransactionUpdate, user_id: int | None = None, db: AsyncSession = Depends(get_db)
):
    uid = await resolve_user_id(db, user_id)
    tx = await _get_owned_transaction(db, tx_id, uid)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(tx, field, value)
    await db.commit()
    await db.refresh(tx)
    return tx


@router.delete("/transactions/{tx_id}", status_code=204)
async def delete_transaction(tx_id: int, user_id: int | None = None, db: AsyncSession = Depends(get_db)):
    uid = await resolve_user_id(db, user_id)
    tx = await _get_owned_transaction(db, tx_id, uid)
    await db.delete(tx)
    await db.commit()
