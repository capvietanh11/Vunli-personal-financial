import pytest
from sqlalchemy import select

from src.db.models import AccountStatus, AuthProvider, Role, User
from src.services.auth import hash_password


async def _register(client, session_factory, full_name: str, email: str, password: str):
    """Stand-in for the old direct POST /auth/register endpoint (removed — it let anyone
    create an account with an unverified email, bypassing the email-OTP flow entirely;
    see test_email_registration_requires_otp_before_creating_user for the real path).
    Creates the user directly and logs in, reaching the same authenticated-session state
    the old endpoint left behind, for tests that only need a logged-in user as setup."""
    async with session_factory() as session:
        session.add(User(full_name=full_name, email=email, password_hash=hash_password(password), role=Role.user))
        await session.commit()
    return await client.post("/api/v1/auth/login", json={"email": email, "password": password})


@pytest.mark.asyncio
async def test_login_success_and_wrong_password(auth_client):
    client, session_factory = auth_client
    async with session_factory() as session:
        session.add(User(full_name="Demo", email="user@finmate.vn", password_hash=hash_password("user123"), role=Role.user))
        await session.commit()

    r = await client.post("/api/v1/auth/login", json={"email": "user@finmate.vn", "password": "wrong"})
    assert r.status_code == 401

    r = await client.post("/api/v1/auth/login", json={"email": "user@finmate.vn", "password": "user123"})
    assert r.status_code == 200
    assert r.json()["email"] == "user@finmate.vn"


@pytest.mark.asyncio
async def test_login_hashes_even_when_email_does_not_exist(auth_client, monkeypatch):
    """Timing-attack guard: a nonexistent email must not short-circuit before bcrypt
    runs, or response time leaks which emails have accounts (see _DUMMY_PASSWORD_HASH
    in src/services/auth.py)."""
    import src.api.auth as auth_module

    calls = []
    original = auth_module.verify_password

    def spy(password, password_hash):
        calls.append(password_hash)
        return original(password, password_hash)

    monkeypatch.setattr(auth_module, "verify_password", spy)

    client, _ = auth_client
    r = await client.post("/api/v1/auth/login", json={"email": "nobody@nowhere.test", "password": "whatever123"})
    assert r.status_code == 401
    assert len(calls) == 1
    assert calls[0] == auth_module._DUMMY_PASSWORD_HASH


@pytest.mark.asyncio
async def test_login_locks_out_after_threshold_wrong_passwords(auth_client, monkeypatch):
    from src.config import get_settings

    monkeypatch.setattr(get_settings(), "login_lockout_threshold", 3)
    client, session_factory = auth_client
    async with session_factory() as session:
        session.add(User(full_name="Demo", email="lockout@finmate.vn", password_hash=hash_password("realpass123"), role=Role.user))
        await session.commit()

    for _ in range(3):
        r = await client.post("/api/v1/auth/login", json={"email": "lockout@finmate.vn", "password": "wrong"})
        assert r.status_code == 401

    # 4th attempt is refused outright — even with the CORRECT password.
    r = await client.post("/api/v1/auth/login", json={"email": "lockout@finmate.vn", "password": "realpass123"})
    assert r.status_code == 429
    assert "Quên mật khẩu" in r.json()["detail"]


@pytest.mark.asyncio
async def test_successful_login_resets_failed_attempts(auth_client, monkeypatch):
    from src.config import get_settings

    monkeypatch.setattr(get_settings(), "login_lockout_threshold", 3)
    client, session_factory = auth_client
    async with session_factory() as session:
        session.add(User(full_name="Demo", email="reset@finmate.vn", password_hash=hash_password("realpass123"), role=Role.user))
        await session.commit()

    await client.post("/api/v1/auth/login", json={"email": "reset@finmate.vn", "password": "wrong"})
    await client.post("/api/v1/auth/login", json={"email": "reset@finmate.vn", "password": "wrong"})
    r = await client.post("/api/v1/auth/login", json={"email": "reset@finmate.vn", "password": "realpass123"})
    assert r.status_code == 200  # 2 wrong (below threshold 3) then correct — still lets them in

    # Counter reset by the successful login — 2 more wrong attempts still shouldn't lock.
    await client.post("/api/v1/auth/logout")
    await client.post("/api/v1/auth/login", json={"email": "reset@finmate.vn", "password": "wrong"})
    r = await client.post("/api/v1/auth/login", json={"email": "reset@finmate.vn", "password": "wrong"})
    assert r.status_code == 401  # still just "wrong password", not locked out yet


