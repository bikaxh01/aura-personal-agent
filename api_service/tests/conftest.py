from collections.abc import AsyncGenerator
from typing import Any

import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine

from app.api.dependencies import get_llm_client
from app.core.config import Settings
from app.db.base import Base
from app.main import create_app
from app.schemas.llm import LLMOutput, LLMOutputType


class FakeLLMClient:
    def __init__(self) -> None:
        self.output = LLMOutput(
            type=LLMOutputType.MESSAGE,
            content="Assistant reply",
        )
        self.responses: list[LLMOutput] = []
        self.calls: list[list[dict[str, Any]]] = []
        self.tools: list[list[dict[str, Any]] | None] = []

    async def send(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMOutput:
        self.calls.append(messages)
        self.tools.append(tools)
        if self.responses:
            return self.responses.pop(0)
        return self.output

    async def close(self) -> None:
        pass


@pytest_asyncio.fixture
async def client_and_app(
    tmp_path,
) -> AsyncGenerator[tuple[AsyncClient, FastAPI], None]:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'api.db'}")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    test_app = create_app(
        Settings(_env_file=None, log_dir=tmp_path / "logs"),
        db_engine=engine,
    )
    fake_llm = FakeLLMClient()
    test_app.state.fake_llm = fake_llm

    async def override_get_llm_client() -> FakeLLMClient:
        return fake_llm

    test_app.dependency_overrides[get_llm_client] = override_get_llm_client

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, test_app

    await engine.dispose()
