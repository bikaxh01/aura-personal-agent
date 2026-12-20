from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.llm import LLMClient
from app.db.session import get_db
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.services.conversation_service import ConversationService
from app.services.message_service import MessageService
from app.tools import ToolRegistry, WeatherTool


def get_conversation_repository(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConversationRepository:
    return ConversationRepository(db)


def get_conversation_service(
    repository: Annotated[
        ConversationRepository,
        Depends(get_conversation_repository),
    ],
) -> ConversationService:
    return ConversationService(repository)


def get_message_repository(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageRepository:
    return MessageRepository(db)


async def get_llm_client() -> AsyncGenerator[LLMClient, None]:
    client = LLMClient()
    try:
        yield client
    finally:
        await client.close()


def get_tool_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(WeatherTool())
    return registry


def get_message_service(
    message_repository: Annotated[
        MessageRepository,
        Depends(get_message_repository),
    ],
    conversation_repository: Annotated[
        ConversationRepository,
        Depends(get_conversation_repository),
    ],
    llm_client: Annotated[LLMClient, Depends(get_llm_client)],
    tool_registry: Annotated[ToolRegistry, Depends(get_tool_registry)],
) -> MessageService:
    return MessageService(
        message_repository,
        conversation_repository,
        llm_client,
        tool_registry,
    )
