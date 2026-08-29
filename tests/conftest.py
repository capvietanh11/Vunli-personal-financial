from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from src.config import get_settings
from src.db import models  # noqa: F401  (registers all model classes on Base.metadata)
from src.db.base import Base, get_db
from src.db.models import Category, Role, Subscription, SubscriptionTier, TxType, User
from src.main import app
from src.services.auth import get_current_user


@pytest.fixture(autouse=True)
def isolate_test_delivery_settings(monkeypatch):
    """Never let tests send real email based on a developer's local .env."""
    settings = get_settings()
    monkeypatch.setattr(settings, "app_env", "test")
    monkeypatch.setattr(settings, "otp_debug", True)


@pytest.fixture(autouse=True)
def stub_llm_live_health_check(monkeypatch):
    """check_llm_status() now makes a real network call to the provider when a key is
    configured (src/services/health.py) — without this, any test that hits /health or
    /admin/stats with a real OPENAI_API_KEY in the developer's local .env would make a
    genuine, slow (multi-second) network call on every run. Tests that want to exercise
    the real live-check logic (success/failure/caching) monkeypatch this function
    themselves — see tests/test_services/test_health.py."""
    from src.services import health as health_module

    async def _fake_online() -> str:
        return "online"

    monkeypatch.setattr(health_module, "_live_check_openai_family", _fake_online)


@pytest.fixture(autouse=True)
def reset_circuit_breaker_state():
    """Module-level state (src/services/circuit_breaker.py) gates every POST /chat
    call — reset around every test so one test's recorded failures can't leak into
    (and short-circuit) an unrelated later test."""
    from src.services import circuit_breaker

    circuit_breaker.reset()
    yield
    circuit_breaker.reset()


def make_test_session_factory():
    """A fresh in-memory SQLite DB with all tables created. StaticPool keeps a single
    connection alive so every session sees the same in-memory database."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    return engine, async_sessionmaker(engine, expire_on_commit=False)


@pytest_asyncio.fixture
async def client():
    """Async HTTP client for testing API endpoints, backed by an isolated in-memory DB
    seeded with one demo user (id=1, matches DEMO_USER_EMAIL) and one category (id=1).
    Requests are pre-authenticated as that demo user (get_current_user is overridden) —
    real cookie/JWT login flow is exercised separately in test_auth.py."""
    test_engine, test_session_local = make_test_session_factory()

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        demo_user = User(full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user)
        session.add(demo_user)
        session.add(Category(name="Ăn uống", icon="🍜", color="#f59e0b", type=TxType.chi, is_default=True))
        # Pro so every existing test's demo user has every gated feature unlocked by
        # default (OCR/TTS/unlimited chat) — same rationale as the real demo account
        # in demo_data.py. Tests exercising quota/tier-gating explicitly seed their own
        # lower-tier user instead of relying on this fixture's default.
        session.add(Subscription(user=demo_user, tier=SubscriptionTier.pro))
        await session.commit()

    async def override_get_db():
        async with test_session_local() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: demo_user

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
    await test_engine.dispose()


@pytest_asyncio.fixture
async def client_with_db():
    """Like `client`, but also yields the session factory directly — for tests that need
    to seed rows (e.g. a pending HITL proposal) the HTTP API has no create-endpoint for."""
    test_engine, test_session_local = make_test_session_factory()

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        demo_user = User(full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user)
        session.add(demo_user)
        session.add(Category(name="Ăn uống", icon="🍜", color="#f59e0b", type=TxType.chi, is_default=True))
        # Pro so every existing test's demo user has every gated feature unlocked by
        # default (OCR/TTS/unlimited chat) — same rationale as the real demo account
        # in demo_data.py. Tests exercising quota/tier-gating explicitly seed their own
        # lower-tier user instead of relying on this fixture's default.
        session.add(Subscription(user=demo_user, tier=SubscriptionTier.pro))
        await session.commit()

    async def override_get_db():
        async with test_session_local() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: demo_user

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac, test_session_local

    app.dependency_overrides.clear()
    await test_engine.dispose()


@pytest_asyncio.fixture
async def admin_client_with_db():
    """Like `client_with_db`, but authenticated as an admin — for /admin/* routes,
    which require Role.admin via require_admin. Also seeds the regular demo user
    (email user@finmate.vn) so admin tests have a non-admin account to act on."""
    test_engine, test_session_local = make_test_session_factory()

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_local() as session:
        session.add(User(full_name="Demo", email="user@finmate.vn", password_hash="x", role=Role.user))
        admin_user = User(full_name="Admin", email="admin@finmate.vn", password_hash="x", role=Role.admin)
        session.add(admin_user)
        session.add(Category(name="Ăn uống", icon="🍜", color="#f59e0b", type=TxType.chi, is_default=True))
        await session.commit()

    async def override_get_db():
        async with test_session_local() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: admin_user

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac, test_session_local

    app.dependency_overrides.clear()
    await test_engine.dispose()


@pytest_asyncio.fixture
async def auth_client():
    """Async HTTP client with ONLY get_db overridden — get_current_user is left real,
    so register/login/logout/me exercise the actual bcrypt + JWT cookie flow. No user
    is pre-seeded; tests create accounts via POST /auth/register or seed directly."""
    test_engine, test_session_local = make_test_session_factory()

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async def override_get_db():
        async with test_session_local() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac, test_session_local

    app.dependency_overrides.clear()
    await test_engine.dispose()


@pytest.fixture
def mock_llm():
    """Mock LLM to avoid calling OpenAI during tests.

    Usage in test:
        def test_something(mock_llm):
            # LLM calls will return mock response instead of hitting OpenAI
            ...
    """
    mock = AsyncMock()
    mock.ainvoke.return_value = AsyncMock(content="Mocked LLM response")
    return mock
