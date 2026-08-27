from src.services.cost import compute_cost_usd


def test_compute_cost_usd_known_model():
    # 1,000,000 prompt tokens + 1,000,000 completion tokens at (0.0375, 0.15) USD/1M
    cost = compute_cost_usd("gemini-3.1-flash-lite", 1_000_000, 1_000_000)
    assert cost == 0.1875


def test_compute_cost_usd_unknown_model_returns_none():
    assert compute_cost_usd("some-future-model-nobody-priced-yet", 100, 100) is None


def test_compute_cost_usd_missing_token_counts_returns_none():
    assert compute_cost_usd("gemini-3.1-flash-lite", None, 100) is None
    assert compute_cost_usd("gemini-3.1-flash-lite", 100, None) is None


def test_compute_cost_usd_zero_tokens_is_zero_cost():
    assert compute_cost_usd("gemini-3.1-flash-lite", 0, 0) == 0.0


def test_compute_cost_usd_applies_cached_discount():
    # 900k cached (at 0.075/1M) + 100k uncached (at 0.15/1M) input, no output.
    cost = compute_cost_usd("gpt-4o-mini", 1_000_000, 0, cached_tokens=900_000)
    expected = (900_000 / 1_000_000) * 0.075 + (100_000 / 1_000_000) * 0.15
    assert cost == round(expected, 6)


def test_compute_cost_usd_cached_tokens_ignored_for_model_without_cached_price():
    # gemini-3.1-flash-lite has no known cached price, so cached_tokens is a no-op —
    # cost matches the plain (no-discount) calculation exactly.
    with_cache = compute_cost_usd("gemini-3.1-flash-lite", 1_000_000, 0, cached_tokens=900_000)
    without_cache = compute_cost_usd("gemini-3.1-flash-lite", 1_000_000, 0)
    assert with_cache == without_cache


def test_compute_cost_usd_cached_tokens_clamped_to_prompt_tokens():
    # A cached_tokens value larger than prompt_tokens (shouldn't happen, but must not
    # produce a negative "uncached" count) is clamped rather than trusted blindly.
    cost = compute_cost_usd("gpt-4o-mini", 100, 0, cached_tokens=999_999)
    assert cost == round((100 / 1_000_000) * 0.075, 6)
