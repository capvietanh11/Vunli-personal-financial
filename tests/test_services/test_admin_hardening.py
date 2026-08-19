import pytest

from src.config import get_settings, validate_production_settings
from src.services.rate_limit import RequestRateLimiter


@pytest.mark.asyncio
async def test_rate_limiter_returns_retry_after_at_limit():
    limiter = RequestRateLimiter()
    assert await limiter.check("auth:203.0.113.1", 2) is None
    assert await limiter.check("auth:203.0.113.1", 2) is None
    assert await limiter.check("auth:203.0.113.1", 2) >= 1
    assert await limiter.check("auth:203.0.113.2", 2) is None


def test_production_settings_reject_development_secrets():
    unsafe = get_settings().model_copy(update={
        "app_env": "production",
        "secret_key": "dev-insecure-secret-change-in-production",
        "sepay_account_hash_secret": "dev-insecure-change-in-production",
        "otp_debug": True,
        "cors_origins": "http://localhost:3000",
        "agent_version": "local",
    })
    with pytest.raises(RuntimeError, match="Unsafe production configuration"):
        validate_production_settings(unsafe)
