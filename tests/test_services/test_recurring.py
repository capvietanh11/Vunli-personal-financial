from datetime import date

import pytest
import pytest_asyncio

from src.db.models import Category, RecurringStatus, RecurringTransaction, Role, Transaction, TxType, User
from src.services.categorization import CategorySuggestion
from src.services.recurring import (
    detect_and_upsert_recurring_transactions,
    detect_recurring_candidates,
    normalize_description,
)
from tests.conftest import make_test_session_factory


def _tx(tx_date: date, description: str, amount: int, tx_type: TxType = TxType.chi, category_id: int | None = None) -> Transaction:
    return Transaction(
        user_id=1, tx_date=tx_date, description=description, type=tx_type, amount=amount, category_id=category_id
    )


def test_normalize_strips_reference_numbers_and_case():
    a = normalize_description("FT23011234567 Thanh toan Internet FPT")
    b = normalize_description("ft23099876543   THANH TOAN internet fpt")
    assert a == b
    assert "23011234567" not in a


def test_normalize_keeps_counterparty_account_number_as_signal():
    """MB Bank statements often have no merchant name at all — the counterparty account
    number is the only stable identifier. It must survive normalization so recurring
    transfers to the same account (rent, a fixed allowance, etc.) can still be grouped."""
    assert normalize_description("0374839201") == "0374839201"
    assert normalize_description("FT23011234567 chuyen tien 0374839201") == "chuyen tien 0374839201"


def test_normalize_strips_embedded_transaction_date():
    # A bare 6-digit run mid-description is almost always a transaction date (differs
    # every occurrence) — must be stripped or an otherwise-identical recurring payment
    # would never normalize to the same key twice.
    a = normalize_description("IBFT 220110 TO 0374839201 tien nha")
    b = normalize_description("IBFT 220209 TO 0374839201 tien nha")
    assert a == b == "ibft to 0374839201 tien nha"


def test_detects_recurring_pattern_from_account_number_only_description():
    """The exact case that used to be silently dropped: a near-numeric-only MB Bank
    description with no merchant name, where the counterparty account number is the
    only thing repeating."""
    transactions = [
        _tx(date(2026, 1, 5), "0374839201", -3_000_000),
        _tx(date(2026, 2, 5), "0374839201", -3_000_000),
        _tx(date(2026, 3, 5), "0374839201", -3_000_000),
    ]
    candidates = detect_recurring_candidates(transactions)
    assert len(candidates) == 1
    assert candidates[0]["frequency"] == "monthly"
    assert candidates[0]["occurrence_count"] == 3


def test_detects_monthly_recurring_pattern():
    transactions = [
        _tx(date(2026, 1, 5), "Netflix subscription", -260_000),
        _tx(date(2026, 2, 4), "Netflix subscription", -260_000),
        _tx(date(2026, 3, 6), "Netflix subscription", -260_000),
        _tx(date(2026, 4, 5), "Netflix subscription", -260_000),
    ]
    candidates = detect_recurring_candidates(transactions)
    assert len(candidates) == 1
    c = candidates[0]
    assert c["frequency"] == "monthly"
    assert c["occurrence_count"] == 4
    assert c["amount"] == 260_000
    assert c["last_transaction_date"] == date(2026, 4, 5)
    assert c["next_expected_date"] == date(2026, 5, 5)


def test_detects_yearly_recurring_pattern():
    transactions = [
        _tx(date(2024, 6, 10), "Bao hiem oto", -2_400_000),
        _tx(date(2025, 6, 12), "Bao hiem oto", -2_400_000),
    ]
    candidates = detect_recurring_candidates(transactions)
    assert len(candidates) == 1
    assert candidates[0]["frequency"] == "yearly"


def test_next_expected_date_handles_month_rollover():
    transactions = [
        _tx(date(2026, 1, 31), "Rent", -5_000_000),
        _tx(date(2026, 2, 28) if not _is_leap(2026) else date(2026, 2, 29), "Rent", -5_000_000),
    ]
    candidates = detect_recurring_candidates(transactions)
    assert len(candidates) == 1
    # last date is the Feb one; +1 month from Feb should clamp to a valid March day
    assert candidates[0]["next_expected_date"].month == 3