@pytest.mark.asyncio
async def test_password_reset_clears_lockout(auth_client, monkeypatch):
    from src.config import get_settings

    monkeypatch.setattr(get_settings(), "login_lockout_threshold", 2)
    client, session_factory = auth_client
    async with session_factory() as session:
        session.add(User(full_name="Demo", email="unlock@finmate.vn", password_hash=hash_password("oldpass123"), role=Role.user))
        await session.commit()

    await client.post("/api/v1/auth/login", json={"email": "unlock@finmate.vn", "password": "wrong"})
    await client.post("/api/v1/auth/login", json={"email": "unlock@finmate.vn", "password": "wrong"})
    locked = await client.post("/api/v1/auth/login", json={"email": "unlock@finmate.vn", "password": "oldpass123"})
    assert locked.status_code == 429

    challenge = (
        await client.post("/api/v1/auth/forgot-password/request-otp", json={"identifier": "unlock@finmate.vn"})
    ).json()
    reset = await client.post(
        "/api/v1/auth/forgot-password/reset",
        json={"challenge_id": challenge["challenge_id"], "code": challenge["debug_otp"], "new_password": "newpass123"},
    )
    assert reset.status_code == 204

    r = await client.post("/api/v1/auth/login", json={"email": "unlock@finmate.vn", "password": "newpass123"})
    assert r.status_code == 200  # no longer locked out


@pytest.mark.asyncio
async def test_password_login_guides_google_account_to_google_button(auth_client):
    client, session_factory = auth_client
    async with session_factory() as session:
        session.add(User(
            full_name="Google User",
            email="google-login@example.com",
            password_hash=None,
            auth_provider=AuthProvider.google,
            provider_user_id="google-login-sub",
            email_verified=True,
            role=Role.user,
        ))
        await session.commit()

    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "google-login@example.com", "password": "any-password"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == (
        'Tài khoản này được đăng ký bằng Google. '
        'Vui lòng sử dụng nút “Đăng nhập bằng Google”.'
    )


@pytest.mark.asyncio
async def test_google_login_finds_or_creates_without_duplicates(auth_client, monkeypatch):
    client, session_factory = auth_client
    async with session_factory() as session:
        session.add(User(
            full_name="Google User", email="google@example.com", password_hash=None,
            auth_provider=AuthProvider.google, provider_user_id="google-sub-123",
            email_verified=True, role=Role.user,
        ))
        session.add(User(
            full_name="Password User", email="password@example.com",
            password_hash=hash_password("secret123"), auth_provider=AuthProvider.password, role=Role.user,
        ))
        await session.commit()

    identities = {
        "valid-google-credential": {
            "email": "google@example.com", "sub": "google-sub-123", "email_verified": True,
            "name": "Updated Google Name", "picture": "https://example.com/google-avatar.png",
        },
        "unknown-google-credential": {
            "email": "unknown@example.com", "sub": "unknown-sub", "email_verified": True,
            "name": "New Google User", "picture": "https://example.com/new-avatar.png",
        },
        "password-email-credential": {"email": "password@example.com", "sub": "other-google-sub", "email_verified": True},
    }
    monkeypatch.setattr("src.api.auth._verify_google_credential", lambda credential: identities[credential])

    logged_in = await client.post(
        "/api/v1/auth/google/login", json={"credential": "valid-google-credential"}
    )
    assert logged_in.status_code == 200
    assert logged_in.json()["email"] == "google@example.com"
    assert logged_in.json()["avatar_url"] == "https://example.com/google-avatar.png"
    assert "access_token" in client.cookies

    await client.post("/api/v1/auth/logout")
    created = await client.post(
        "/api/v1/auth/google/login", json={"credential": "unknown-google-credential"}
    )
    assert created.status_code == 200
    assert created.json()["full_name"] == "New Google User"
    assert created.json()["email"] == "unknown@example.com"
    assert created.json()["avatar_url"] == "https://example.com/new-avatar.png"
    assert created.json()["auth_provider"] == "google"
    assert created.json()["role"] == "user"

    repeated = await client.post(
        "/api/v1/auth/google/login", json={"credential": "unknown-google-credential"}
    )
    assert repeated.status_code == 200
    assert repeated.json()["id"] == created.json()["id"]
    async with session_factory() as session:
        users = (await session.scalars(select(User).where(User.email == "unknown@example.com"))).all()
        assert len(users) == 1
        assert users[0].provider_user_id == "unknown-sub"

    password_account = await client.post(
        "/api/v1/auth/google/login", json={"credential": "password-email-credential"}
    )
    assert password_account.status_code == 409
    assert "phương thức khác" in password_account.json()["detail"]


