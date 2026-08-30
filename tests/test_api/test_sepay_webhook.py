import hashlib
import hmac as hmac_lib
import json
import time

import pytest
from sqlalchemy import select

from src.config import get_settings
from src.db.models import BankAccount, BankProvider, Role, Transaction, TxSource, TxType, User
from src.services.bank_sync import hash_account_number, mask_account_number
from src.services.categorization import CategorySuggestion

pytestmark = pytest.mark.asyncio

WEBHOOK_URL = "/api/v1/integrations/sepay/webhook"
TEST_SECRET = "test-webhook-secret"
TEST_APIKEY = "test-webhook-apikey"


@pytest.fixture(autouse=True)
def _sepay_test_settings(monkeypatch):
    """Isolates every test from whatever real SePay credentials happen to be in the
    developer's .env — same reasoning as conftest.py's isolate_test_delivery_settings."""
    settings = get_settings()
    monkeypatch.setattr(settings, "sepay_webhook_auth_method", "hmac")
    monkeypatch.setattr(settings, "sepay_webhook_secret", TEST_SECRET)
    monkeypatch.setattr(settings, "sepay_webhook_api_key", TEST_APIKEY)
    monkeypatch.setattr(settings, "sepay_account_hash_secret", "test-hash-secret")
    monkeypatch.setattr(settings, "classification_confidence_threshold", 0.6)


def _sign(body: bytes, secret: str = TEST_SECRET) -> dict:
    ts = str(int(time.time()))
    signed = f"{ts}.".encode() + body
    sig = "sha256=" + hmac_lib.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    return {"X-SePay-Timestamp": ts, "X-SePay-Signature": sig}


def _payload(**overrides) -> dict:
    base = {
        "id": 100001,
        "gateway": "TPBank",
        "transactionDate": "2026-08-15 10:30:00",
        "accountNumber": "0123456789",
        "content": "Tien nuoc thang 8",
        "transferType": "out",
        "transferAmount": 50000,
        "accumulated": 1950000,
        "referenceCode": "FT-DEMO-001",
    }
    base.update(overrides)
    return base


async def _post_webhook(ac, payload: dict, headers: dict | None = None):
    body = json.dumps(payload).encode()
    return await ac.post(WEBHOOK_URL, content=body, headers=headers if headers is not None else _sign(body))


async def _seed_bank_account(
    session_factory, user_id: int, account_number: str, sepay_id: str, bank_name: str = "TPBank"
) -> None:
    async with session_factory() as session:
        session.add(
            BankAccount(
                user_id=user_id,
                provider=BankProvider.sepay,
                bank_name=bank_name,
                account_number_masked=mask_account_number(account_number),
                account_number_hash=hash_account_number(account_number),
                sepay_bank_account_id=sepay_id,
            )
        )
        await session.commit()


def _mock_classification(
    monkeypatch, category_id: int | None, confidence: float, merchant: str | None = None, source: str = "llm"
):
    async def _fake(*args, **kwargs):
        return CategorySuggestion(category_id, confidence, merchant, source=source)

    monkeypatch.setattr("src.services.bank_sync.suggest_category_for_transaction", _fake)


def _mock_classification_error(monkeypatch):
    async def _fake(*args, **kwargs):
        raise RuntimeError("LLM boom")

    monkeypatch.setattr("src.services.bank_sync.suggest_category_for_transaction", _fake)


