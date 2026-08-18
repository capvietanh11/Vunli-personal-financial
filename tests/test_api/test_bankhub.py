import json

import pytest
from sqlalchemy import select

from src.config import get_settings
from src.db.models import BankAccount, BankProvider, Role, Transaction, TxSource, User

pytestmark = pytest.mark.asyncio

WEBHOOK_URL = "/api/v1/integrations/sepay/bankhub/webhook"
TEST_NOTIFY_KEY = "test-bankhub-notify-key"


@pytest.fixture(autouse=True)
def _bankhub_test_settings(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "sepay_bankhub_notify_api_key", TEST_NOTIFY_KEY)
    monkeypatch.setattr(settings, "sepay_account_hash_secret", "test-hash-secret")
    monkeypatch.setattr(settings, "sepay_classification_confidence_threshold", 0.6)


def _mock_classification(monkeypatch, category_id, confidence):
    async def _fake(*args, **kwargs):
        return category_id, confidence

    monkeypatch.setattr("src.services.bank_sync.suggest_category_for_transaction", _fake)


def _ipn_payload(**overrides) -> dict:
    base = {
        "gateway": "TPBank",
        "transaction_date": "2026-08-18 10:00:00",
        "account_number": "0123456789",
        "bank_account_xid": "bh-acc-xid-001",
        "content": "Chuyen tien",
        "transfer_type": "credit",
        "amount": 100000,
        "reference_code": "FT-BH-001",
        "transaction_id": "bh-tx-1",
    }
    base.update(overrides)
    return base


async def _post_webhook(ac, payload: dict, api_key: str | None = TEST_NOTIFY_KEY):
    headers = {"Authorization": f"Apikey {api_key}"} if api_key is not None else {}
    return await ac.post(WEBHOOK_URL, content=json.dumps(payload).encode(), headers=headers)


