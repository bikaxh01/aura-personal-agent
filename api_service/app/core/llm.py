from openai import AsyncOpenAI

from app.core.config import Settings, get_settings


def create_llm_client(settings: Settings | None = None) -> AsyncOpenAI:
    """Create an OpenAI-compatible async client from application settings."""
    app_settings = settings or get_settings()
    if app_settings.llm_api_key is None:
        raise ValueError("LLM_API_KEY is not configured")

    return AsyncOpenAI(
        api_key=app_settings.llm_api_key.get_secret_value(),
        base_url=app_settings.llm_base_url,
    )