class TestSepayWebhook:
    async def test_valid_webhook_creates_expense_transaction(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, None, 0.0)
        await _seed_bank_account(session_factory, user_id=1, account_number="0123456789", sepay_id="bank_demo_001")

        res = await _post_webhook(ac, _payload())
        assert res.status_code == 200
        assert res.json() == {"success": True}

        async with session_factory() as session:
            tx = (await session.scalars(select(Transaction).where(Transaction.source == TxSource.sepay))).one()
            assert tx.user_id == 1
            assert tx.type == TxType.chi
            assert tx.amount == -50000
            assert tx.external_transaction_id == "100001"
            assert tx.reference_code == "FT-DEMO-001"
            assert str(tx.tx_time) == "10:30:00"  # from "transactionDate": "2026-08-15 10:30:00"

    async def test_missing_transaction_date_leaves_tx_time_null(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, None, 0.0)
        await _seed_bank_account(session_factory, user_id=1, account_number="0123456789", sepay_id="bank_demo_001")

        res = await _post_webhook(ac, _payload(transactionDate=""))
        assert res.status_code == 200

        async with session_factory() as session:
            tx = (await session.scalars(select(Transaction).where(Transaction.source == TxSource.sepay))).one()
            assert tx.tx_time is None

    async def test_income_transaction(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, None, 0.0)
        await _seed_bank_account(session_factory, user_id=1, account_number="0123456789", sepay_id="bank_demo_001")

        res = await _post_webhook(ac, _payload(id=100002, transferType="in", transferAmount=2_000_000))
        assert res.status_code == 200

        async with session_factory() as session:
            tx = (await session.scalars(select(Transaction).where(Transaction.source == TxSource.sepay))).one()
            assert tx.type == TxType.thu
            assert tx.amount == 2_000_000

    async def test_wrong_hmac_signature_is_rejected(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, None, 0.0)
        await _seed_bank_account(session_factory, user_id=1, account_number="0123456789", sepay_id="bank_demo_001")

        body = json.dumps(_payload()).encode()
        res = await ac.post(WEBHOOK_URL, content=body, headers=_sign(body, secret="wrong-secret"))
        assert res.status_code == 401

        async with session_factory() as session:
            count = len((await session.scalars(select(Transaction).where(Transaction.source == TxSource.sepay))).all())
            assert count == 0

    async def test_wrong_api_key_is_rejected(self, client_with_db, monkeypatch):
        ac, _ = client_with_db
        settings = get_settings()
        monkeypatch.setattr(settings, "sepay_webhook_auth_method", "apikey")

        body = json.dumps(_payload()).encode()
        res = await ac.post(WEBHOOK_URL, content=body, headers={"Authorization": "Apikey wrong-key"})
        assert res.status_code == 401

    async def test_duplicate_webhook_does_not_create_second_transaction(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, None, 0.0)
        await _seed_bank_account(session_factory, user_id=1, account_number="0123456789", sepay_id="bank_demo_001")

        payload = _payload()
        res1 = await _post_webhook(ac, payload)
        res2 = await _post_webhook(ac, payload)
        assert res1.status_code == 200
        assert res2.status_code == 200
        assert res2.json() == {"success": True}

        async with session_factory() as session:
            count = len((await session.scalars(select(Transaction).where(Transaction.source == TxSource.sepay))).all())
            assert count == 1

    async def test_unmatched_bank_account_does_not_create_transaction_for_anyone(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, None, 0.0)
        # No BankAccount seeded for this account number at all.

        res = await _post_webhook(ac, _payload(accountNumber="9999999999"))
        assert res.status_code == 200
        assert res.json() == {"success": True}

        async with session_factory() as session:
            count = len((await session.scalars(select(Transaction))).all())
            assert count == 0

    async def test_low_confidence_classification_marks_needs_review(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, category_id=1, confidence=0.3)
        await _seed_bank_account(session_factory, user_id=1, account_number="0123456789", sepay_id="bank_demo_001")

        res = await _post_webhook(ac, _payload())
        assert res.status_code == 200

        async with session_factory() as session:
            tx = (await session.scalars(select(Transaction).where(Transaction.source == TxSource.sepay))).one()
            assert tx.category_id == 1
            assert tx.classification_status == "needs_review"

    async def test_high_confidence_llm_classification_marks_classified(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, category_id=1, confidence=0.9, source="llm")
        await _seed_bank_account(session_factory, user_id=1, account_number="0123456789", sepay_id="bank_demo_001")

        res = await _post_webhook(ac, _payload())
        assert res.status_code == 200

        async with session_factory() as session:
            tx = (await session.scalars(select(Transaction).where(Transaction.source == TxSource.sepay))).one()
            assert tx.category_id == 1
            assert tx.classification_status == "classified"

    async def test_high_confidence_ml_classification_still_marks_needs_review(self, client_with_db, monkeypatch):
        """Regression test: Tier 1 (ML) confidence is a raw tree-leaf probability, not a
        calibrated correctness estimate, and the SePay webhook is the only classification
        call site with no human review before the category is written -- so even a
        high-confidence ML pick must never auto-commit here (see bank_sync.py)."""
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, category_id=1, confidence=0.9, source="ml")
        await _seed_bank_account(session_factory, user_id=1, account_number="0123456789", sepay_id="bank_demo_001")

        res = await _post_webhook(ac, _payload())
        assert res.status_code == 200

        async with session_factory() as session:
            tx = (await session.scalars(select(Transaction).where(Transaction.source == TxSource.sepay))).one()
            assert tx.category_id == 1  # still kept as the pre-filled guess for the reviewer
            assert tx.classification_status == "needs_review"

    async def test_classification_failure_does_not_lose_transaction(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_classification_error(monkeypatch)
        await _seed_bank_account(session_factory, user_id=1, account_number="0123456789", sepay_id="bank_demo_001")

        res = await _post_webhook(ac, _payload())
        assert res.status_code == 200

        async with session_factory() as session:
            tx = (await session.scalars(select(Transaction).where(Transaction.source == TxSource.sepay))).one()
            assert tx.classification_status == "failed"
            assert tx.category_id is None

    async def test_missing_balance_marks_estimated(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, None, 0.0)
        await _seed_bank_account(session_factory, user_id=1, account_number="0123456789", sepay_id="bank_demo_001")

        # accumulated=0 is SePay's "this bank doesn't support balance sync" sentinel —
        # must never be trusted as a real zero balance.
        res = await _post_webhook(ac, _payload(accumulated=0))
        assert res.status_code == 200

        async with session_factory() as session:
            bank_account = await session.scalar(select(BankAccount).where(BankAccount.user_id == 1))
            assert bank_account.balance_source == "estimated"
            assert bank_account.current_balance == -50000  # 0 baseline - 50,000đ expense

    async def test_real_balance_is_used_when_provided(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, None, 0.0)
        await _seed_bank_account(session_factory, user_id=1, account_number="0123456789", sepay_id="bank_demo_001")

        res = await _post_webhook(ac, _payload(accumulated=1_950_000))
        assert res.status_code == 200

        async with session_factory() as session:
            bank_account = await session.scalar(select(BankAccount).where(BankAccount.user_id == 1))
            assert bank_account.balance_source == "real"
            assert bank_account.current_balance == 1_950_000

    async def test_disconnected_bank_account_does_not_sync_new_transactions(self, client_with_db, monkeypatch):
        """Regression test: unlinking in FinMate can't disconnect the underlying SePay
        merchant-level bank connection, so webhooks keep arriving for a disconnected
        account. They must be ignored, not silently synced to whoever still owns the row."""
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, None, 0.0)
        await _seed_bank_account(session_factory, user_id=1, account_number="0123456789", sepay_id="bank_demo_001")
        async with session_factory() as session:
            bank_account = await session.scalar(select(BankAccount).where(BankAccount.user_id == 1))
            bank_account.connection_status = "disconnected"
            await session.commit()

        res = await _post_webhook(ac, _payload())
        assert res.status_code == 200
        assert res.json() == {"success": True}  # still ack'd so SePay doesn't retry forever

        async with session_factory() as session:
            count = len((await session.scalars(select(Transaction))).all())
            assert count == 0

    async def test_two_users_bank_accounts_do_not_cross_contaminate(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, None, 0.0)

        async with session_factory() as session:
            user2 = User(full_name="User Two", email="user2@finmate.vn", password_hash="x", role=Role.user)
            session.add(user2)
            await session.commit()
            await session.refresh(user2)
            user2_id = user2.id

        await _seed_bank_account(session_factory, user_id=1, account_number="0123456789", sepay_id="bank_demo_001")
        await _seed_bank_account(session_factory, user_id=user2_id, account_number="0987654321", sepay_id="bank_demo_002")

        res = await _post_webhook(ac, _payload(id=200001, accountNumber="0987654321"))
        assert res.status_code == 200

        async with session_factory() as session:
            tx = (await session.scalars(select(Transaction).where(Transaction.source == TxSource.sepay))).one()
            assert tx.user_id == user2_id