class TestBankHubLinkToken:
    async def test_creates_company_lazily_and_returns_hosted_link_url(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        created_company_names = []

        async def fake_create_company(full_name):
            created_company_names.append(full_name)
            return "company-xid-1"

        async def fake_create_link_token(company_xid, purpose="LINK_BANK_ACCOUNT", completion_redirect_uri=None):
            assert company_xid == "company-xid-1"
            assert purpose == "LINK_BANK_ACCOUNT"
            return {"hosted_link_url": "https://bankhub.sepay.vn/link/abc", "expires_at": "2026-08-18T11:00:00Z"}

        monkeypatch.setattr("src.api.bankhub.create_company", fake_create_company)
        monkeypatch.setattr("src.api.bankhub.create_link_token", fake_create_link_token)

        res = await ac.post("/api/v1/bankhub/link-token")
        assert res.status_code == 200
        assert res.json()["hosted_link_url"] == "https://bankhub.sepay.vn/link/abc"
        assert created_company_names == ["Demo"]

        async with session_factory() as session:
            user = await session.get(User, 1)
            assert user.bankhub_company_xid == "company-xid-1"

    async def test_reuses_existing_company_xid(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        async with session_factory() as session:
            user = await session.get(User, 1)
            user.bankhub_company_xid = "existing-company-xid"
            await session.commit()

        async def fail_create_company(full_name):
            raise AssertionError("must not create a second company for the same user")

        async def fake_create_link_token(company_xid, purpose="LINK_BANK_ACCOUNT", completion_redirect_uri=None):
            assert company_xid == "existing-company-xid"
            return {"hosted_link_url": "https://bankhub.sepay.vn/link/xyz", "expires_at": None}

        monkeypatch.setattr("src.api.bankhub.create_company", fail_create_company)
        monkeypatch.setattr("src.api.bankhub.create_link_token", fake_create_link_token)

        res = await ac.post("/api/v1/bankhub/link-token")
        assert res.status_code == 200


class TestBankHubSync:
    async def test_sync_creates_bank_accounts_for_current_user(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        async with session_factory() as session:
            user = await session.get(User, 1)
            user.bankhub_company_xid = "company-xid-1"
            await session.commit()

        async def fake_list(company_xid):
            assert company_xid == "company-xid-1"
            return [
                {"xid": "bh-acc-1", "account_number": "0123456789", "brand_name": "TPBank",
                 "active": True, "accumulated": 1_000_000},
                {"xid": "bh-acc-2", "account_number": "0987654321", "brand_name": "MBBank",
                 "active": False, "accumulated": 0},  # inactive — must be skipped
            ]

        monkeypatch.setattr("src.api.bankhub.list_company_bank_accounts", fake_list)

        res = await ac.post("/api/v1/bankhub/sync")
        assert res.status_code == 200
        body = res.json()
        assert len(body) == 1
        assert body[0]["bank_name"] == "TPBank"
        assert body[0]["current_balance"] == 1_000_000

        async with session_factory() as session:
            row = await session.scalar(
                select(BankAccount).where(BankAccount.sepay_bank_account_id == "bh-acc-1")
            )
            assert row.provider == BankProvider.sepay_bankhub
            assert row.user_id == 1

    async def test_sync_never_reassigns_an_account_owned_by_another_user(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        async with session_factory() as session:
            user2 = User(full_name="User Two", email="user2@finmate.vn", password_hash="x", role=Role.user)
            session.add(user2)
            await session.commit()
            await session.refresh(user2)
            session.add(
                BankAccount(
                    user_id=user2.id,
                    provider=BankProvider.sepay_bankhub,
                    bank_name="TPBank",
                    account_number_masked="••••6789",
                    account_number_hash="hash",
                    sepay_bank_account_id="bh-acc-1",
                )
            )
            user1 = await session.get(User, 1)
            user1.bankhub_company_xid = "company-xid-1"
            await session.commit()

        async def fake_list(company_xid):
            return [{"xid": "bh-acc-1", "account_number": "0123456789", "brand_name": "TPBank",
                     "active": True, "accumulated": 1_000_000}]

        monkeypatch.setattr("src.api.bankhub.list_company_bank_accounts", fake_list)

        res = await ac.post("/api/v1/bankhub/sync")
        assert res.status_code == 200
        assert res.json() == []  # nothing synced for user 1

        async with session_factory() as session:
            row = await session.scalar(select(BankAccount).where(BankAccount.sepay_bank_account_id == "bh-acc-1"))
            assert row.user_id == user2.id  # untouched


class TestBankHubWebhook:
    async def test_valid_notify_key_creates_transaction(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, None, 0.0)
        async with session_factory() as session:
            session.add(
                BankAccount(
                    user_id=1, provider=BankProvider.sepay_bankhub, bank_name="TPBank",
                    account_number_masked="••••6789", account_number_hash="hash",
                    sepay_bank_account_id="bh-acc-xid-001",
                )
            )
            await session.commit()

        res = await _post_webhook(ac, _ipn_payload())
        assert res.status_code == 200
        assert res.json() == {"success": True}

        async with session_factory() as session:
            tx = (await session.scalars(select(Transaction).where(Transaction.source == TxSource.sepay))).one()
            assert tx.user_id == 1
            assert tx.amount == 100000
            assert tx.external_transaction_id == "bh-tx-1"

    async def test_wrong_notify_key_is_rejected(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, None, 0.0)
        res = await _post_webhook(ac, _ipn_payload(), api_key="wrong-key")
        assert res.status_code == 401

    async def test_missing_authorization_header_is_rejected(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        res = await _post_webhook(ac, _ipn_payload(), api_key=None)
        assert res.status_code == 401

    async def test_debit_transaction_is_negative(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, None, 0.0)
        async with session_factory() as session:
            session.add(
                BankAccount(
                    user_id=1, provider=BankProvider.sepay_bankhub, bank_name="TPBank",
                    account_number_masked="••••6789", account_number_hash="hash",
                    sepay_bank_account_id="bh-acc-xid-001",
                )
            )
            await session.commit()

        res = await _post_webhook(ac, _ipn_payload(transfer_type="debit", amount=50000, transaction_id="bh-tx-2"))
        assert res.status_code == 200

        async with session_factory() as session:
            tx = (await session.scalars(select(Transaction).where(Transaction.source == TxSource.sepay))).one()
            assert tx.amount == -50000

    async def test_disconnected_account_does_not_sync(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_classification(monkeypatch, None, 0.0)
        async with session_factory() as session:
            session.add(
                BankAccount(
                    user_id=1, provider=BankProvider.sepay_bankhub, bank_name="TPBank",
                    account_number_masked="••••6789", account_number_hash="hash",
                    sepay_bank_account_id="bh-acc-xid-001", connection_status="disconnected",
                )
            )
            await session.commit()

        res = await _post_webhook(ac, _ipn_payload())
        assert res.status_code == 200

        async with session_factory() as session:
            count = len((await session.scalars(select(Transaction))).all())
            assert count == 0
