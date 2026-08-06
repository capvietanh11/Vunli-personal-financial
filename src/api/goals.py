from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import get_db
from src.db.models import Goal, User
from src.models.schemas import GoalContribution, GoalCreate, GoalOut
from src.services.auth import get_current_user
from src.services.notifications import evaluate_goal_notification

router = APIRouter()


@router.get("/goals", response_model=list[GoalOut])
async def list_goals(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    result = await db.execute(select(Goal).where(Goal.user_id == user.id).order_by(Goal.created_at))
    return result.scalars().all()


@router.post("/goals", response_model=GoalOut, status_code=201)
async def create_goal(
    payload: GoalCreate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
):
    goal = Goal(user_id=user.id, **payload.model_dump())
    db.add(goal)
    await db.commit()
    await db.refresh(goal)
    return goal


@router.patch("/goals/{goal_id}/contribute", response_model=GoalOut)
async def contribute_to_goal(
    goal_id: int,
    payload: GoalContribution,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    goal = await db.get(Goal, goal_id)
    if goal is None or goal.user_id != user.id:
        raise HTTPException(status_code=404, detail="Goal not found")

    goal.saved_amount += payload.amount
    await db.commit()
    await db.refresh(goal)
    await evaluate_goal_notification(db, user.id, goal.id)
    return goal
