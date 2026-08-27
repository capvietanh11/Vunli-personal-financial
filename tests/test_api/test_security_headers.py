import pytest


@pytest.mark.asyncio
async def test_response_includes_baseline_security_headers(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert r.headers.get("x-frame-options") == "DENY"
    assert r.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert "max-age=" in r.headers.get("strict-transport-security", "")
