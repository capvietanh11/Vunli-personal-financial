# Indicative USD price per 1M tokens (input, output) per model — update if the
# provider's published pricing changes. A model not listed here returns an unknown
# cost (None) rather than guessing, consistent with the app's zero-hallucination
# principle: an admin should never see a $ figure that wasn't actually computed.
PRICING_USD_PER_1M_TOKENS: dict[str, tuple[float, float]] = {
    "gemini-3.1-flash-lite": (0.0375, 0.15),
    "gemini-2.0-flash": (0.10, 0.40),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
}


# OpenAI bills cached-prefix input tokens (usage_metadata.input_token_details.cache_read)
# at half the normal input rate — https://developers.openai.com/api/docs/guides/prompt-caching.
# Applied uniformly: a model/call that never reports cache_read just gets 0 here, which
# is a no-op on the formula below (falls back to the pre-cache calculation).
CACHE_DISCOUNT = 0.5


def compute_cost_usd(
    model: str,
    prompt_tokens: int | None,
    completion_tokens: int | None,
    cached_tokens: int | None = None,
) -> float | None:
    """USD cost for one turn, or None if the model's price isn't known or token counts
    weren't reported by the provider — never estimated from the total alone.
    cached_tokens is the portion of prompt_tokens served from the provider's automatic
    prompt cache (usage_metadata.input_token_details.cache_read) — billed at half price."""
    pricing = PRICING_USD_PER_1M_TOKENS.get(model)
    if pricing is None or prompt_tokens is None or completion_tokens is None:
        return None
    input_price_per_1m, output_price_per_1m = pricing
    cached = min(cached_tokens or 0, prompt_tokens)
    uncached = prompt_tokens - cached
    cost = (
        (uncached / 1_000_000) * input_price_per_1m
        + (cached / 1_000_000) * input_price_per_1m * CACHE_DISCOUNT
        + (completion_tokens / 1_000_000) * output_price_per_1m
    )
    return round(cost, 6)
