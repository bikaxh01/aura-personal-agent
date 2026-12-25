import json
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.models import Message, MessageRole
from app.schemas.llm import LLMOutput, LLMOutputType, ToolCall
from app.tools import create_tool_registry


async def _create_conversation(client) -> dict:
    response = await client.post(
        "/api/v1/conversations",
        json={"title": "Trip planning"},
    )
    assert response.status_code == 201
    return response.json()


async def test_create_message_returns_assistant_reply(client_and_app) -> None:
    client, test_app = client_and_app
    fake_llm = test_app.state.fake_llm
    conversation = await _create_conversation(client)

    response = await client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "Plan a weekend in Lisbon"},
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {
        "id",
        "conversation_id",
        "role",
        "content",
        "created_at",
        "updated_at",
    }
    assert body["conversation_id"] == conversation["id"]
    assert body["role"] == "assistant"
    assert body["content"] == "Assistant reply"
    assert body["created_at"] is not None
    assert body["updated_at"] is not None

    assert fake_llm.calls == [
        [{"role": "user", "content": "Plan a weekend in Lisbon"}]
    ]
    assert fake_llm.tools == [create_tool_registry().definitions()]

    session_factory: async_sessionmaker = test_app.state.session_factory
    async with session_factory() as session:
        result = await session.execute(
            select(Message)
            .where(Message.conversation_id == UUID(conversation["id"]))
            .order_by(Message.created_at.asc())
        )
        messages = list(result.scalars().all())

    assert [message.role for message in messages] == [
        MessageRole.USER,
        MessageRole.ASSISTANT,
    ]
    assert [message.content for message in messages] == [
        "Plan a weekend in Lisbon",
        "Assistant reply",
    ]
    assert messages[1].id == UUID(body["id"])


async def test_conversation_history_is_passed_in_order(client_and_app) -> None:
    client, test_app = client_and_app
    fake_llm = test_app.state.fake_llm
    conversation = await _create_conversation(client)
    url = f"/api/v1/conversations/{conversation['id']}/messages"

    fake_llm.output = LLMOutput(
        type=LLMOutputType.MESSAGE,
        content="First reply",
    )
    first_response = await client.post(url, json={"content": "First question"})
    assert first_response.status_code == 201
    assert first_response.json()["role"] == "assistant"

    fake_llm.output = LLMOutput(
        type=LLMOutputType.MESSAGE,
        content="Second reply",
    )
    second_response = await client.post(url, json={"content": "Second question"})
    assert second_response.status_code == 201
    assert second_response.json()["role"] == "assistant"
    assert second_response.json()["content"] == "Second reply"

    assert fake_llm.calls[-1] == [
        {"role": "user", "content": "First question"},
        {"role": "assistant", "content": "First reply"},
        {"role": "user", "content": "Second question"},
    ]


async def test_create_message_returns_404_for_unknown_conversation(
    client_and_app,
) -> None:
    client, test_app = client_and_app

    response = await client.post(
        f"/api/v1/conversations/{uuid4()}/messages",
        json={"content": "Hello"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Conversation not found"}
    assert test_app.state.fake_llm.calls == []


async def test_create_message_rejects_blank_content(client_and_app) -> None:
    client, test_app = client_and_app
    conversation = await _create_conversation(client)

    response = await client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "   "},
    )

    assert response.status_code == 422
    assert test_app.state.fake_llm.calls == []


async def test_create_message_returns_502_when_llm_fails(client_and_app) -> None:
    client, test_app = client_and_app
    conversation = await _create_conversation(client)
    test_app.state.fake_llm.output = LLMOutput(
        type=LLMOutputType.ERROR,
        error="upstream failed",
    )

    response = await client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "Hello"},
    )

    assert response.status_code == 502
    assert response.json() == {
        "detail": "Failed to generate assistant response"
    }

    session_factory: async_sessionmaker = test_app.state.session_factory
    async with session_factory() as session:
        result = await session.execute(
            select(Message).where(
                Message.conversation_id == UUID(conversation["id"])
            )
        )
        messages = list(result.scalars().all())

    assert len(messages) == 1
    assert messages[0].role is MessageRole.USER
    assert messages[0].content == "Hello"


async def test_create_message_executes_tool_and_returns_final_reply(
    client_and_app,
) -> None:
    client, test_app = client_and_app
    fake_llm = test_app.state.fake_llm
    conversation = await _create_conversation(client)
    fake_llm.responses = [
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

    response = await client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "Weather in Lisbon?"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["role"] == "assistant"
    assert body["content"] == "It is sunny in Lisbon."
    assert len(fake_llm.calls) == 2
    expected_tools = create_tool_registry().definitions()
    assert fake_llm.tools == [expected_tools, expected_tools]
    second_conversation = fake_llm.calls[1]
    assert second_conversation[1]["role"] == "assistant"
    assert second_conversation[1]["tool_calls"][0]["function"]["name"] == (
        "get_weather"
    )
    tool_message = second_conversation[2]
    assert tool_message["role"] == "tool"
    assert tool_message["tool_call_id"] == "call_1"
    assert json.loads(tool_message["content"]) == {
        "city": "Lisbon",
        "temperature_c": 22,
        "condition": "Sunny",
        "humidity_percent": 45,
        "wind_kph": 10,
    }

    session_factory: async_sessionmaker = test_app.state.session_factory
    async with session_factory() as session:
        result = await session.execute(
            select(Message)
            .where(Message.conversation_id == UUID(conversation["id"]))
            .order_by(Message.created_at.asc())
        )
        stored_messages = list(result.scalars().all())

    assert [message.role for message in stored_messages] == [
        MessageRole.USER,
        MessageRole.TOOL_REQUEST,
        MessageRole.TOOL_RESPONSE,
        MessageRole.ASSISTANT,
    ]
    assert stored_messages[0].content == "Weather in Lisbon?"
    assert json.loads(stored_messages[1].content) == {
        "content": None,
        "tool_calls": [
            {
                "id": "call_1",
                "name": "get_weather",
                "arguments": {"city": "Lisbon"},
            }
        ],
    }
    tool_response_payload = json.loads(stored_messages[2].content)
    assert tool_response_payload["tool_call_id"] == "call_1"
    assert json.loads(tool_response_payload["content"]) == {
        "city": "Lisbon",
        "temperature_c": 22,
        "condition": "Sunny",
        "humidity_percent": 45,
        "wind_kph": 10,
    }
    assert stored_messages[3].content == "It is sunny in Lisbon."
