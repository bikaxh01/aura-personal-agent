from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.models import Conversation, Message, MessageRole
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.services.exceptions import ConversationNotFoundError
from app.services.message_service import MessageService


async def test_service_creates_user_message() -> None:
    conversation_id = uuid4()
    conversation = Conversation(id=conversation_id, title="Trip planning")
    expected = Message(
        conversation_id=conversation_id,
        role=MessageRole.USER,
        content="Hello",
    )
    conversation_repository = AsyncMock(spec=ConversationRepository)
    conversation_repository.get_by_id.return_value = conversation
    message_repository = AsyncMock(spec=MessageRepository)
    message_repository.create.return_value = expected
    service = MessageService(message_repository, conversation_repository)

    result = await service.create_user_message(
        conversation_id=conversation_id,
        content="Hello",
    )

    conversation_repository.get_by_id.assert_awaited_once_with(conversation_id)
    message_repository.create.assert_awaited_once_with(
        conversation_id=conversation_id,
        role=MessageRole.USER,
        content="Hello",
    )
    assert result is expected


async def test_service_raises_when_conversation_does_not_exist() -> None:
    conversation_id = uuid4()
    conversation_repository = AsyncMock(spec=ConversationRepository)
    conversation_repository.get_by_id.return_value = None
    message_repository = AsyncMock(spec=MessageRepository)
    service = MessageService(message_repository, conversation_repository)

    with pytest.raises(ConversationNotFoundError):
        await service.create_user_message(
            conversation_id=conversation_id,
            content="Hello",
        )

    message_repository.create.assert_not_awaited()
