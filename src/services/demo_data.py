"""Reusable demo-data seed/reset logic, shared by scripts/seed_db.py and the
admin API (POST /admin/demo-data/seed and /reset)."""

from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import (
    AgentLog,
    AuditLog,
    Budget,
    Category,
    ChatMessage,
    Goal,
    Role,
    Transaction,
    TxSource,
    TxStatus,
    TxType,
    User,
)
from src.services.auth import hash_password

DEMO_USER_EMAIL = "user@finmate.vn"
DEMO_ADMIN_EMAIL = "admin@finmate.vn"


DEFAULT_CATEGORIES = [
    {"name": "Ăn uống", "icon": "🍜", "color": "#f59e0b", "type": TxType.chi},
    {"name": "Di chuyển", "icon": "🚗", "color": "#3b82f6", "type": TxType.chi},
    {"name": "Mua sắm", "icon": "🛍️", "color": "#8b5cf6", "type": TxType.chi},
    {"name": "Hóa đơn", "icon": "💡", "color": "#06b6d4", "type": TxType.chi},
    {"name": "Giải trí", "icon": "🎮", "color": "#f43f5e", "type": TxType.chi},
    {"name": "Sức khỏe", "icon": "🏥", "color": "#10b981", "type": TxType.chi},
    {"name": "Khác", "icon": "📦", "color": "#94a3b8", "type": TxType.chi},
    {"name": "Lương", "icon": "💰", "color": "#10b981", "type": TxType.thu},
    {"name": "Thưởng", "icon": "🎁", "color": "#f59e0b", "type": TxType.thu},
]

DEMO_TRANSACTIONS = [
    {"date": date(2025, 8, 1), "desc": "Lương tháng 8", "type": TxType.thu, "cat": "Lương", "amount": 15_000_000},
    {"date": date(2025, 8, 1), "desc": "Grab đi làm", "type": TxType.chi, "cat": "Di chuyển", "amount": -85_000},
    {"date": date(2025, 7, 31), "desc": "Bún bò Huế", "type": TxType.chi, "cat": "Ăn uống", "amount": -65_000},
    {"date": date(2025, 7, 31), "desc": "Shopee mua sắm", "type": TxType.chi, "cat": "Mua sắm", "amount": -450_000},
    {"date": date(2025, 7, 30), "desc": "Tiền điện tháng 7", "type": TxType.chi, "cat": "Hóa đơn", "amount": -320_000},
    {"date": date(2025, 7, 29), "desc": "Netflix", "type": TxType.chi, "cat": "Giải trí", "amount": -179_000},
    {"date": date(2025, 7, 28), "desc": "Cà phê Highlands", "type": TxType.chi, "cat": "Ăn uống", "amount": -75_000},
    {"date": date(2025, 7, 27), "desc": "Thưởng dự án", "type": TxType.thu, "cat": "Thưởng", "amount": 2_000_000},
    {"date": date(2025, 7, 26), "desc": "Grab Food gọi đồ", "type": TxType.chi, "cat": "Ăn uống", "amount": -120_000},
    {
        "date": date(2025, 7, 25),
        "desc": "Momo chuyển khoản",
        "type": TxType.chi,
        "cat": "Khác",
        "amount": -500_000,
        "status": TxStatus.cho_xu_ly,
    },
]

DEMO_BUDGETS = [
    {"cat": "Ăn uống", "limit_amount": 2_000_000},
    {"cat": "Di chuyển", "limit_amount": 1_000_000},
    {"cat": "Giải trí", "limit_amount": 500_000},
    {"cat": "Mua sắm", "limit_amount": 1_500_000},
    {"cat": "Hóa đơn", "limit_amount": 800_000},
    {"cat": "Sức khỏe", "limit_amount": 500_000},
]

DEMO_GOALS = [
    {"name": "Mua laptop", "icon": "💻", "target_amount": 20_000_000, "saved_amount": 12_000_000, "deadline": date(2025, 12, 31)},
    {"name": "Du lịch Đà Nẵng", "icon": "✈️", "target_amount": 8_000_000, "saved_amount": 3_500_000, "deadline": date(2026, 6, 30)},
    {"name": "Quỹ khẩn cấp", "icon": "🛡️", "target_amount": 30_000_000, "saved_amount": 10_000_000, "deadline": date(2026, 12, 31)},
]