@pytest.mark.asyncio
async def test_google_login_links_legacy_google_account_by_verified_email(auth_client, monkeypatch):
    client, session_factory = auth_client
    async with session_factory() as session:
        session.add(User(
            full_name="Legacy Google", email="legacy-google@example.com", password_hash=None,
            auth_provider=AuthProvider.google, provider_user_id=None,
            email_verified=True, role=Role.user,
        ))
        await session.commit()

    monkeypatch.setattr(
        "src.api.auth._verify_google_credential",
        lambda _credential: {
            "email": "legacy-google@example.com",
            "sub": "legacy-google-sub",
            "email_verified": True,
            "name": "Legacy Google",
            "picture": "https://example.com/legacy.png",
        },
    )

    response = await client.post(
        "/api/v1/auth/google/login", json={"credential": "legacy-google-credential"}
    )
    assert response.status_code == 200
    assert response.json()["avatar_url"] == "https://example.com/legacy.png"
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.email == "legacy-google@example.com"))
        assert user is not None
        assert user.provider_user_id == "legacy-google-sub"


@pytest.mark.asyncio
async def test_locked_account_cannot_login(auth_client):
    client, session_factory = auth_client
    async with session_factory() as session:
        session.add(User(
            full_name="Locked", email="locked@example.com", password_hash=hash_password("pw123456"),
            role=Role.user, status=AccountStatus.locked,
        ))
        await session.commit()

    r = await client.post("/api/v1/auth/login", json={"email": "locked@example.com", "password": "pw123456"})
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_logout_clears_session(auth_client):
    client, session_factory = auth_client
    await _register(client, session_factory, "A", "a@example.com", "secret123")
    assert (await client.get("/api/v1/auth/me")).status_code == 200

    r = await client.post("/api/v1/auth/logout")
    assert r.status_code == 204

    r = await client.get("/api/v1/auth/me")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_protected_endpoint_requires_auth(auth_client):
    client, session_factory = auth_client
    r = await client.get("/api/v1/transactions")
    assert r.status_code == 401

    await _register(client, session_factory, "A", "a@example.com", "secret123")
    r = await client.get("/api/v1/transactions")
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_update_profile(auth_client):
    client, session_factory = auth_client
    await _register(client, session_factory, "A", "a@example.com", "secret123")

    r = await client.patch("/api/v1/auth/me", json={"full_name": "A Updated"})
    assert r.status_code == 200
    assert r.json()["full_name"] == "A Updated"
    assert r.json()["phone"] is None
    assert r.json()["email"] == "a@example.com"  # unset field left alone
    assert r.json()["payday_day_of_month"] is None
    assert r.json()["expected_salary_amount"] is None


@pytest.mark.asyncio
async def test_update_profile_sets_payday_and_salary(auth_client):
    client, session_factory = auth_client
    await _register(client, session_factory, "A", "a@example.com", "secret123")

    r = await client.patch("/api/v1/auth/me", json={"payday_day_of_month": 25, "expected_salary_amount": 15_000_000})
    assert r.status_code == 200
    assert r.json()["payday_day_of_month"] == 25
    assert r.json()["expected_salary_amount"] == 15_000_000

    # Left alone when omitted from a later, unrelated update.
    r = await client.patch("/api/v1/auth/me", json={"full_name": "A Renamed"})
    assert r.json()["payday_day_of_month"] == 25


