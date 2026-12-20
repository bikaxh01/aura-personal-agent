from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Conversation


class ConversationRepository:
    """All database operations for conversations."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, *, title: str | None = None) -> Conversation:
        conversation = Conversation(title=title)
        self.session.add(conversation)
        try:
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise
        await self.session.refresh(conversation)
        return conversation
