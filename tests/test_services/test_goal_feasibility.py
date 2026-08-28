from datetime import date

import pytest
import pytest_asyncio

from src.db.models import Goal, Role, Transaction, TxType, User
from src.services.goal_feasibility import build_feasibility_warning, check_goal_feasibility
from tests.conftest import make_test_session_factory


@pytest_asyncio.fixture
async def seeded_session_factory():
    """3 recent months (May/June/July 2026) each netting +1,000,000 → realistic pace
    ~1,000,000đ/tháng from recent_monthly_averages. One old (Jan 2020) large income row
    is OUTSIDE recent_monthly_averages' default 3-month window (crowded out by the 3
    more-recent months) but still counts toward get_wallet_balance's all-time sum — lets
    "pace" and "balance" be tested as genuinely independent signals: wallet balance
    (~203,000,000) far exceeds what the recent monthly pace alone would suggest."""
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(
            Transaction(
                user_id=1, tx_date=date(2020, 1, 1), description="Old lump sum",
                type=TxType.thu, amount=200_000_000,
            )
        )
        for month in (5, 6, 7):
            session.add_all(
                [
                    Transaction(
                        user_id=1, tx_date=date(2026, month, 1), description="Lương",
                        type=TxType.thu, amount=5_000_000,
                    ),
                    Transaction(
                        user_id=1, tx_date=date(2026, month, 5), description="Chi tiêu",
                        type=TxType.chi, amount=-4_000_000,
                    ),
                ]
            )
        await session.commit()

    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_no_deadline_returns_none(seeded_session_factory):
    async with seeded_session_factory() as session:
        result = await check_goal_feasibility(session, user_id=1, target_amount=1_000_000, saved_amount=0, deadline=None)
    assert result is None
    assert build_feasibility_warning(result) is None


@pytest.mark.asyncio
async def test_feasible_goal_both_signals_pass(seeded_session_factory):
    async with seeded_session_factory() as session:
        result = await check_goal_feasibility(
            session, user_id=1, target_amount=500_000, saved_amount=0, deadline=date(2027, 2, 1),  # ~6 months out
        )
    assert result is not None
    assert result.feasible_by_pace is True
    assert result.feasible_by_balance is True
    assert result.feasible is True
    assert build_feasibility_warning(result) is None


@pytest.mark.asyncio
async def test_infeasible_by_pace_only(seeded_session_factory):
    """Required monthly pace (50M in 1 month) dwarfs the realistic ~1M/month average,
    but the (much larger) wallet balance can easily cover the target amount outright."""
    async with seeded_session_factory() as session:
        result = await check_goal_feasibility(
            session, user_id=1, target_amount=50_000_000, saved_amount=0, deadline=date(2026, 9, 1),
        )
    assert result is not None
    assert result.feasible_by_pace is False
    assert result.feasible_by_balance is True
    assert result.feasible is False
    warning = build_feasibility_warning(result)
    assert warning is not None
    assert "nhịp để dành trung bình thật" in warning
    assert "vượt quá số dư ví" not in warning


@pytest.mark.asyncio
async def test_infeasible_by_balance_only(seeded_session_factory):
    """A per-month pace that's individually realistic (spread over a long enough
    horizon) but a total target the current wallet balance can't cover outright yet —
    the "affordable monthly, not affordable as a lump sum today" case the pace check
    alone can't catch."""
    async with seeded_session_factory() as session:
        result = await check_goal_feasibility(
            session, user_id=1, target_amount=250_000_000, saved_amount=0, deadline=date(2051, 8, 1),  # 300 months out
        )
    assert result is not None
    assert result.feasible_by_pace is True
    assert result.feasible_by_balance is False
    assert result.feasible is False
    warning = build_feasibility_warning(result)
    assert warning is not None
    assert "vượt quá số dư ví" in warning
    assert "nhịp để dành trung bình thật" not in warning


@pytest.mark.asyncio
async def test_exclude_goal_id_avoids_double_counting_self(seeded_session_factory):
    async with seeded_session_factory() as session:
        existing = Goal(user_id=1, name="Đã có", target_amount=3_000_000, saved_amount=0, deadline=date(2027, 1, 1))
        session.add(existing)
        await session.commit()
        await session.refresh(existing)

        # Editing this exact goal with unchanged numbers must not double-count its own
        # remaining amount against itself.
        result = await check_goal_feasibility(
            session, user_id=1, target_amount=3_000_000, saved_amount=0, deadline=date(2027, 1, 1),
            exclude_goal_id=existing.id,
        )
    assert result is not None
    assert result.total_committed_if_created == 3_000_000
