from datetime import date

import pytest
import pytest_asyncio

from scripts.backfill_categories import _backfill_user
from src.db.models import Category, ClassificationStatus, Role, Transaction, TxType, User
from src.services.categorization import CategorySuggestion
from tests.conftest import make_test_session_factory


@pytest_asyncio.fixture
async def seeded_session_factory():
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Ăn uống", icon="🍜", color="#000", type=TxType.chi, is_default=True))
        session.add(Category(id=2, name="Di chuyển", icon="🚕", color="#000", type=TxType.chi, is_default=True))
        # confident (id=1), unconfident (id=2), and no-suggestion transactions — matched
        # to the stub below by row_number == transaction.id, i.e. insertion order (1, 2, 3).
        session.add(Transaction(id=1, user_id=1, tx_date=date(2026, 1, 5), description="Bun cha", type=TxType.chi, amount=-45000))
        session.add(Transaction(id=2, user_id=1, tx_date=date(2026, 1, 6), description="???", type=TxType.chi, amount=-20000))
        session.add(Transaction(id=3, user_id=1, tx_date=date(2026, 1, 7), description="xyz", type=TxType.chi, amount=-10000))
        # Already categorized — must never be touched by the backfill.
        session.add(Transaction(id=4, user_id=1, tx_date=date(2026, 1, 8), description="Grab", type=TxType.chi, amount=-30000, category_id=2))
        await session.commit()
    yield test_session_local
    await engine.dispose()


async def _fake_suggest_categories(rows, categories):
    """id=1 -> confident match, id=2 -> unconfident match, id=3 -> no suggestion at all."""
    return {1: CategorySuggestion(1, 0.9, "Bún chả 24"), 2: CategorySuggestion(1, 0.3, None)}


@pytest.mark.asyncio
async def test_dry_run_reports_without_writing(monkeypatch, seeded_session_factory):
    monkeypatch.setattr("scripts.backfill_categories.suggest_categories", _fake_suggest_categories)

    async with seeded_session_factory() as session:
        result = await _backfill_user(session, user_id=1, apply=False)
        await session.commit()

        assert result == {"scanned": 3, "classified": 1, "needs_review": 2}

        # Dry-run must not touch the database at all.
        tx1 = await session.get(Transaction, 1)
        assert tx1.category_id is None
        assert tx1.classification_status is None


@pytest.mark.asyncio
async def test_apply_writes_confident_matches_and_flags_the_rest(monkeypatch, seeded_session_factory):
    monkeypatch.setattr("scripts.backfill_categories.suggest_categories", _fake_suggest_categories)

    async with seeded_session_factory() as session:
        result = await _backfill_user(session, user_id=1, apply=True)
        await session.commit()

        assert result == {"scanned": 3, "classified": 1, "needs_review": 2}

        tx1 = await session.get(Transaction, 1)
        assert tx1.category_id == 1
        assert tx1.classification_status == ClassificationStatus.classified
        assert tx1.classification_confidence == 0.9
        assert tx1.merchant == "Bún chả 24"

        tx2 = await session.get(Transaction, 2)  # confidence 0.3 < default threshold 0.6
        assert tx2.category_id is None
        assert tx2.classification_status == ClassificationStatus.needs_review

        tx3 = await session.get(Transaction, 3)  # no suggestion returned at all
        assert tx3.category_id is None
        assert tx3.classification_status == ClassificationStatus.needs_review

        # Already-categorized transaction is excluded from the scan entirely.
        tx4 = await session.get(Transaction, 4)
        assert tx4.category_id == 2
        assert tx4.classification_status is None


@pytest.mark.asyncio
async def test_no_uncategorized_transactions_is_a_no_op(seeded_session_factory):
    async with seeded_session_factory() as session:
        for tx_id in (1, 2, 3):
            tx = await session.get(Transaction, tx_id)
            tx.category_id = 1
        await session.commit()

        result = await _backfill_user(session, user_id=1, apply=True)
        assert result == {"scanned": 0, "classified": 0, "needs_review": 0}


@pytest.mark.asyncio
async def test_other_users_transactions_are_never_scanned(monkeypatch, seeded_session_factory):
    called = False

    async def _fail_if_called(rows, categories):
        nonlocal called
        called = True
        return {}

    monkeypatch.setattr("scripts.backfill_categories.suggest_categories", _fail_if_called)

    async with seeded_session_factory() as session:
        result = await _backfill_user(session, user_id=999, apply=False)

    assert result == {"scanned": 0, "classified": 0, "needs_review": 0}
    assert called is False
