import json
from unittest.mock import AsyncMock

from app.agent import AgentLoop
from app.core.llm import LLMClient
from app.schemas.llm import LLMOutput, LLMOutputType, ToolCall
from app.tools import ToolRegistry, WeatherTool


def _weather_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(WeatherTool())
    return registry


async def test_agent_loop_executes_tool_and_returns_final_message() -> None:
    registry = _weather_registry()
    llm_client = AsyncMock(spec=LLMClient)
    llm_client.send.side_effect = [
        LLMOutput(
            type=LLMOutputType.TOOL_CALL,
            tool_calls=[
                ToolCall(
                    id="call_1",
                    name="get_weather",
                    arguments={"city": "Lisbon"},
                )
            ],
        ),
        LLMOutput(
            type=LLMOutputType.MESSAGE,
            content="It is sunny in Lisbon.",
        ),
    ]
    messages = [{"role": "user", "content": "Weather in Lisbon?"}]
    loop = AgentLoop(registry, llm_client)

    result = await loop.run(messages)

    assert result == LLMOutput(
        type=LLMOutputType.MESSAGE,
        content="It is sunny in Lisbon.",
    )
    assert llm_client.send.await_count == 2
    assert messages == [{"role": "user", "content": "Weather in Lisbon?"}]

    first_call, second_call = llm_client.send.await_args_list
    assert first_call.args[0] == messages
    assert first_call.kwargs == {"tools": registry.definitions()}
    assert second_call.kwargs == {"tools": registry.definitions()}

    conversation = second_call.args[0]
    assert conversation[0] == messages[0]
    assert conversation[1] == {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "call_1",
                "type": "function",
                "function": {
                    "name": "get_weather",
                    "arguments": json.dumps({"city": "Lisbon"}),
                },
            }
        ],
    }
    assert conversation[2]["role"] == "tool"
    assert conversation[2]["tool_call_id"] == "call_1"
    assert json.loads(conversation[2]["content"]) == {
        "city": "Lisbon",
        "temperature_c": 22,
        "condition": "Sunny",
        "humidity_percent": 45,
        "wind_kph": 10,
    }


async def test_agent_loop_returns_message_without_tool_calls() -> None:
    registry = _weather_registry()
    llm_client = AsyncMock(spec=LLMClient)
    llm_client.send.return_value = LLMOutput(
        type=LLMOutputType.MESSAGE,
        content="Hello!",
    )
    messages = [{"role": "user", "content": "Hi"}]
    loop = AgentLoop(registry, llm_client)

    result = await loop.run(messages)

    assert result.type is LLMOutputType.MESSAGE
    assert result.content == "Hello!"
    llm_client.send.assert_awaited_once_with(
        messages,
        tools=registry.definitions(),
    )


async def test_agent_loop_appends_error_for_unknown_tool() -> None:
    registry = ToolRegistry()
    llm_client = AsyncMock(spec=LLMClient)
    llm_client.send.side_effect = [
        LLMOutput(
            type=LLMOutputType.TOOL_CALL,
            tool_calls=[
                ToolCall(id="call_1", name="missing_tool", arguments={})
            ],
        ),
        LLMOutput(type=LLMOutputType.MESSAGE, content="Tool unavailable."),
    ]
    loop = AgentLoop(registry, llm_client)

    result = await loop.run([{"role": "user", "content": "Run missing"}])

    assert result.type is LLMOutputType.MESSAGE
    assert result.content == "Tool unavailable."
    conversation = llm_client.send.await_args_list[1].args[0]
    tool_message = conversation[-1]
    assert tool_message["role"] == "tool"
    assert tool_message["tool_call_id"] == "call_1"
    assert json.loads(tool_message["content"]) == {
        "error": "Tool 'missing_tool' not found"
    }


async def test_agent_loop_stops_after_max_iterations() -> None:
    registry = _weather_registry()
    llm_client = AsyncMock(spec=LLMClient)
    llm_client.send.return_value = LLMOutput(
        type=LLMOutputType.TOOL_CALL,
        tool_calls=[
            ToolCall(
                id="call_1",
                name="get_weather",
                arguments={"city": "Lisbon"},
            )
        ],
    )
    loop = AgentLoop(registry, llm_client)

    result = await loop.run([{"role": "user", "content": "Loop forever"}])

    assert AgentLoop.MAX_ITERATIONS == 5
    assert llm_client.send.await_count == AgentLoop.MAX_ITERATIONS
    assert result == LLMOutput(
        type=LLMOutputType.ERROR,
        error="Maximum iterations reached",
    )


async def test_agent_loop_returns_llm_error() -> None:
    loop = AgentLoop(_weather_registry(), AsyncMock(spec=LLMClient))
    llm_client = loop.llm_client
    llm_client.send.return_value = LLMOutput(
        type=LLMOutputType.ERROR,
        error="upstream failed",
    )

    result = await loop.run([{"role": "user", "content": "Hi"}])

    assert result.type is LLMOutputType.ERROR
    assert result.error == "upstream failed"
    assert llm_client.send.await_count == 1