async def seed_demo_data(session: AsyncSession) -> dict:
    """Idempotent: users/categories are created only if missing; transactions/
    budgets/goals are (re-)seeded only if the demo user currently has none —
    so this is safe to call again after reset_demo_data()."""
    demo_user = await session.scalar(select(User).where(User.email == DEMO_USER_EMAIL))
    if demo_user is None:
        demo_user = User(full_name="Nguyễn Minh Anh", email=DEMO_USER_EMAIL, password_hash=hash_password("user123"), role=Role.user)
        session.add(demo_user)

    demo_admin = await session.scalar(select(User).where(User.email == DEMO_ADMIN_EMAIL))
    if demo_admin is None:
        demo_admin = User(full_name="Admin", email=DEMO_ADMIN_EMAIL, password_hash=hash_password("admin123"), role=Role.admin)
        session.add(demo_admin)

    await session.flush()

    existing_cats = (await session.scalars(select(Category))).all()
    categories_by_name = {c.name: c for c in existing_cats}
    for c in DEFAULT_CATEGORIES:
        if c["name"] in categories_by_name:
            continue
        category = Category(name=c["name"], icon=c["icon"], color=c["color"], type=c["type"], is_default=True)
        session.add(category)
        categories_by_name[c["name"]] = category
    await session.flush()

    tx_count = await session.scalar(select(Transaction).where(Transaction.user_id == demo_user.id).limit(1))
    seeded_transactions = False
    if tx_count is None:
        for tx in DEMO_TRANSACTIONS:
            session.add(
                Transaction(
                    user_id=demo_user.id,
                    category_id=categories_by_name[tx["cat"]].id,
                    tx_date=tx["date"],
                    description=tx["desc"],
                    type=tx["type"],
                    amount=tx["amount"],
                    status=tx.get("status", TxStatus.hoan_thanh),
                    source=TxSource.manual,
                )
            )
        for b in DEMO_BUDGETS:
            session.add(
                Budget(user_id=demo_user.id, category_id=categories_by_name[b["cat"]].id, period="2025-08", limit_amount=b["limit_amount"])
            )
        for g in DEMO_GOALS:
            session.add(
                Goal(
                    user_id=demo_user.id, name=g["name"], icon=g["icon"], target_amount=g["target_amount"],
                    saved_amount=g["saved_amount"], deadline=g["deadline"],
                )
            )
        seeded_transactions = True

    await session.commit()
    return {
        "users": 2,
        "categories": len(categories_by_name),
        "transactions": len(DEMO_TRANSACTIONS) if seeded_transactions else 0,
        "budgets": len(DEMO_BUDGETS) if seeded_transactions else 0,
        "goals": len(DEMO_GOALS) if seeded_transactions else 0,
        "already_seeded": not seeded_transactions,
    }


async def reset_demo_data(session: AsyncSession) -> dict:
    """Deletes all transactions/budgets/goals/chat history/logs. Users and
    categories are kept (needed for login and for re-seeding)."""
    counts = {}
    for model in (Transaction, Budget, Goal, ChatMessage, AgentLog, AuditLog):
        result = await session.execute(delete(model))
        counts[model.__tablename__] = result.rowcount
    await session.commit()
    return counts


async def demo_data_status(session: AsyncSession) -> dict:
    demo_user = await session.scalar(select(User).where(User.email == DEMO_USER_EMAIL))
    if demo_user is None:
        return {"seeded": False, "users": 0, "transactions": 0, "budgets": 0, "goals": 0}

    tx_count = len((await session.scalars(select(Transaction).where(Transaction.user_id == demo_user.id))).all())
    budget_count = len((await session.scalars(select(Budget).where(Budget.user_id == demo_user.id))).all())
    goal_count = len((await session.scalars(select(Goal).where(Goal.user_id == demo_user.id))).all())
    user_count = len((await session.scalars(select(User))).all())
    return {"seeded": tx_count > 0, "users": user_count, "transactions": tx_count, "budgets": budget_count, "goals": goal_count}
