from datetime import date

import pytest
import pytest_asyncio
from sqlalchemy import select

from src.db.models import AccountStatus, Category, Notification, Role, Transaction, TxType, User
from src.services import scheduler
from tests.conftest import make_test_session_factory


@pytest_asyncio.fixture
async def seeded_session_factory(monkeypatch):
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Active", email="active@finmate.vn", password_hash="x", role=Role.user, status=AccountStatus.active))
        session.add(User(id=2, full_name="Locked", email="locked@finmate.vn", password_hash="x", role=Role.user, status=AccountStatus.locked))
        session.add(User(id=3, full_name="Active2", email="active2@finmate.vn", password_hash="x", role=Role.user, status=AccountStatus.active))
        session.add(Category(id=1, name="Ăn uống", icon="🍜", color="#f59e0b", type=TxType.chi, is_default=True))
        for uid in (1, 2):
            for month in (6, 7):
                for day, amount in ((3, -50_000), (10, -50_000), (18, -50_000), (25, -350_000)):
                    session.add(
                        Transaction(
                            user_id=uid, category_id=1, tx_date=date(2025, month, day),
                            description="x", type=TxType.chi, amount=amount,
                        )
                    )
        await session.commit()

    monkeypatch.setattr("src.services.scheduler.AsyncSessionLocal", test_session_local)
    monkeypatch.setattr("src.services.spending_pattern.date", type("D", (date,), {"today": classmethod(lambda cls: date(2025, 8, 20))}))
    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_only_active_users_get_checked(seeded_session_factory):
    await scheduler.run_spending_pattern_check_all_users()

    async with seeded_session_factory() as session:
        notified_user_ids = set(
            (await session.scalars(select(Notification.user_id))).all()
        )
    assert notified_user_ids == {1}  # locked user (id=2) must be skipped


@pytest.mark.asyncio
async def test_one_users_failure_does_not_block_others(seeded_session_factory, monkeypatch):
    calls = []

    async def _boom_or_record(session, user_id, today=None):
        calls.append(user_id)
        if user_id == 1:
            raise RuntimeError("boom")

    monkeypatch.setattr(scheduler, "check_and_notify_spending_pattern", _boom_or_record)

    await scheduler.run_spending_pattern_check_all_users()

    assert calls == [1, 3]  # both active users attempted despite user 1 raising (user 2 is locked)
