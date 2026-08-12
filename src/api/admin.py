import math
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Integer, cast, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import get_db
from src.db.models import (
    AgentLog,
    AgentStatus,
    AgentToolCall,
    ApprovalStatus,
    AuditLog,
    Category,
    ChatMessage,
    ChatRole,
    Transaction,
    User,
)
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
    ToolStatOut,
)
from src.services.auth import require_admin
from src.services.demo_data import demo_data_status, reset_demo_data, seed_demo_data
from src.services.health import check_database, check_llm_status
from src.services.llm import resolved_llm_model_name

router = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])


def _percentile(sorted_values: list[int], pct: float) -> int | None:
    """Linear-interpolation percentile over already-sorted values — same method as
    numpy's default, computed by hand to avoid adding a dependency for one function."""
    if not sorted_values:
        return None
    k = (len(sorted_values) - 1) * pct
    lower, upper = math.floor(k), math.ceil(k)
    if lower == upper:
        return int(sorted_values[int(k)])
    return int(sorted_values[lower] * (upper - k) + sorted_values[upper] * (k - lower))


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
    by_day: dict[str, dict[str, float]] = {}
    for i in range(7):
        day_key = (week_start + timedelta(days=i)).date().isoformat()
        by_day[day_key] = {"calls": 0, "errors": 0, "cost_usd": 0.0}
    for log in recent_logs:
        day_key = log.created_at.date().isoformat()
        if day_key in by_day:
            by_day[day_key]["calls"] += 1
            if log.status == AgentStatus.error:
                by_day[day_key]["errors"] += 1
            if log.cost_usd:
                by_day[day_key]["cost_usd"] += log.cost_usd

    # Latency percentiles — computed from actual latency_ms values, not estimated.
    all_latencies = sorted(
        (await db.scalars(select(AgentLog.latency_ms).where(AgentLog.latency_ms.is_not(None)))).all()
    )

    # Cost — only summed from logs whose model had a known price (compute_cost_usd
    # already returns None, never a guess, for unpriced models).
    cost_today = await db.scalar(
        select(func.sum(AgentLog.cost_usd)).where(AgentLog.created_at >= today_start, AgentLog.cost_usd.is_not(None))
    )
    cost_total = await db.scalar(select(func.sum(AgentLog.cost_usd)).where(AgentLog.cost_usd.is_not(None)))
    any_cost_known_today = await db.scalar(
        select(func.count(AgentLog.id)).where(AgentLog.created_at >= today_start, AgentLog.cost_usd.is_not(None))
    )
    any_cost_known_total = await db.scalar(select(func.count(AgentLog.id)).where(AgentLog.cost_usd.is_not(None)))

    # Feedback — only AI messages carry a rating; rate is out of all AI messages sent,
    # most of which will be unrated since giving feedback is optional.
    total_ai_messages = await db.scalar(select(func.count(ChatMessage.id)).where(ChatMessage.role == ChatRole.ai)) or 0
    feedback_up = (
        await db.scalar(
            select(func.count(ChatMessage.id)).where(ChatMessage.role == ChatRole.ai, ChatMessage.feedback == "up")
        )
        or 0
    )
    feedback_down = (
        await db.scalar(
            select(func.count(ChatMessage.id)).where(ChatMessage.role == ChatRole.ai, ChatMessage.feedback == "down")
        )
        or 0
    )

    database_online = await check_database(db)

    return AdminStatsOut(
        total_users=total_users,
        total_transactions=total_transactions,
        total_agent_calls=total_agent_calls,
        agent_calls_today=calls_today,
        tool_success_rate=round((success_calls / total_agent_calls) * 100, 1) if total_agent_calls else 0.0,
        avg_latency_ms=round(avg_latency, 0) if avg_latency is not None else None,
        latency_p50_ms=_percentile(all_latencies, 0.50),
        latency_p95_ms=_percentile(all_latencies, 0.95),
        latency_p99_ms=_percentile(all_latencies, 0.99),
        error_rate=round((error_calls / total_agent_calls) * 100, 1) if total_agent_calls else 0.0,
        calls_by_day=[
            AgentCallsByDay(day=k, calls=int(v["calls"]), errors=int(v["errors"]), cost_usd=round(v["cost_usd"], 4))
            for k, v in by_day.items()
        ],
        api_status="online" if database_online else "degraded",
        ai_model_status=check_llm_status(),
        ai_model_name=resolved_llm_model_name(),
        database_status="online" if database_online else "offline",
        cost_today_usd=round(cost_today, 4) if any_cost_known_today else None,
        cost_total_usd=round(cost_total, 4) if any_cost_known_total else None,
        feedback_up=feedback_up,
        feedback_down=feedback_down,
        feedback_rate=round(((feedback_up + feedback_down) / total_ai_messages) * 100, 1) if total_ai_messages else 0.0,
    )


@router.get("/tool-stats", response_model=list[ToolStatOut])
async def get_tool_stats(db: AsyncSession = Depends(get_db)):
    """Per-tool reliability — real latency/success from AgentToolCall rows (captured via
    a LangChain callback on every chat turn), not inferred from AgentLog's flat text."""
    stmt = (
        select(
            AgentToolCall.tool_name,
            func.count(AgentToolCall.id).label("call_count"),
            func.sum(cast(AgentToolCall.success, Integer)).label("success_count"),
            func.avg(AgentToolCall.duration_ms).label("avg_duration_ms"),
        )
        .group_by(AgentToolCall.tool_name)
        .order_by(func.count(AgentToolCall.id).desc())
    )
    rows = (await db.execute(stmt)).all()
    return [
        ToolStatOut(
            tool_name=name,
            call_count=call_count,
            success_count=success_count or 0,
            success_rate=round(((success_count or 0) / call_count) * 100, 1) if call_count else 0.0,
            avg_duration_ms=round(avg_duration_ms, 1) if avg_duration_ms is not None else 0.0,
        )
        for name, call_count, success_count, avg_duration_ms in rows
    ]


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
