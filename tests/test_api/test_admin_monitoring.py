from datetime import date, datetime, timedelta

import pytest

from src.db.models import BankAccount, BankProvider, ChatMessage, ChatRole, ChatSession, Transaction, TxSource, TxType

pytestmark = pytest.mark.asyncio


async def test_user_metrics_counts_active_and_inactive(admin_client_with_db):
    client, session_factory = admin_client_with_db
    async with session_factory() as session:
        session.add(
            Transaction(
                user_id=1, tx_date=date.today(), description="test", type=TxType.chi, amount=-10000,
                source=TxSource.manual,
            )
        )
        await session.commit()

    r = await client.get("/api/v1/admin/user-metrics?granularity=day&periods=7")
    assert r.status_code == 200
    body = r.json()
    assert body["total_users"] == 2
    assert body["active_7d"] == 1
    assert body["active_30d"] == 1
    assert body["inactive_users"] == 1  # admin never transacted or chatted
    assert len(body["daily"]) == 7
    # created_at is DB-stamped in UTC, so the endpoint buckets "today" by UTC —
    # match that here rather than local date.today() (see monitoring.py docstring).
    assert body["daily"][-1]["day"] == datetime.utcnow().date().isoformat()
    assert body["daily"][-1]["active_users"] == 1
    assert sum(d["new_users"] for d in body["daily"]) <= body["total_users"]


async def test_user_metrics_week_bucket_dedupes_active_users(admin_client_with_db):
    """A user active on two different days within the same week bucket must still
    count once — summing daily active counts would double-count them."""
    client, session_factory = admin_client_with_db
    today = datetime.utcnow().date()
    async with session_factory() as session:
        session.add(
            Transaction(
                user_id=1, tx_date=today, description="today", type=TxType.chi, amount=-10000,
                source=TxSource.manual,
            )
        )
        session.add(
            Transaction(
                user_id=1, tx_date=today, description="yesterday", type=TxType.chi, amount=-5000,
                source=TxSource.manual, created_at=datetime.combine(today, datetime.min.time()) - timedelta(hours=20),
            )
        )
        await session.commit()

    r = await client.get("/api/v1/admin/user-metrics?granularity=week&periods=4")
    assert r.status_code == 200
    body = r.json()
    assert len(body["daily"]) == 4
    assert sum(d["active_users"] for d in body["daily"]) == 1


async def test_user_metrics_month_bucket_uses_calendar_months(admin_client_with_db):
    client, _ = admin_client_with_db
    r = await client.get("/api/v1/admin/user-metrics?granularity=month&periods=3")
    assert r.status_code == 200
    body = r.json()
    assert len(body["daily"]) == 3
    # Each bucket's `day` is the 1st of its calendar month.
    for point in body["daily"]:
        assert point["day"].endswith("-01")


async def test_feature_usage_counts_by_source(admin_client_with_db):
    client, session_factory = admin_client_with_db
    async with session_factory() as session:
        session.add(
            Transaction(
                user_id=1, tx_date=date.today(), description="manual", type=TxType.chi, amount=-1000,
                source=TxSource.manual,
            )
        )
        session.add(
            Transaction(
                user_id=1, tx_date=date.today(), description="csv", type=TxType.chi, amount=-2000,
                source=TxSource.csv_import,
            )
        )
        chat_session = ChatSession(user_id=1, title="hi")
        session.add(chat_session)
        await session.flush()
        session.add(ChatMessage(user_id=1, session_id=chat_session.id, role=ChatRole.user, content="hi"))
        session.add(
            ChatMessage(user_id=1, session_id=chat_session.id, role=ChatRole.ai, content="hello")
        )  # not counted — only user messages
        session.add(
            BankAccount(
                user_id=1, provider=BankProvider.sepay, bank_name="TPBank",
                account_number_masked="••••1234", account_number_hash="hash1", sepay_bank_account_id="sepay-1",
            )
        )
        await session.commit()

    r = await client.get("/api/v1/admin/feature-usage")
    assert r.status_code == 200
    by_feature = {item["feature"]: item["count"] for item in r.json()["items"]}
    assert by_feature["Nhập tay"] == 1
    assert by_feature["Import CSV/Excel"] == 1
    assert by_feature["Chat với AI"] == 1
    assert by_feature["Liên kết tài khoản ngân hàng"] == 1
    assert by_feature["OCR hóa đơn"] == 0


async def test_revenue_is_deterministic_and_internally_consistent(admin_client_with_db):
    client, _ = admin_client_with_db
    r1 = await client.get("/api/v1/admin/revenue")
    r2 = await client.get("/api/v1/admin/revenue")
    assert r1.status_code == 200
    assert r1.json() == r2.json()  # deterministic — no flicker on refresh

    body = r1.json()
    assert body["is_mock"] is True
    assert sum(p["subscribers"] for p in body["by_plan"]) == body["total_subscriptions"]
    assert sum(p["revenue"] for p in body["by_plan"]) == body["total_revenue"]
    assert len(body["by_period"]) == 6

    # Subscribers are tied to real users, not an invented count.
    assert len(body["subscribers"]) == body["total_subscriptions"]
    real_user_ids = {1, 2}  # user@finmate.vn, admin@finmate.vn — seeded by admin_client_with_db
    for sub in body["subscribers"]:
        assert sub["user_id"] in real_user_ids
        assert sub["full_name"]
        assert sub["plan"] in {"Cơ bản", "Plus", "Pro"}


async def test_non_admin_cannot_access_monitoring_endpoints(client):
    for path in ("/api/v1/admin/user-metrics", "/api/v1/admin/feature-usage", "/api/v1/admin/revenue"):
        r = await client.get(path)
        assert r.status_code == 403
