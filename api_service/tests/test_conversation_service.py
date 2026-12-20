from unittest.mock import AsyncMock

from app.models import Conversation
from app.repositories.conversation_repository import ConversationRepository
from app.services.conversation_service import ConversationService


async def test_service_delegates_creation_to_repository() -> None:
    expected = Conversation(title="Trip planning")
    repository = AsyncMock(spec=ConversationRepository)
    repository.create.return_value = expected
    service = ConversationService(repository)

    result = await service.create_conversation(title="Trip planning")

    repository.create.assert_awaited_once_with(title="Trip planning")
    assert result is expected
