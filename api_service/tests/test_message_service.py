from unittest.mock import AsyncMock, call
from uuid import uuid4

import pytest

from app.core.llm import LLMClient
from app.models import Conversation, Message, MessageRole
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.schemas.llm import LLMOutput, LLMOutputType
from app.services.exceptions import ConversationNotFoundError, LLMGenerationError
from app.services.message_service import MessageService
from app.tools import ToolRegistry, WeatherTool


def _registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(WeatherTool())
    return registry


async def test_service_creates_user_message_and_returns_assistant_reply() -> None:
    conversation_id = uuid4()
    conversation = Conversation(id=conversation_id, title="Trip planning")
    user_message = Message(
        conversation_id=conversation_id,
        role=MessageRole.USER,
        content="Hello",
    )
    assistant_message = Message(
        conversation_id=conversation_id,
        role=MessageRole.ASSISTANT,
        content="Hi there",
    )
    conversation_repository = AsyncMock(spec=ConversationRepository)
    conversation_repository.get_by_id.return_value = conversation
    message_repository = AsyncMock(spec=MessageRepository)
    message_repository.create.side_effect = [
        user_message,
        assistant_message,
    ]
    message_repository.list_by_conversation.return_value = [user_message]
    llm_client = AsyncMock(spec=LLMClient)
    llm_client.send.return_value = LLMOutput(
        type=LLMOutputType.MESSAGE,
        content="Hi there",
    )
    registry = _registry()
    service = MessageService(
        message_repository,
        conversation_repository,
        llm_client,
        registry,
    )

    result = await service.create_message(
        conversation_id=conversation_id,
        content="Hello",
    )

    conversation_repository.get_by_id.assert_awaited_once_with(conversation_id)
    assert message_repository.create.await_args_list == [
        call(
            conversation_id=conversation_id,
            role=MessageRole.USER,
            content="Hello",
        ),
        call(
            conversation_id=conversation_id,
            role=MessageRole.ASSISTANT,
            content="Hi there",
        ),
    ]
    message_repository.list_by_conversation.assert_awaited_once_with(
        conversation_id
    )
    llm_client.send.assert_awaited_once_with(
        [{"role": "user", "content": "Hello"}],
        tools=registry.definitions(),
    )
    assert result is assistant_message


async def test_service_raises_when_conversation_does_not_exist() -> None:
    conversation_id = uuid4()
    conversation_repository = AsyncMock(spec=ConversationRepository)
    conversation_repository.get_by_id.return_value = None
    message_repository = AsyncMock(spec=MessageRepository)
    llm_client = AsyncMock(spec=LLMClient)
    service = MessageService(
        message_repository,
        conversation_repository,
        llm_client,
        _registry(),
    )

    with pytest.raises(ConversationNotFoundError):
        await service.create_message(
            conversation_id=conversation_id,
            content="Hello",
        )

    message_repository.create.assert_not_awaited()
    llm_client.send.assert_not_awaited()


async def test_service_raises_when_llm_returns_error() -> None:
    conversation_id = uuid4()
    conversation = Conversation(id=conversation_id, title="Trip planning")
    user_message = Message(
        conversation_id=conversation_id,
        role=MessageRole.USER,
        content="Hello",
    )
    conversation_repository = AsyncMock(spec=ConversationRepository)
    conversation_repository.get_by_id.return_value = conversation
    message_repository = AsyncMock(spec=MessageRepository)
    message_repository.create.return_value = user_message
    message_repository.list_by_conversation.return_value = [user_message]
    llm_client = AsyncMock(spec=LLMClient)
    llm_client.send.return_value = LLMOutput(
        type=LLMOutputType.ERROR,
        error="upstream failed",
    )
    service = MessageService(
        message_repository,
        conversation_repository,
        llm_client,
        _registry(),
    )

    with pytest.raises(LLMGenerationError):
        await service.create_message(
            conversation_id=conversation_id,
            content="Hello",
        )

    message_repository.create.assert_awaited_once_with(
        conversation_id=conversation_id,
        role=MessageRole.USER,
        content="Hello",
    )
