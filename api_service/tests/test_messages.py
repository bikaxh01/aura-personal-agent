from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import async_sessionmaker

from app.models import Message, MessageRole


async def _create_conversation(client) -> dict:
    response = await client.post(
        "/api/v1/conversations",
        json={"title": "Trip planning"},
    )
    assert response.status_code == 201
    return response.json()


async def test_create_user_message(client_and_app) -> None:
    client, test_app = client_and_app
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
    assert body["role"] == "user"
    assert body["content"] == "Plan a weekend in Lisbon"
    assert body["created_at"] is not None
    assert body["updated_at"] is not None

    session_factory: async_sessionmaker = test_app.state.session_factory
    async with session_factory() as session:
        saved = await session.get(Message, UUID(body["id"]))
        assert saved is not None
        assert saved.conversation_id == UUID(conversation["id"])
        assert saved.role is MessageRole.USER
        assert saved.content == "Plan a weekend in Lisbon"


async def test_create_message_returns_404_for_unknown_conversation(
    client_and_app,
) -> None:
    client, _ = client_and_app

    response = await client.post(
        f"/api/v1/conversations/{uuid4()}/messages",
        json={"content": "Hello"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Conversation not found"}


async def test_create_message_rejects_blank_content(client_and_app) -> None:
    client, _ = client_and_app
    conversation = await _create_conversation(client)

    response = await client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"content": "   "},
    )

    assert response.status_code == 422
