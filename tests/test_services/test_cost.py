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
