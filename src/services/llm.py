from langchain_core.language_models import BaseChatModel

from src.config import get_settings


def llm_api_key_configured() -> bool:
    """Whether the selected chat provider has a configured API key."""
    settings = get_settings()
    if settings.llm_provider == "google":
        return bool(settings.google_api_key)
    if settings.llm_provider == "openai_compatible":
        return bool(settings.openai_compatible_api_key and settings.openai_compatible_base_url)
    return bool(settings.openai_api_key)


def resolved_llm_model_name() -> str:
    """Return the model identifier sent to the selected chat provider."""
    settings = get_settings()
    if settings.llm_provider == "openai_compatible" and settings.openai_compatible_model:
        return settings.openai_compatible_model
    return settings.model_name


def get_llm(model: str | None = None) -> BaseChatModel:
    """model overrides the resolved chat model for this one client — e.g. web_research
    uses settings.web_research_model (a cheaper/faster model) for search-result
    synthesis, decoupled from whatever model the main chat agent uses. Same provider
    (llm_provider) and credentials either way; only the model id changes."""
    settings = get_settings()
    resolved_model = model or resolved_llm_model_name()

    if settings.llm_provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=resolved_model,
            google_api_key=settings.google_api_key,
            temperature=settings.llm_temperature,
        )

    from langchain_openai import ChatOpenAI

    if settings.llm_provider == "openai_compatible":
        return ChatOpenAI(
            model=resolved_model,
            api_key=settings.openai_compatible_api_key,
            base_url=settings.openai_compatible_base_url,
            temperature=settings.llm_temperature,
        )

    return ChatOpenAI(
        model=resolved_model,
        api_key=settings.openai_api_key,
        temperature=settings.llm_temperature,
    )
