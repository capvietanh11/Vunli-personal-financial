from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import get_db
from src.db.models import Budget, Category, Transaction, TxType, User
from src.models.schemas import BudgetCreate, BudgetOut
from src.services.auth import get_current_user
from src.services.period import period_bounds

router = APIRouter()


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
