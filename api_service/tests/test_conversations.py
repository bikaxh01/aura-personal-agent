from collections.abc import AsyncGenerator
from uuid import UUID

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.db.base import Base
from app.main import create_app
from app.models import Conversation


@pytest_asyncio.fixture
async def client_and_app(tmp_path) -> AsyncGenerator:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'api.db'}")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    test_app = create_app(Settings(_env_file=None), db_engine=engine)
    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, test_app

    await engine.dispose()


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
