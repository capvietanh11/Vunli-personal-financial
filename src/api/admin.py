from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import get_settings
from src.db.base import get_db
from src.db.models import AgentLog, AgentStatus, ApprovalStatus, AuditLog, Category, Transaction, User
from src.models.schemas import (
    AdminAuditLogOut,
    AdminCategoryCreate,
    AdminCategoryOut,
    AdminCategoryUpdate,
    AdminStatsOut,
    AdminUserOut,
    AdminUserStatusUpdate,
    AgentCallsByDay,
    AgentLogOut,
    DemoDataResult,
    DemoDataStatus,
)
from src.services.auth import require_admin
from src.services.demo_data import demo_data_status, reset_demo_data, seed_demo_data

router = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])


# ---- Users ----


@router.get("/users", response_model=list[AdminUserOut])
async def list_users(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).order_by(User.created_at))
    return result.scalars().all()


@router.patch("/users/{user_id}/status", response_model=AdminUserOut)
async def update_user_status(user_id: int, payload: AdminUserStatusUpdate, db: AsyncSession = Depends(get_db)):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    user.status = payload.status
    await db.commit()
    await db.refresh(user)
    return user


# ---- Categories ----


@router.get("/categories", response_model=list[AdminCategoryOut])
async def list_categories_admin(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Category, func.count(Transaction.id))
        .outerjoin(Transaction, Transaction.category_id == Category.id)
        .group_by(Category.id)
        .order_by(Category.name)
    )
    return [
        AdminCategoryOut(id=c.id, name=c.name, icon=c.icon, color=c.color, type=c.type, is_default=c.is_default, tx_count=count)
        for c, count in result.all()
    ]


@router.post("/categories", response_model=AdminCategoryOut, status_code=201)
async def create_category(payload: AdminCategoryCreate, db: AsyncSession = Depends(get_db)):
    category = Category(**payload.model_dump(), is_default=True)
    db.add(category)
    try:
        await db.commit()
    except IntegrityError as e:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Danh mục với tên và loại này đã tồn tại") from e
    await db.refresh(category)
    return AdminCategoryOut(
        id=category.id, name=category.name, icon=category.icon, color=category.color,
        type=category.type, is_default=category.is_default, tx_count=0,
    )


@router.put("/categories/{category_id}", response_model=AdminCategoryOut)
async def update_category(category_id: int, payload: AdminCategoryUpdate, db: AsyncSession = Depends(get_db)):
    category = await db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(category, field, value)
    try:
        await db.commit()
    except IntegrityError as e:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Danh mục với tên và loại này đã tồn tại") from e
    await db.refresh(category)

    tx_count = await db.scalar(select(func.count(Transaction.id)).where(Transaction.category_id == category_id))
    return AdminCategoryOut(
        id=category.id, name=category.name, icon=category.icon, color=category.color,
        type=category.type, is_default=category.is_default, tx_count=tx_count or 0,
    )


@router.delete("/categories/{category_id}", status_code=204)
async def delete_category(category_id: int, db: AsyncSession = Depends(get_db)):
    category = await db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    await db.delete(category)
    await db.commit()


# ---- Stats ----


@router.get("/stats", response_model=AdminStatsOut)
async def get_stats(db: AsyncSession = Depends(get_db)):
    settings = get_settings()

    total_users = await db.scalar(select(func.count(User.id))) or 0
    total_transactions = await db.scalar(select(func.count(Transaction.id))) or 0
    total_agent_calls = await db.scalar(select(func.count(AgentLog.id))) or 0
    success_calls = await db.scalar(select(func.count(AgentLog.id)).where(AgentLog.status == AgentStatus.success)) or 0
    error_calls = await db.scalar(select(func.count(AgentLog.id)).where(AgentLog.status == AgentStatus.error)) or 0
    avg_latency = await db.scalar(select(func.avg(AgentLog.latency_ms)).where(AgentLog.latency_ms.is_not(None)))

    today_start = datetime.combine(date.today(), time.min)
    calls_today = await db.scalar(select(func.count(AgentLog.id)).where(AgentLog.created_at >= today_start)) or 0

    week_start = today_start - timedelta(days=6)
    recent_logs = (
        await db.scalars(select(AgentLog).where(AgentLog.created_at >= week_start))
    ).all()
    by_day: dict[str, dict[str, int]] = {}
    for i in range(7):
        day_key = (week_start + timedelta(days=i)).date().isoformat()
        by_day[day_key] = {"calls": 0, "errors": 0}
    for log in recent_logs:
        day_key = log.created_at.date().isoformat()
        if day_key in by_day:
            by_day[day_key]["calls"] += 1
            if log.status == AgentStatus.error:
                by_day[day_key]["errors"] += 1

    key_configured = bool(settings.google_api_key if settings.llm_provider == "google" else settings.openai_api_key)

    return AdminStatsOut(
        total_users=total_users,
        total_transactions=total_transactions,
        total_agent_calls=total_agent_calls,
        agent_calls_today=calls_today,
        tool_success_rate=round((success_calls / total_agent_calls) * 100, 1) if total_agent_calls else 0.0,
        avg_latency_ms=round(avg_latency, 0) if avg_latency is not None else None,
        error_rate=round((error_calls / total_agent_calls) * 100, 1) if total_agent_calls else 0.0,
        calls_by_day=[AgentCallsByDay(day=k, calls=v["calls"], errors=v["errors"]) for k, v in by_day.items()],
        api_status="online",
        ai_model_status="online" if key_configured else "missing_api_key",
        ai_model_name=settings.model_name,
        database_status="online",
    )


# ---- Logs ----


@router.get("/audit-logs", response_model=list[AdminAuditLogOut])
async def list_audit_logs(approval: ApprovalStatus | None = None, db: AsyncSession = Depends(get_db)):
    stmt = select(AuditLog, User.email).outerjoin(User, AuditLog.user_id == User.id)
    if approval is not None:
        stmt = stmt.where(AuditLog.approval == approval)
    stmt = stmt.order_by(AuditLog.created_at.desc())
    result = await db.execute(stmt)
    return [
        AdminAuditLogOut(
            id=log.id, user_id=log.user_id, user_email=email, action=log.action,
            old_value=log.old_value, new_value=log.new_value, source=log.source,
            approval=log.approval, result=log.result, created_at=log.created_at,
        )
        for log, email in result.all()
    ]


@router.get("/agent-logs", response_model=list[AgentLogOut])
async def list_agent_logs(status: AgentStatus | None = None, db: AsyncSession = Depends(get_db)):
    stmt = select(AgentLog)
    if status is not None:
        stmt = stmt.where(AgentLog.status == status)
    stmt = stmt.order_by(AgentLog.created_at.desc()).limit(200)
    result = await db.execute(stmt)
    return result.scalars().all()


# ---- Demo data ----


@router.get("/demo-data/status", response_model=DemoDataStatus)
async def get_demo_data_status(db: AsyncSession = Depends(get_db)):
    return await demo_data_status(db)


@router.post("/demo-data/seed", response_model=DemoDataResult)
async def seed_demo_data_endpoint(db: AsyncSession = Depends(get_db)):
    return await seed_demo_data(db)


@router.post("/demo-data/reset")
async def reset_demo_data_endpoint(db: AsyncSession = Depends(get_db)):
    counts = await reset_demo_data(db)
    return {"deleted": counts}
