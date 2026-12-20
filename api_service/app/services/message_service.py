from uuid import UUID

from app.models import Message, MessageRole
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.services.exceptions import ConversationNotFoundError


class MessageService:
    """Message business logic; delegates persistence to repositories."""

    def __init__(
        self,
        message_repository: MessageRepository,
        conversation_repository: ConversationRepository,
    ) -> None:
        self.message_repository = message_repository
        self.conversation_repository = conversation_repository

    async def create_user_message(
        self,
        *,
        conversation_id: UUID,
        content: str,
    ) -> Message:
        conversation = await self.conversation_repository.get_by_id(
            conversation_id
        )
        if conversation is None:
            raise ConversationNotFoundError(conversation_id)

        return await self.message_repository.create(
            conversation_id=conversation_id,
            role=MessageRole.USER,
            content=content,
        )
