from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import get_settings
from src.db.base import get_db
from src.db.models import AccountStatus, AuthProvider, OtpChallenge, OtpChannel, Role, User
from src.models.schemas import (
    AuthUserOut,
    ChangePasswordRequest,
    GoogleRegistrationRequest,
    LoginRequest,
    OtpChallengeOut,
    OtpVerifyRequest,
    PhoneOtpRequest,
    RegisterRequest,
    UpdateProfileRequest,
)
from src.services.auth import create_access_token, get_current_user, hash_password, verify_password
from src.services.otp import deliver_otp, generate_otp, hash_otp, mask_destination, normalize_phone, verify_otp

router = APIRouter(prefix="/auth")


def _challenge_response(challenge: OtpChallenge, code: str) -> OtpChallengeOut:
    settings = get_settings()
    return OtpChallengeOut(
        challenge_id=challenge.id,
        destination_hint=mask_destination(challenge.destination),
        expires_in_seconds=settings.otp_expire_minutes * 60,
        debug_otp=code if settings.app_env != "production" and settings.otp_debug else None,
    )


async def _create_challenge(
    db: AsyncSession,
    channel: OtpChannel,
    destination: str,
    pending_name: str,
    provider_user_id: str | None = None,
) -> tuple[OtpChallenge, str]:
    settings = get_settings()
    recent = await db.scalar(
        select(OtpChallenge)
        .where(OtpChallenge.destination == destination, OtpChallenge.consumed_at.is_(None))
        .order_by(OtpChallenge.created_at.desc())
    )
    now = datetime.now(UTC).replace(tzinfo=None)
    if recent and (now - recent.created_at).total_seconds() < settings.otp_resend_seconds:
        raise HTTPException(status_code=429, detail="Vui lòng chờ trước khi yêu cầu mã OTP mới")

    code = generate_otp()
    challenge = OtpChallenge(
        channel=channel,
        destination=destination,
        code_hash=hash_otp(code),
        pending_name=pending_name,
        provider_user_id=provider_user_id,
        expires_at=now + timedelta(minutes=settings.otp_expire_minutes),
    )
    db.add(challenge)
    await db.commit()
    await db.refresh(challenge)
    await deliver_otp(channel.value, destination, code)
    return challenge, code


def _set_session_cookie(response: Response, user_id: int, role: str) -> None:
    settings = get_settings()
    token = create_access_token(user_id, role)
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.app_env == "production",
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )


@router.post("/register", response_model=AuthUserOut, status_code=201)
async def register(payload: RegisterRequest, response: Response, db: AsyncSession = Depends(get_db)):
    existing = await db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Email đã được sử dụng")

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=Role.user,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    _set_session_cookie(response, user.id, user.role.value)
    return user


@router.post("/login", response_model=AuthUserOut)
async def login(payload: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)):
    user = await db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email hoặc mật khẩu không đúng")
    if user.status == AccountStatus.locked:
        raise HTTPException(status_code=403, detail="Tài khoản đã bị khóa")

    _set_session_cookie(response, user.id, user.role.value)
    return user


@router.post("/google/request-otp", response_model=OtpChallengeOut)
async def google_request_otp(payload: GoogleRegistrationRequest, db: AsyncSession = Depends(get_db)):
    settings = get_settings()
    if not settings.google_client_id:
        raise HTTPException(status_code=503, detail="Google OAuth chưa được cấu hình")
    try:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token

        info = id_token.verify_oauth2_token(payload.credential, google_requests.Request(), settings.google_client_id)
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Thông tin đăng nhập Google không hợp lệ") from exc

    email = str(info.get("email", "")).lower().strip()
    subject = str(info.get("sub", ""))
    if not email or not subject or not info.get("email_verified"):
        raise HTTPException(status_code=400, detail="Tài khoản Google chưa xác minh email")
    existing = await db.scalar(select(User).where((User.email == email) | (User.provider_user_id == subject)))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Tài khoản Google này đã được đăng ký")
    challenge, code = await _create_challenge(
        db, OtpChannel.email, email, str(info.get("name") or email.split("@")[0]), subject
    )
    return _challenge_response(challenge, code)


@router.post("/phone/request-otp", response_model=OtpChallengeOut)
async def phone_request_otp(payload: PhoneOtpRequest, db: AsyncSession = Depends(get_db)):
    phone = normalize_phone(payload.phone)
    if await db.scalar(select(User).where(User.phone == phone)) is not None:
        raise HTTPException(status_code=409, detail="Số điện thoại đã được đăng ký")
    challenge, code = await _create_challenge(db, OtpChannel.sms, phone, payload.full_name.strip())
    return _challenge_response(challenge, code)


@router.post("/otp/verify", response_model=AuthUserOut, status_code=201)
async def verify_registration_otp(
    payload: OtpVerifyRequest, response: Response, db: AsyncSession = Depends(get_db)
):
    settings = get_settings()
    challenge = await db.get(OtpChallenge, payload.challenge_id)
    now = datetime.now(UTC).replace(tzinfo=None)
    if challenge is None or challenge.consumed_at is not None:
        raise HTTPException(status_code=400, detail="Yêu cầu OTP không hợp lệ hoặc đã được sử dụng")
    if challenge.expires_at < now:
        raise HTTPException(status_code=400, detail="Mã OTP đã hết hạn")
    if challenge.attempts >= settings.otp_max_attempts:
        raise HTTPException(status_code=429, detail="Bạn đã nhập sai OTP quá số lần cho phép")
    if not verify_otp(payload.code, challenge.code_hash):
        challenge.attempts += 1
        await db.commit()
        raise HTTPException(status_code=400, detail="Mã OTP không đúng")

    if challenge.channel == OtpChannel.email:
        user = User(
            full_name=challenge.pending_name,
            email=challenge.destination,
            password_hash=None,
            auth_provider=AuthProvider.google,
            provider_user_id=challenge.provider_user_id,
            email_verified=True,
            role=Role.user,
        )
    else:
        user = User(
            full_name=challenge.pending_name,
            email=None,
            phone=challenge.destination,
            password_hash=None,
            auth_provider=AuthProvider.phone,
            phone_verified=True,
            role=Role.user,
        )
    challenge.consumed_at = now
    db.add(user)
    await db.commit()
    await db.refresh(user)
    _set_session_cookie(response, user.id, user.role.value)
    return user


@router.post("/logout", status_code=204)
async def logout(response: Response):
    settings = get_settings()
    response.delete_cookie(key=settings.auth_cookie_name, path="/")


@router.get("/me", response_model=AuthUserOut)
async def me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=AuthUserOut)
async def update_profile(
    payload: UpdateProfileRequest, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
):
    if payload.email is not None and payload.email != user.email:
        existing = await db.scalar(select(User).where(User.email == payload.email))
        if existing is not None:
            raise HTTPException(status_code=409, detail="Email đã được sử dụng")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    await db.commit()
    await db.refresh(user)
    return user


@router.post("/change-password", status_code=204)
async def change_password(
    payload: ChangePasswordRequest, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=401, detail="Mật khẩu hiện tại không đúng")
    user.password_hash = hash_password(payload.new_password)
    await db.commit()
