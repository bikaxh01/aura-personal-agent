import pytest

from app.core.config import Settings
from app.core.llm import create_llm_client


async def test_create_llm_client_uses_llm_settings() -> None:
    settings = Settings(
        _env_file=None,
        llm_base_url="https://llm.example.com/v1/",
        llm_api_key="sk-test-key",
    )

    client = create_llm_client(settings)
    try:
        assert client.api_key == "sk-test-key"
        assert str(client.base_url) == "https://llm.example.com/v1/"
    finally:
        await client.close()


async def test_create_llm_client_requires_api_key() -> None:
    settings = Settings(_env_file=None, llm_api_key=None)

    with pytest.raises(ValueError, match="LLM_API_KEY"):
        create_llm_client(settings)