@pytest.mark.asyncio
async def test_update_profile_rejects_invalid_payday(auth_client):
    client, session_factory = auth_client
    await _register(client, session_factory, "A", "a@example.com", "secret123")

    r = await client.patch("/api/v1/auth/me", json={"payday_day_of_month": 32})
    assert r.status_code == 422

    r = await client.patch("/api/v1/auth/me", json={"payday_day_of_month": 0})
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_update_profile_email_conflict(auth_client):
    client, session_factory = auth_client
    await _register(client, session_factory, "A", "a@example.com", "secret123")
    await client.post("/api/v1/auth/logout")
    await _register(client, session_factory, "B", "b@example.com", "secret123")

    r = await client.patch("/api/v1/auth/me", json={"email": "a@example.com"})
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_change_password_flow(auth_client):
    client, session_factory = auth_client
    await _register(client, session_factory, "A", "a@example.com", "secret123")

    r = await client.post("/api/v1/auth/change-password", json={"current_password": "wrong", "new_password": "newpass123"})
    assert r.status_code == 401

    r = await client.post("/api/v1/auth/change-password", json={"current_password": "secret123", "new_password": "newpass123"})
    assert r.status_code == 204

    await client.post("/api/v1/auth/logout")
    r = await client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "secret123"})
    assert r.status_code == 401  # old password no longer works

    r = await client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "newpass123"})
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_forgot_password_email_otp_resets_password(auth_client):
    client, session_factory = auth_client
    async with session_factory() as session:
        session.add(User(full_name="Email User", email="forgot@example.com", password_hash=hash_password("oldpass123"), role=Role.user))
        await session.commit()

    requested = await client.post(
        "/api/v1/auth/forgot-password/request-otp", json={"identifier": "forgot@example.com"}
    )
    assert requested.status_code == 200
    challenge = requested.json()

    wrong_code = "000000" if challenge["debug_otp"] != "000000" else "111111"
    wrong = await client.post(
        "/api/v1/auth/forgot-password/reset",
        json={"challenge_id": challenge["challenge_id"], "code": wrong_code, "new_password": "newpass123"},
    )
    assert wrong.status_code == 400

    registration_attempt = await client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": challenge["challenge_id"], "code": challenge["debug_otp"]},
    )
    assert registration_attempt.status_code == 400

    reset = await client.post(
        "/api/v1/auth/forgot-password/reset",
        json={"challenge_id": challenge["challenge_id"], "code": challenge["debug_otp"], "new_password": "newpass123"},
    )
    assert reset.status_code == 204

    reused = await client.post(
        "/api/v1/auth/forgot-password/reset",
        json={"challenge_id": challenge["challenge_id"], "code": challenge["debug_otp"], "new_password": "another123"},
    )
    assert reused.status_code == 400
    assert (await client.post("/api/v1/auth/login", json={"email": "forgot@example.com", "password": "oldpass123"})).status_code == 401
    assert (await client.post("/api/v1/auth/login", json={"email": "forgot@example.com", "password": "newpass123"})).status_code == 200


@pytest.mark.asyncio
async def test_forgot_password_rejects_phone_and_unknown_email(auth_client):
    client, _ = auth_client
    missing = await client.post(
        "/api/v1/auth/forgot-password/request-otp", json={"identifier": "missing@example.com"}
    )
    assert missing.status_code == 404

    requested = await client.post(
        "/api/v1/auth/forgot-password/request-otp", json={"identifier": "0901234567"}
    )
    assert requested.status_code == 422


@pytest.mark.asyncio
async def test_google_account_does_not_enter_password_reset_flow(auth_client):
    client, session_factory = auth_client
    async with session_factory() as session:
        session.add(User(
            full_name="Google User", email="google-reset@example.com", password_hash=None,
            auth_provider=AuthProvider.google, provider_user_id="google-reset-sub",
            email_verified=True, role=Role.user,
        ))
        await session.commit()

    response = await client.post(
        "/api/v1/auth/forgot-password/request-otp",
        json={"identifier": "google-reset@example.com"},
    )
    assert response.status_code == 400
    assert "Đăng nhập bằng Google" in response.json()["detail"]


@pytest.mark.asyncio
async def test_phone_registration_endpoint_is_not_available(auth_client):
    client, _ = auth_client
    requested = await client.post(
        "/api/v1/auth/phone/request-otp",
        json={"full_name": "Phone User", "phone": "0901234567", "password": "phone123"},
    )
    assert requested.status_code == 404


@pytest.mark.asyncio
async def test_email_registration_requires_otp_before_creating_user(auth_client):
    client, session_factory = auth_client
    requested = await client.post(
        "/api/v1/auth/email/request-otp",
        json={"full_name": "Email User", "email": "new@gmail.com", "password": "secret123"},
    )
    assert requested.status_code == 200
    challenge = requested.json()

    async with session_factory() as session:
        assert await session.scalar(select(User).where(User.email == "new@gmail.com")) is None

    verified = await client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": challenge["challenge_id"], "code": challenge["debug_otp"]},
    )
    assert verified.status_code == 201
    assert verified.json()["email"] == "new@gmail.com"
    assert verified.json()["auth_provider"] == "password"

    await client.post("/api/v1/auth/logout")
    logged_in = await client.post(
        "/api/v1/auth/login", json={"email": "new@gmail.com", "password": "secret123"}
    )
    assert logged_in.status_code == 200