def _is_leap(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def test_irregular_gaps_are_not_flagged_recurring():
    transactions = [
        _tx(date(2026, 1, 5), "Sua xe", -800_000),
        _tx(date(2026, 1, 12), "Sua xe", -800_000),
        _tx(date(2026, 3, 20), "Sua xe", -800_000),
    ]
    assert detect_recurring_candidates(transactions) == []


def test_single_occurrence_is_never_recurring():
    assert detect_recurring_candidates([_tx(date(2026, 1, 5), "One-off", -800_000)]) == []


def test_amount_outlier_is_excluded_from_cluster():
    # Outlier is the most recent occurrence — dropping it just shortens the series
    # rather than breaking the internal date-gap consistency of the ones that remain.
    transactions = [
        _tx(date(2026, 1, 5), "Dien nuoc", -300_000),
        _tx(date(2026, 2, 5), "Dien nuoc", -310_000),
        _tx(date(2026, 3, 5), "Dien nuoc", -305_000),
        _tx(date(2026, 4, 5), "Dien nuoc", -3_000_000),  # way outside tolerance, e.g. a data error
    ]
    candidates = detect_recurring_candidates(transactions)
    assert len(candidates) == 1
    assert candidates[0]["occurrence_count"] == 3  # the outlier is dropped, remaining 3 still qualify
    assert candidates[0]["last_transaction_date"] == date(2026, 3, 5)


def test_different_transaction_types_are_not_grouped_together():
    transactions = [
        _tx(date(2026, 1, 5), "Luong", 15_000_000, tx_type=TxType.thu),
        _tx(date(2026, 2, 5), "Luong", 15_000_000, tx_type=TxType.chi),
    ]
    assert detect_recurring_candidates(transactions) == []


def test_category_majority_vote():
    transactions = [
        _tx(date(2026, 1, 5), "Gym membership", -500_000, category_id=1),
        _tx(date(2026, 2, 5), "Gym membership", -500_000, category_id=1),
        _tx(date(2026, 3, 5), "Gym membership", -500_000, category_id=2),
    ]
    candidates = detect_recurring_candidates(transactions)
    assert candidates[0]["category_id"] == 1


@pytest_asyncio.fixture
async def seeded_session_factory():
    from src.db.base import Base

    engine, test_session_local = make_test_session_factory()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with test_session_local() as session:
        session.add(User(id=1, full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        session.add(Category(id=1, name="Giải trí", icon="🎬", color="#000", type=TxType.chi, is_default=True))
        await session.commit()
    yield test_session_local
    await engine.dispose()


@pytest.mark.asyncio
async def test_upsert_creates_pending_row_for_new_pattern(seeded_session_factory):
    async with seeded_session_factory() as session:
        for d in [date(2026, 1, 5), date(2026, 2, 4), date(2026, 3, 6)]:
            session.add(_tx(d, "Netflix subscription", -260_000, category_id=1))
        await session.commit()

        newly = await detect_and_upsert_recurring_transactions(session, user_id=1)
        await session.commit()

    assert len(newly) == 1
    assert newly[0].status == RecurringStatus.pending_confirmation
    assert newly[0].occurrence_count == 3


@pytest.mark.asyncio
async def test_upsert_does_not_duplicate_on_second_run(seeded_session_factory):
    async with seeded_session_factory() as session:
        for d in [date(2026, 1, 5), date(2026, 2, 4), date(2026, 3, 6)]:
            session.add(_tx(d, "Netflix subscription", -260_000, category_id=1))
        await session.commit()
        await detect_and_upsert_recurring_transactions(session, user_id=1)
        await session.commit()

        newly_second_run = await detect_and_upsert_recurring_transactions(session, user_id=1)
        await session.commit()

        from sqlalchemy import select

        all_rows = (
            await session.scalars(select(RecurringTransaction).where(RecurringTransaction.user_id == 1))
        ).all()

    assert newly_second_run == []  # already exists — refreshed in place, not re-created
    assert len(all_rows) == 1


@pytest.mark.asyncio
async def test_confirmed_status_survives_re_detection(seeded_session_factory):
    async with seeded_session_factory() as session:
        for d in [date(2026, 1, 5), date(2026, 2, 4), date(2026, 3, 6)]:
            session.add(_tx(d, "Netflix subscription", -260_000, category_id=1))
        await session.commit()
        newly = await detect_and_upsert_recurring_transactions(session, user_id=1)
        newly[0].status = RecurringStatus.confirmed
        await session.commit()

        # a new occurrence arrives and detection re-runs (e.g. another CSV import)
        session.add(_tx(date(2026, 4, 5), "Netflix subscription", -260_000, category_id=1))
        await session.commit()
        await detect_and_upsert_recurring_transactions(session, user_id=1)
        await session.commit()

        from sqlalchemy import select

        row = (await session.scalars(select(RecurringTransaction).where(RecurringTransaction.user_id == 1))).one()

    assert row.status == RecurringStatus.confirmed  # not reset to pending
    assert row.occurrence_count == 4  # but occurrence data still refreshed


@pytest.mark.asyncio
async def test_upsert_auto_classifies_pattern_with_no_category(monkeypatch, seeded_session_factory):
    """Source transactions with no category (e.g. bank-synced, never classified) should
    still get an AI-suggested category on the resulting recurring-transaction proposal
    rather than being left blank."""

    async def confident_suggestion(description, tx_type, categories, **kwargs):
        return CategorySuggestion(1, 0.9, "Netflix")  # id=1 "Giải trí", seeded by the fixture

    monkeypatch.setattr("src.services.recurring.suggest_category_for_transaction", confident_suggestion)

    async with seeded_session_factory() as session:
        for d in [date(2026, 1, 5), date(2026, 2, 4), date(2026, 3, 6)]:
            session.add(_tx(d, "Netflix subscription", -260_000, category_id=None))
        await session.commit()

        newly = await detect_and_upsert_recurring_transactions(session, user_id=1)
        await session.commit()

    assert newly[0].category_id == 1


@pytest.mark.asyncio
async def test_upsert_leaves_category_blank_when_suggestion_unconfident(monkeypatch, seeded_session_factory):
    async def unsure_suggestion(description, tx_type, categories, **kwargs):
        return CategorySuggestion(1, 0.1, None)  # below the default 0.6 threshold

    monkeypatch.setattr("src.services.recurring.suggest_category_for_transaction", unsure_suggestion)

    async with seeded_session_factory() as session:
        for d in [date(2026, 1, 5), date(2026, 2, 4), date(2026, 3, 6)]:
            session.add(_tx(d, "Netflix subscription", -260_000, category_id=None))
        await session.commit()

        newly = await detect_and_upsert_recurring_transactions(session, user_id=1)
        await session.commit()

    assert newly[0].category_id is None
