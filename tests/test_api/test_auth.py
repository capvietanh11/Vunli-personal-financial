import pytest

from src.db.models import AccountStatus, Role, User
from src.services.auth import hash_password


@pytest.mark.asyncio
async def test_register_sets_cookie_and_creates_user(auth_client):
    client, _ = auth_client
    r = await client.post(
        "/api/v1/auth/register",
        json={"full_name": "Test User", "email": "new@example.com", "password": "secret123"},
    )
    assert r.status_code == 201
    assert r.json()["email"] == "new@example.com"
    assert r.json()["role"] == "user"
    assert "access_token" in client.cookies

    # cookie carries the session — /me should now resolve without re-login
    r = await client.get("/api/v1/auth/me")
    assert r.status_code == 200
    assert r.json()["email"] == "new@example.com"


@pytest.mark.asyncio
async def test_register_duplicate_email_conflicts(auth_client):
    client, _ = auth_client
    await client.post("/api/v1/auth/register", json={"full_name": "A", "email": "dup@example.com", "password": "secret123"})
    r = await client.post("/api/v1/auth/register", json={"full_name": "B", "email": "dup@example.com", "password": "secret123"})
    assert r.status_code == 409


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
    client, _ = auth_client
    await client.post("/api/v1/auth/register", json={"full_name": "A", "email": "a@example.com", "password": "secret123"})
    assert (await client.get("/api/v1/auth/me")).status_code == 200

    r = await client.post("/api/v1/auth/logout")
    assert r.status_code == 204

    r = await client.get("/api/v1/auth/me")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_protected_endpoint_requires_auth(auth_client):
    client, _ = auth_client
    r = await client.get("/api/v1/transactions")
    assert r.status_code == 401

    await client.post("/api/v1/auth/register", json={"full_name": "A", "email": "a@example.com", "password": "secret123"})
    r = await client.get("/api/v1/transactions")
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_update_profile(auth_client):
    client, _ = auth_client
    await client.post("/api/v1/auth/register", json={"full_name": "A", "email": "a@example.com", "password": "secret123"})

    r = await client.patch("/api/v1/auth/me", json={"full_name": "A Updated", "phone": "0901234567"})
    assert r.status_code == 200
    assert r.json()["full_name"] == "A Updated"
    assert r.json()["phone"] == "0901234567"
    assert r.json()["email"] == "a@example.com"  # unset field left alone


@pytest.mark.asyncio
async def test_update_profile_email_conflict(auth_client):
    client, _ = auth_client
    await client.post("/api/v1/auth/register", json={"full_name": "A", "email": "a@example.com", "password": "secret123"})
    await client.post("/api/v1/auth/logout")
    await client.post("/api/v1/auth/register", json={"full_name": "B", "email": "b@example.com", "password": "secret123"})

    r = await client.patch("/api/v1/auth/me", json={"email": "a@example.com"})
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_change_password_flow(auth_client):
    client, _ = auth_client
    await client.post("/api/v1/auth/register", json={"full_name": "A", "email": "a@example.com", "password": "secret123"})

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
async def test_phone_registration_with_otp(auth_client):
    client, _ = auth_client
    requested = await client.post(
        "/api/v1/auth/phone/request-otp",
        json={"full_name": "Phone User", "phone": "0901234567"},
    )
    assert requested.status_code == 200
    challenge = requested.json()
    assert challenge["debug_otp"] is not None
    assert challenge["destination_hint"].startswith("+849")

    verified = await client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": challenge["challenge_id"], "code": challenge["debug_otp"]},
    )
    assert verified.status_code == 201
    assert verified.json()["phone"] == "+84901234567"
    assert verified.json()["email"] is None
    assert verified.json()["auth_provider"] == "phone"
    assert "access_token" in client.cookies
    assert (await client.get("/api/v1/auth/me")).status_code == 200


@pytest.mark.asyncio
async def test_phone_registration_rejects_wrong_and_reused_otp(auth_client):
    client, _ = auth_client
    requested = await client.post(
        "/api/v1/auth/phone/request-otp",
        json={"full_name": "Phone User", "phone": "0912345678"},
    )
    challenge = requested.json()
    wrong_code = "000000" if challenge["debug_otp"] != "000000" else "111111"
    wrong = await client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": challenge["challenge_id"], "code": wrong_code},
    )
    assert wrong.status_code == 400

    valid = await client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": challenge["challenge_id"], "code": challenge["debug_otp"]},
    )
    assert valid.status_code == 201
    reused = await client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": challenge["challenge_id"], "code": challenge["debug_otp"]},
    )
    assert reused.status_code == 400
