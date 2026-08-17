"""Manual counterpart to the SePay webhook: lets a user pick which bank account
(already added to the app's single SePay merchant account — see
src/services/sepay_client.py) is theirs. This is the real, non-mocked linking
flow — it calls SePay's own GET /v2/bank-accounts, it doesn't fabricate accounts."""

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import get_db
from src.db.models import BankAccount, BankConnectionStatus, BankProvider, User
from src.models.schemas import BankAccountLinkRequest, BankAccountOut, SepayAvailableAccountOut
from src.services.auth import get_current_user
from src.services.bank_sync import hash_account_number, mask_account_number
from src.services.sepay_client import SepayApiError, list_sepay_bank_accounts

router = APIRouter()


@router.get("/bank-accounts", response_model=list[BankAccountOut])
async def list_bank_accounts(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (
        await db.scalars(
            select(BankAccount).where(
                BankAccount.user_id == user.id, BankAccount.connection_status == BankConnectionStatus.connected
            )
        )
    ).all()
    return rows


@router.get("/bank-accounts/sepay/available", response_model=list[SepayAvailableAccountOut])
async def list_available_sepay_accounts(
    db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
):
    """Bank accounts present in the app's SePay merchant account that aren't
    claimed by another FinMate user. A bank account, once linked, stays
    permanently claimed by that user (see BankAccount.sepay_bank_account_id's
    global unique constraint) — unlinking only disconnects it (see
    unlink_bank_account below), it never frees the account for anyone else to
    claim. The one exception is the original owner themselves: their own
    disconnected accounts reappear here so they can relink (reconnect) them."""
    try:
        raw_accounts = await list_sepay_bank_accounts()
    except SepayApiError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e

    claimed_by_others = set(
        (
            await db.scalars(
                select(BankAccount.sepay_bank_account_id).where(
                    BankAccount.user_id != user.id
                )
            )
        ).all()
    )
    claimed_and_connected_by_self = set(
        (
            await db.scalars(
                select(BankAccount.sepay_bank_account_id).where(
                    BankAccount.user_id == user.id,
                    BankAccount.connection_status == BankConnectionStatus.connected,
                )
            )
        ).all()
    )
    unavailable = claimed_by_others | claimed_and_connected_by_self
    available = []
    for acc in raw_accounts:
        sepay_id = str(acc.get("id"))
        if sepay_id in unavailable:
            continue
        account_number = str(acc.get("account_number") or "")
        available.append(
            SepayAvailableAccountOut(
                sepay_bank_account_id=sepay_id,
                bank_name=acc.get("bank_full_name") or acc.get("bank_short_name") or "Ngân hàng",
                account_number_masked=mask_account_number(account_number) if account_number else "",
                account_holder_name=acc.get("account_holder_name"),
            )
        )
    return available


@router.post("/bank-accounts/link", response_model=BankAccountOut)
async def link_bank_account(
    payload: BankAccountLinkRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    existing = await db.scalar(
        select(BankAccount).where(BankAccount.sepay_bank_account_id == payload.sepay_bank_account_id)
    )
    # A previously-claimed account never becomes claimable by anyone else, even
    # after the original owner disconnects it — see list_available_sepay_accounts.
    if existing is not None and existing.user_id != user.id:
        raise HTTPException(status_code=409, detail="Tài khoản này đã được liên kết với người dùng khác")
    if existing is not None and existing.connection_status == BankConnectionStatus.connected:
        raise HTTPException(status_code=409, detail="Tài khoản này đã được liên kết")

    try:
        raw_accounts = await list_sepay_bank_accounts()
    except SepayApiError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e

    match = next((acc for acc in raw_accounts if str(acc.get("id")) == payload.sepay_bank_account_id), None)
    if match is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản này trong SePay")

    account_number = str(match.get("account_number") or "")
    if not account_number:
        raise HTTPException(status_code=502, detail="SePay không trả về số tài khoản cho mục này")

    accumulated = match.get("accumulated")
    has_real_balance = isinstance(accumulated, (int, float)) and accumulated != 0

    if existing is not None:
        # Reconnecting the same user's previously-disconnected account — reuse the
        # row (the sepay_bank_account_id unique constraint forbids a second one).
        existing.bank_name = match.get("bank_full_name") or match.get("bank_short_name") or "Ngân hàng"
        existing.account_number_masked = mask_account_number(account_number)
        existing.account_number_hash = hash_account_number(account_number)
        existing.current_balance = int(accumulated) if has_real_balance else None
        existing.balance_source = "real" if has_real_balance else None
        existing.connection_status = BankConnectionStatus.connected
        await db.commit()
        await db.refresh(existing)
        response.status_code = 200
        return existing

    bank_account = BankAccount(
        user_id=user.id,
        provider=BankProvider.sepay,
        bank_name=match.get("bank_full_name") or match.get("bank_short_name") or "Ngân hàng",
        account_number_masked=mask_account_number(account_number),
        account_number_hash=hash_account_number(account_number),
        sepay_bank_account_id=payload.sepay_bank_account_id,
        current_balance=int(accumulated) if has_real_balance else None,
        balance_source="real" if has_real_balance else None,
    )
    db.add(bank_account)
    await db.commit()
    await db.refresh(bank_account)
    response.status_code = 201
    return bank_account


@router.delete("/bank-accounts/{bank_account_id}", status_code=204)
async def unlink_bank_account(
    bank_account_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
):
    bank_account = await db.get(BankAccount, bank_account_id)
    if bank_account is None or bank_account.user_id != user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản")
    # Soft-release, not delete: the sepay_bank_account_id unique constraint means a
    # hard delete would free this real bank account for any other user to claim
    # (see list_available_sepay_accounts) while the underlying SePay connection is
    # still live — a full account takeover, not just a UI toggle.
    bank_account.connection_status = BankConnectionStatus.disconnected
    await db.commit()
