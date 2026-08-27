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


def test_compute_cost_usd_cached_tokens_billed_at_half_price():
    # 1,000,000 prompt tokens, all cache_read, at gpt-4o-mini (0.15, 0.60) USD/1M —
    # cached portion billed at 50% per OpenAI's prompt-caching discount.
    cost = compute_cost_usd("gpt-4o-mini", 1_000_000, 0, cached_tokens=1_000_000)
    assert cost == 0.075


def test_compute_cost_usd_no_cached_tokens_matches_uncached_baseline():
    assert compute_cost_usd("gpt-4o-mini", 1000, 200, cached_tokens=0) == compute_cost_usd(
        "gpt-4o-mini", 1000, 200
    )


def test_compute_cost_usd_cached_tokens_never_exceeds_prompt_tokens():
    # A caller-side bug reporting more cache_read than prompt_tokens must not produce
    # a negative "uncached" count — clamp instead of trusting the input blindly.
    cost = compute_cost_usd("gpt-4o-mini", 100, 0, cached_tokens=1_000_000)
    assert cost == compute_cost_usd("gpt-4o-mini", 100, 0, cached_tokens=100)
