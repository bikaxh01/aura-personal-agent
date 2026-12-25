import json
from unittest.mock import AsyncMock, call
from uuid import uuid4

import pytest

from app.agent import ConversationContext
from app.models import Message, MessageRole
from app.repositories.message_repository import MessageRepository
from app.schemas.llm import ToolCall


async def test_context_builds_openai_messages() -> None:
    context = ConversationContext(
        [{"role": "user", "content": "Existing question"}]
    )

    await context.add_user_message("Plan a weekend in Lisbon")
    await context.add_assistant_message("Here is a plan.")
    await context.add_tool_request_message(
        tool_calls=[
            ToolCall(
                id="call_1",
                name="get_weather",
                arguments={"city": "Lisbon"},
            )
        ],
        content=None,
    )
    await context.add_tool_result_message(
        tool_call_id="call_1",
        content='{"temperature_c": 22}',
    )

    assert context.messages == [
        {"role": "user", "content": "Existing question"},
        {"role": "user", "content": "Plan a weekend in Lisbon"},
        {"role": "assistant", "content": "Here is a plan."},
        {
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
        },
        {
            "role": "tool",
            "tool_call_id": "call_1",
            "content": '{"temperature_c": 22}',
        },
    ]


async def test_context_copies_initial_messages() -> None:
    initial = [{"role": "user", "content": "Hello"}]
    context = ConversationContext(initial)

    await context.add_assistant_message("Hi")

    assert initial == [{"role": "user", "content": "Hello"}]
    assert len(context.messages) == 2


async def test_context_can_start_empty() -> None:
    context = ConversationContext()

    await context.add_user_message("Hello")

    assert context.messages == [{"role": "user", "content": "Hello"}]


def test_context_requires_repository_and_conversation_together() -> None:
    with pytest.raises(ValueError, match="provided together"):
        ConversationContext(message_repository=AsyncMock())

    with pytest.raises(ValueError, match="provided together"):
        ConversationContext(conversation_id=uuid4())


async def test_context_persists_every_message_type() -> None:
    conversation_id = uuid4()
    repository = AsyncMock(spec=MessageRepository)
    repository.create.side_effect = [
        Message(
            conversation_id=conversation_id,
            role=MessageRole.USER,
            content="Hello",
        ),
        Message(
            conversation_id=conversation_id,
            role=MessageRole.ASSISTANT,
            content="Hi",
        ),
        Message(
            conversation_id=conversation_id,
            role=MessageRole.TOOL_REQUEST,
            content="request",
        ),
        Message(
            conversation_id=conversation_id,
            role=MessageRole.TOOL_RESPONSE,
            content="response",
        ),
    ]
    context = ConversationContext(
        message_repository=repository,
        conversation_id=conversation_id,
    )
    tool_call = ToolCall(
        id="call_1",
        name="get_weather",
        arguments={"city": "Lisbon"},
    )

    saved_user = await context.add_user_message("Hello")
    saved_assistant = await context.add_assistant_message("Hi")
    saved_request = await context.add_tool_request_message(
        tool_calls=[tool_call],
        content=None,
    )
    saved_result = await context.add_tool_result_message(
        tool_call_id="call_1",
        content='{"temperature_c": 22}',
    )

    assert isinstance(saved_user, Message)
    assert isinstance(saved_assistant, Message)
    assert isinstance(saved_request, Message)
    assert isinstance(saved_result, Message)

    create_calls = repository.create.await_args_list
    assert create_calls[:2] == [
        call(
            conversation_id=conversation_id,
            role=MessageRole.USER,
            content="Hello",
        ),
        call(
            conversation_id=conversation_id,
            role=MessageRole.ASSISTANT,
            content="Hi",
        ),
    ]
    assert create_calls[2].kwargs["conversation_id"] == conversation_id
    assert create_calls[2].kwargs["role"] is MessageRole.TOOL_REQUEST
    assert isinstance(create_calls[2].kwargs["content"], str)
    assert json.loads(create_calls[2].kwargs["content"]) == {
        "content": None,
        "tool_calls": [
            {
                "id": "call_1",
                "name": "get_weather",
                "arguments": {"city": "Lisbon"},
            }
        ],
    }
    assert create_calls[3].kwargs["conversation_id"] == conversation_id
    assert create_calls[3].kwargs["role"] is MessageRole.TOOL_RESPONSE
    assert isinstance(create_calls[3].kwargs["content"], str)
    assert json.loads(create_calls[3].kwargs["content"]) == {
        "tool_call_id": "call_1",
        "content": '{"temperature_c": 22}',
    }


async def test_context_load_converts_stored_messages_to_openai_format() -> None:
    conversation_id = uuid4()
    repository = AsyncMock(spec=MessageRepository)
    tool_request_content = json.dumps(
        {
            "content": None,
            "tool_calls": [
                {
                    "id": "call_1",
                    "name": "get_weather",
                    "arguments": {"city": "Lisbon"},
                }
            ],
        }
    )
    tool_result_content = json.dumps(
        {
            "tool_call_id": "call_1",
            "content": '{"temperature_c": 22}',
        }
    )
    repository.list_by_conversation.return_value = [
        Message(
            conversation_id=conversation_id,
            role=MessageRole.USER,
            content="Weather in Lisbon?",
        ),
        Message(
            conversation_id=conversation_id,
            role=MessageRole.TOOL_REQUEST,
            content=tool_request_content,
        ),
        Message(
            conversation_id=conversation_id,
            role=MessageRole.TOOL_RESPONSE,
            content=tool_result_content,
        ),
        Message(
            conversation_id=conversation_id,
            role=MessageRole.ASSISTANT,
            content="It is sunny.",
        ),
    ]

    context = await ConversationContext.load(
        conversation_id=conversation_id,
        message_repository=repository,
    )

    repository.list_by_conversation.assert_awaited_once_with(conversation_id)
    assert context.messages == [
        {"role": "user", "content": "Weather in Lisbon?"},
        {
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
        },
        {
            "role": "tool",
            "tool_call_id": "call_1",
            "content": '{"temperature_c": 22}',
        },
        {"role": "assistant", "content": "It is sunny."},
    ]
