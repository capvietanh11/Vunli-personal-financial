import pytest

from src.db.models import BankAccount, BankProvider
from src.services.bank_sync import hash_account_number, mask_account_number

pytestmark = pytest.mark.asyncio

SEPAY_ACCOUNTS_RESPONSE = [
    {
        "id": 42,
        "account_number": "0123456789",
        "account_holder_name": "PHAM TIEN ANH",
        "bank_full_name": "Ngân hàng TMCP Tiên Phong",
        "bank_short_name": "TPBank",
        "accumulated": 1_950_000,
    }
]


def _mock_sepay_accounts(monkeypatch, accounts=None):
    async def _fake():
        return accounts if accounts is not None else SEPAY_ACCOUNTS_RESPONSE

    monkeypatch.setattr("src.api.bank_accounts.list_sepay_bank_accounts", _fake)


class TestBankAccountsList:
    async def test_list_empty_by_default(self, client):
        res = await client.get("/api/v1/bank-accounts")
        assert res.status_code == 200
        assert res.json() == []


class TestSepayAccountLookup:
    async def test_finds_account_by_exact_number(self, client, monkeypatch):
        _mock_sepay_accounts(monkeypatch)
        res = await client.get("/api/v1/bank-accounts/sepay/lookup", params={"account_number": "0123456789"})
        assert res.status_code == 200
        data = res.json()
        assert data["sepay_bank_account_id"] == "42"
        assert data["account_number_masked"].endswith("6789")

    async def test_unknown_number_returns_null_not_a_list(self, client, monkeypatch):
        _mock_sepay_accounts(monkeypatch)
        res = await client.get("/api/v1/bank-accounts/sepay/lookup", params={"account_number": "9999999999"})
        assert res.status_code == 200
        assert res.json() is None

    async def test_already_linked_by_anyone_returns_null(self, client_with_db, monkeypatch):
        ac, session_factory = client_with_db
        _mock_sepay_accounts(monkeypatch)
        async with session_factory() as session:
            session.add(
                BankAccount(
                    user_id=1,
                    provider=BankProvider.sepay,
                    bank_name="TPBank",
                    account_number_masked=mask_account_number("0123456789"),
                    account_number_hash=hash_account_number("0123456789"),
                    sepay_bank_account_id="42",
                )
            )
            await session.commit()

        res = await ac.get("/api/v1/bank-accounts/sepay/lookup", params={"account_number": "0123456789"})
        assert res.status_code == 200
        assert res.json() is None

    async def test_blank_number_returns_400(self, client):
        res = await client.get("/api/v1/bank-accounts/sepay/lookup", params={"account_number": "  "})
        assert res.status_code == 400


class TestLinkBankAccount:
    async def test_link_creates_bank_account(self, client, monkeypatch):
        _mock_sepay_accounts(monkeypatch)
        res = await client.post("/api/v1/bank-accounts/link", json={"sepay_bank_account_id": "42"})
        assert res.status_code == 201
        body = res.json()
        assert body["bank_name"] == "Ngân hàng TMCP Tiên Phong"
        assert body["current_balance"] == 1_950_000
        assert body["balance_source"] == "real"

    async def test_link_unknown_sepay_id_returns_404(self, client, monkeypatch):
        _mock_sepay_accounts(monkeypatch)
        res = await client.post("/api/v1/bank-accounts/link", json={"sepay_bank_account_id": "does-not-exist"})
        assert res.status_code == 404

    async def test_link_already_linked_account_returns_409(self, client_with_db, monkeypatch):
        ac, _ = client_with_db
        _mock_sepay_accounts(monkeypatch)
        first = await ac.post("/api/v1/bank-accounts/link", json={"sepay_bank_account_id": "42"})
        assert first.status_code == 201

        second = await ac.post("/api/v1/bank-accounts/link", json={"sepay_bank_account_id": "42"})
        assert second.status_code == 409


class TestUnlinkBankAccount:
    async def test_unlink_removes_account(self, client_with_db, monkeypatch):
        ac, _ = client_with_db
        _mock_sepay_accounts(monkeypatch)
        linked = await ac.post("/api/v1/bank-accounts/link", json={"sepay_bank_account_id": "42"})
        bank_account_id = linked.json()["id"]

        res = await ac.delete(f"/api/v1/bank-accounts/{bank_account_id}")
        assert res.status_code == 204

        listing = await ac.get("/api/v1/bank-accounts")
        assert listing.json() == []

    async def test_unlink_other_users_account_returns_404(self, client):
        res = await client.delete("/api/v1/bank-accounts/999")
        assert res.status_code == 404
