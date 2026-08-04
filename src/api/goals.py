from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import get_db
from src.db.models import Goal
from src.models.schemas import GoalContribution, GoalCreate, GoalOut
from src.services.current_user import resolve_user_id

router = APIRouter()


@router.get("/goals", response_model=list[GoalOut])
async def list_goals(user_id: int | None = None, db: AsyncSession = Depends(get_db)):
    uid = await resolve_user_id(db, user_id)
    result = await db.execute(select(Goal).where(Goal.user_id == uid).order_by(Goal.created_at))
    return result.scalars().all()


@router.post("/goals", response_model=GoalOut, status_code=201)
async def create_goal(payload: GoalCreate, user_id: int | None = None, db: AsyncSession = Depends(get_db)):
    uid = await resolve_user_id(db, user_id)
    goal = Goal(user_id=uid, **payload.model_dump())
    db.add(goal)
    await db.commit()
    await db.refresh(goal)
    return goal


@router.patch("/goals/{goal_id}/contribute", response_model=GoalOut)
async def contribute_to_goal(
    goal_id: int, payload: GoalContribution, user_id: int | None = None, db: AsyncSession = Depends(get_db)
):
    uid = await resolve_user_id(db, user_id)
    goal = await db.get(Goal, goal_id)
    if goal is None or goal.user_id != uid:
        raise HTTPException(status_code=404, detail="Goal not found")

    goal.saved_amount += payload.amount
    await db.commit()
    await db.refresh(goal)
    return goal
