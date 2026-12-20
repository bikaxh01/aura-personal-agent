from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.core.config import Settings
from app.core.llm import LLMClient
from app.schemas.llm import LLMOutput, LLMOutputType


async def test_llm_client_initializes_openai_client() -> None:
    settings = Settings(
        _env_file=None,
        llm_base_url="https://llm.example.com/v1/",
        llm_api_key="sk-test-key",
    )

    llm = LLMClient(settings)
    try:
        assert llm.client.api_key == "sk-test-key"
        assert str(llm.client.base_url) == "https://llm.example.com/v1/"
        assert llm.model == LLMClient.MODEL
    finally:
        await llm.close()


async def test_llm_client_requires_api_key() -> None:
    settings = Settings(_env_file=None, llm_api_key=None)

    with pytest.raises(ValueError, match="LLM_API_KEY"):
        LLMClient(settings)


async def test_send_passes_messages_to_chat_completion() -> None:
    settings = Settings(
        _env_file=None,
        llm_base_url="https://llm.example.com/v1/",
        llm_api_key="sk-test-key",
    )
    mock_openai = AsyncMock()
    mock_openai.chat.completions.create.return_value = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content="Hello from the LLM")
            )
        ]
    )

    with patch("app.core.llm.AsyncOpenAI", return_value=mock_openai):
        llm = LLMClient(settings)

    messages = [
        {"role": "system", "content": "You are helpful."},
        {"role": "user", "content": "Hi"},
    ]

    result = await llm.send(messages)

    mock_openai.chat.completions.create.assert_awaited_once_with(
        model=LLMClient.MODEL,
        messages=messages,
    )
    assert result == LLMOutput(
        type=LLMOutputType.MESSAGE,
        content="Hello from the LLM",
    )


async def test_send_returns_error_output_on_exception() -> None:
    settings = Settings(
        _env_file=None,
        llm_base_url="https://llm.example.com/v1/",
        llm_api_key="sk-test-key",
    )
    mock_openai = AsyncMock()
    mock_openai.chat.completions.create.side_effect = RuntimeError("boom")

    with patch("app.core.llm.AsyncOpenAI", return_value=mock_openai):
        llm = LLMClient(settings)

    result = await llm.send([{"role": "user", "content": "Hi"}])

    assert result.type is LLMOutputType.ERROR
    assert result.content is None
    assert result.error == "boom"


async def test_send_returns_error_output_for_empty_content() -> None:
    settings = Settings(
        _env_file=None,
        llm_base_url="https://llm.example.com/v1/",
        llm_api_key="sk-test-key",
    )
    mock_openai = AsyncMock()
    mock_openai.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=None))]
    )

    with patch("app.core.llm.AsyncOpenAI", return_value=mock_openai):
        llm = LLMClient(settings)

    result = await llm.send([{"role": "user", "content": "Hi"}])

    assert result.type is LLMOutputType.ERROR
    assert result.content is None
    assert result.error


def test_llm_output_type_values() -> None:
    assert [item.value for item in LLMOutputType] == [
        "message",
        "completed",
        "tool_call",
        "error",
    ]
