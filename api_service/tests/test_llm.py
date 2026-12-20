from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.core.config import Settings
from app.core.llm import LLMClient
from app.schemas.llm import LLMOutput, LLMOutputType, ToolCall
from app.tools import WeatherTool


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        llm_base_url="https://llm.example.com/v1/",
        llm_api_key="sk-test-key",
    )


def _response(content: str | None) -> SimpleNamespace:
    return SimpleNamespace(
        choices=[
            SimpleNamespace(message=SimpleNamespace(content=content))
        ]
    )


async def test_llm_client_initializes_openai_client() -> None:
    llm = LLMClient(_settings())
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
    mock_openai = AsyncMock()
    mock_openai.chat.completions.create.return_value = _response(
        "Hello from the LLM"
    )

    with (
        patch("app.core.llm.AsyncOpenAI", return_value=mock_openai),
        patch("app.core.llm.asyncio.sleep", new_callable=AsyncMock) as sleep,
    ):
        llm = LLMClient(_settings())
        messages = [
            {"role": "system", "content": "You are helpful."},
            {"role": "user", "content": "Hi"},
        ]

        result = await llm.send(messages)

    mock_openai.chat.completions.create.assert_awaited_once_with(
        model=LLMClient.MODEL,
        messages=messages,
    )
    sleep.assert_not_awaited()
    assert result == LLMOutput(
        type=LLMOutputType.MESSAGE,
        content="Hello from the LLM",
    )


async def test_send_passes_tools_with_auto_choice() -> None:
    mock_openai = AsyncMock()
    mock_openai.chat.completions.create.return_value = _response("Sunny")
    tools = [WeatherTool().get_definition()]

    with (
        patch("app.core.llm.AsyncOpenAI", return_value=mock_openai),
        patch("app.core.llm.asyncio.sleep", new_callable=AsyncMock),
    ):
        llm = LLMClient(_settings())
        messages = [{"role": "user", "content": "Weather in Lisbon?"}]

        result = await llm.send(messages, tools=tools)

    mock_openai.chat.completions.create.assert_awaited_once_with(
        model=LLMClient.MODEL,
        messages=messages,
        tools=tools,
        tool_choice="auto",
    )
    assert result == LLMOutput(
        type=LLMOutputType.MESSAGE,
        content="Sunny",
    )


async def test_send_omits_empty_tool_list() -> None:
    mock_openai = AsyncMock()
    mock_openai.chat.completions.create.return_value = _response("Hello")

    with (
        patch("app.core.llm.AsyncOpenAI", return_value=mock_openai),
        patch("app.core.llm.asyncio.sleep", new_callable=AsyncMock),
    ):
        llm = LLMClient(_settings())
        messages = [{"role": "user", "content": "Hi"}]

        await llm.send(messages, tools=[])

    mock_openai.chat.completions.create.assert_awaited_once_with(
        model=LLMClient.MODEL,
        messages=messages,
    )


async def test_send_returns_tool_calls_from_response() -> None:
    mock_openai = AsyncMock()
    mock_openai.chat.completions.create.return_value = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=None,
                    tool_calls=[
                        SimpleNamespace(
                            id="call_1",
                            function=SimpleNamespace(
                                name="get_weather",
                                arguments='{"city": "Lisbon"}',
                            ),
                        )
                    ],
                )
            )
        ]
    )
    tools = [WeatherTool().get_definition()]

    with (
        patch("app.core.llm.AsyncOpenAI", return_value=mock_openai),
        patch("app.core.llm.asyncio.sleep", new_callable=AsyncMock),
    ):
        llm = LLMClient(_settings())
        messages = [{"role": "user", "content": "Weather in Lisbon?"}]

        result = await llm.send(messages, tools=tools)

    mock_openai.chat.completions.create.assert_awaited_once_with(
        model=LLMClient.MODEL,
        messages=messages,
        tools=tools,
        tool_choice="auto",
    )
    assert result == LLMOutput(
        type=LLMOutputType.TOOL_CALL,
        tool_calls=[
            ToolCall(
                id="call_1",
                name="get_weather",
                arguments={"city": "Lisbon"},
            )
        ],
    )


