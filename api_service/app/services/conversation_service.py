from app.models import Conversation
from app.repositories.conversation_repository import ConversationRepository


class ConversationService:
    """Conversation business logic; delegates persistence to the repository."""

    def __init__(self, repository: ConversationRepository) -> None:
        self.repository = repository

    async def create_conversation(
        self,
        *,
        title: str | None = None,
    ) -> Conversation:
        return await self.repository.create(title=title)
