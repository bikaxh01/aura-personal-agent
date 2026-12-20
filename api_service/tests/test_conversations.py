from uuid import UUID

from sqlalchemy.ext.asyncio import async_sessionmaker

from app.models import Conversation


async def test_create_conversation(client_and_app) -> None:
    client, test_app = client_and_app

    response = await client.post(
        "/api/v1/conversations",
        json={"title": "Trip planning"},
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "title", "created_at", "updated_at"}
    assert body["title"] == "Trip planning"
    assert body["created_at"] is not None
    assert body["updated_at"] is not None

    session_factory: async_sessionmaker = test_app.state.session_factory
    async with session_factory() as session:
        saved = await session.get(Conversation, UUID(body["id"]))
        assert saved is not None
        assert saved.title == "Trip planning"


async def test_create_conversation_without_title(client_and_app) -> None:
    client, _ = client_and_app

    response = await client.post("/api/v1/conversations", json={})

    assert response.status_code == 201
    assert response.json()["title"] is None


async def test_create_conversation_rejects_long_title(client_and_app) -> None:
    client, _ = client_and_app

    response = await client.post(
        "/api/v1/conversations",
        json={"title": "x" * 256},
    )

    assert response.status_code == 422