async def test_send_retries_invalid_tool_call_arguments() -> None:
    mock_openai = AsyncMock()
    mock_openai.chat.completions.create.return_value = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=None,
                    tool_calls=[
                        SimpleNamespace(
                            id="call_1",
                            function=SimpleNamespace(
                                name="get_weather",
                                arguments="not-json",
                            ),
                        )
                    ],
                )
            )
        ]
    )

    with (
        patch("app.core.llm.AsyncOpenAI", return_value=mock_openai),
        patch("app.core.llm.asyncio.sleep", new_callable=AsyncMock) as sleep,
    ):
        llm = LLMClient(_settings())

        result = await llm.send(
            [{"role": "user", "content": "Weather?"}],
            tools=[WeatherTool().get_definition()],
        )

    assert (
        mock_openai.chat.completions.create.await_count
        == LLMClient.MAX_RETRIES + 1
    )
    assert sleep.await_count == LLMClient.MAX_RETRIES
    assert result.type is LLMOutputType.ERROR
    assert result.content is None


async def test_send_retries_with_exponential_backoff_then_succeeds() -> None:
    mock_openai = AsyncMock()
    mock_openai.chat.completions.create.side_effect = [
        RuntimeError("first failure"),
        RuntimeError("second failure"),
        _response("Recovered"),
    ]

    with (
        patch("app.core.llm.AsyncOpenAI", return_value=mock_openai),
        patch("app.core.llm.asyncio.sleep", new_callable=AsyncMock) as sleep,
    ):
        llm = LLMClient(_settings())

        result = await llm.send([{"role": "user", "content": "Hi"}])

    assert mock_openai.chat.completions.create.await_count == 3
    assert [call.args[0] for call in sleep.await_args_list] == [1.0, 2.0]
    assert result == LLMOutput(
        type=LLMOutputType.MESSAGE,
        content="Recovered",
    )


async def test_send_stops_after_max_retries() -> None:
    mock_openai = AsyncMock()
    mock_openai.chat.completions.create.side_effect = RuntimeError("boom")

    with (
        patch("app.core.llm.AsyncOpenAI", return_value=mock_openai),
        patch("app.core.llm.asyncio.sleep", new_callable=AsyncMock) as sleep,
    ):
        llm = LLMClient(_settings())

        result = await llm.send([{"role": "user", "content": "Hi"}])

    assert (
        mock_openai.chat.completions.create.await_count
        == LLMClient.MAX_RETRIES + 1
    )
    assert [call.args[0] for call in sleep.await_args_list] == [
        1.0,
        2.0,
        4.0,
    ]
    assert result.type is LLMOutputType.ERROR
    assert result.content is None
    assert result.error == "boom"


async def test_send_retries_empty_content() -> None:
    mock_openai = AsyncMock()
    mock_openai.chat.completions.create.return_value = _response(None)

    with (
        patch("app.core.llm.AsyncOpenAI", return_value=mock_openai),
        patch("app.core.llm.asyncio.sleep", new_callable=AsyncMock) as sleep,
    ):
        llm = LLMClient(_settings())

        result = await llm.send([{"role": "user", "content": "Hi"}])

    assert (
        mock_openai.chat.completions.create.await_count
        == LLMClient.MAX_RETRIES + 1
    )
    assert sleep.await_count == LLMClient.MAX_RETRIES
    assert result.type is LLMOutputType.ERROR
    assert result.content is None
    assert result.error == "LLM returned an empty response"


def test_llm_output_type_values() -> None:
    assert [item.value for item in LLMOutputType] == [
        "message",
        "completed",
        "tool_call",
        "error",
    ]
