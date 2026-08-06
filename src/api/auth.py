from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import get_settings
from src.db.base import get_db
from src.db.models import AccountStatus, Role, User
from src.models.schemas import AuthUserOut, ChangePasswordRequest, LoginRequest, RegisterRequest, UpdateProfileRequest
from src.services.auth import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/auth")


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
