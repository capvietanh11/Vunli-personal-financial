"""Seed the dev database with demo data matching the frontend's mock content.

Usage:
    .venv/Scripts/python scripts/seed_db.py
"""

import asyncio
import hashlib
from datetime import date

from sqlalchemy import select

from src.db.base import AsyncSessionLocal, Base, engine
from src.db.models import Budget, Category, Goal, Role, Transaction, TxSource, TxStatus, TxType, User


def _hash_password(password: str) -> str:
    # Placeholder only — no real auth/login endpoint exists yet.
    # Replace with passlib/bcrypt once a real auth flow is built.
    return hashlib.sha256(password.encode()).hexdigest()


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


async def seed() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        existing = await session.scalar(select(User).where(User.email == "user@finmate.vn"))
        if existing:
            print("Demo data already present — skipping (delete data/app.db to reseed from scratch).")
            return

        demo_user = User(
            full_name="Nguyễn Minh Anh",
            email="user@finmate.vn",
            password_hash=_hash_password("user123"),
            role=Role.user,
        )
        demo_admin = User(
            full_name="Admin",
            email="admin@finmate.vn",
            password_hash=_hash_password("admin123"),
            role=Role.admin,
        )
        session.add_all([demo_user, demo_admin])
        await session.flush()

        categories_by_name = {}
        for c in DEFAULT_CATEGORIES:
            category = Category(name=c["name"], icon=c["icon"], color=c["color"], type=c["type"], is_default=True)
            session.add(category)
            categories_by_name[c["name"]] = category
        await session.flush()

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
                Budget(
                    user_id=demo_user.id,
                    category_id=categories_by_name[b["cat"]].id,
                    period="2025-08",
                    limit_amount=b["limit_amount"],
                )
            )

        for g in DEMO_GOALS:
            session.add(
                Goal(
                    user_id=demo_user.id,
                    name=g["name"],
                    icon=g["icon"],
                    target_amount=g["target_amount"],
                    saved_amount=g["saved_amount"],
                    deadline=g["deadline"],
                )
            )

        await session.commit()
        print("Seeded 2 users, 9 categories, 10 transactions, 6 budgets, 3 goals.")


if __name__ == "__main__":
    asyncio.run(seed())
