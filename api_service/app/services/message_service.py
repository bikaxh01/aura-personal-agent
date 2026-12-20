from uuid import UUID

from app.agent import AgentLoop
from app.core.llm import LLMClient
from app.models import Message, MessageRole
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.schemas.llm import LLMOutputType
from app.services.exceptions import ConversationNotFoundError, LLMGenerationError
from app.tools import ToolRegistry


class MessageService:
    """Message business logic; delegates persistence to repositories."""

    def __init__(
        self,
        message_repository: MessageRepository,
        conversation_repository: ConversationRepository,
        llm_client: LLMClient,
        tool_registry: ToolRegistry,
    ) -> None:
        self.message_repository = message_repository
        self.conversation_repository = conversation_repository
        self.tool_registry = tool_registry
        self.agent_loop = AgentLoop(tool_registry, llm_client)

    async def create_message(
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

        await self.message_repository.create(
            conversation_id=conversation_id,
            role=MessageRole.USER,
            content=content,
        )

        messages = await self.message_repository.list_by_conversation(
            conversation_id
        )
        llm_messages = [
            {"role": message.role.value, "content": message.content}
            for message in messages
        ]

        output = await self.agent_loop.run(llm_messages)
        if output.type == LLMOutputType.ERROR or not output.content:
            raise LLMGenerationError(
                output.error or "LLM returned an empty response"
            )

        return await self.message_repository.create(
            conversation_id=conversation_id,
            role=MessageRole.ASSISTANT,
            content=output.content,
        )
