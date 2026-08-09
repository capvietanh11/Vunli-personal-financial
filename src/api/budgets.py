from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import get_db
from src.db.models import Budget, Category, Transaction, TxType, User
from src.models.schemas import BudgetCreate, BudgetOut, BudgetUpdate
from src.services.auth import get_current_user
from src.services.period import period_bounds

router = APIRouter()


async def _get_owned_budget(db: AsyncSession, budget_id: int, user_id: int) -> Budget:
    budget = await db.get(Budget, budget_id)
    if budget is None or budget.user_id != user_id:
        raise HTTPException(status_code=404, detail="Không tìm thấy ngân sách")
    return budget


async def _budget_out(db: AsyncSession, budget: Budget) -> BudgetOut:
    start, end = period_bounds(budget.period)
    category_name = await db.scalar(select(Category.name).where(Category.id == budget.category_id))
    spent = await db.scalar(
        select(func.coalesce(func.sum(func.abs(Transaction.amount)), 0)).where(
            Transaction.user_id == budget.user_id,
            Transaction.category_id == budget.category_id,
            Transaction.type == TxType.chi,
            Transaction.tx_date.between(start, end),
        )
    )
    return BudgetOut(
        id=budget.id, user_id=budget.user_id, category_id=budget.category_id,
        category_name=category_name or "Khác", period=budget.period,
        limit_amount=budget.limit_amount, spent=spent or 0,
    )


@router.get("/budgets", response_model=list[BudgetOut])
async def list_budgets(period: str, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    start, end = period_bounds(period)

    result = await db.execute(
        select(Budget, Category.name)
        .join(Category, Budget.category_id == Category.id)
        .where(Budget.user_id == user.id, Budget.period == period)
    )
    rows = result.all()

    out = []
    for budget, category_name in rows:
        spent = await db.scalar(
            select(func.coalesce(func.sum(func.abs(Transaction.amount)), 0)).where(
                Transaction.user_id == user.id,
                Transaction.category_id == budget.category_id,
                Transaction.type == TxType.chi,
                Transaction.tx_date.between(start, end),
            )
        )
        out.append(
            BudgetOut(
                id=budget.id,
                user_id=budget.user_id,
                category_id=budget.category_id,
                category_name=category_name,
                period=budget.period,
                limit_amount=budget.limit_amount,
                spent=spent,
            )
        )
    return out


@router.post("/budgets", response_model=BudgetOut, status_code=201)
async def create_budget(
    payload: BudgetCreate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
):
    budget = Budget(user_id=user.id, **payload.model_dump())
    db.add(budget)
    await db.commit()
    await db.refresh(budget)

    category_name = await db.scalar(select(Category.name).where(Category.id == budget.category_id))
    return BudgetOut(
        id=budget.id,
        user_id=budget.user_id,
        category_id=budget.category_id,
        category_name=category_name,
        period=budget.period,
        limit_amount=budget.limit_amount,
        spent=0,
    )


@router.put("/budgets/{budget_id}", response_model=BudgetOut)
async def update_budget(
    budget_id: int, payload: BudgetUpdate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
):
    budget = await _get_owned_budget(db, budget_id, user.id)
    budget.limit_amount = payload.limit_amount
    await db.commit()
    await db.refresh(budget)
    return await _budget_out(db, budget)


@router.delete("/budgets/{budget_id}", status_code=204)
async def delete_budget(
    budget_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
):
    budget = await _get_owned_budget(db, budget_id, user.id)
    await db.delete(budget)
    await db.commit()
