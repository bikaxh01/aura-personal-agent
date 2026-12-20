import logging
from uuid import UUID

from app.agent import AgentLoop
from app.core.llm import LLMClient
from app.models import Message, MessageRole
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.schemas.llm import LLMOutputType
from app.services.exceptions import ConversationNotFoundError, LLMGenerationError
from app.tools import ToolRegistry

logger = logging.getLogger(__name__)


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
        logger.info(
            "Creating message conversation_id=%s",
            conversation_id,
        )
        logger.debug("User message content=%r", content)

        conversation = await self.conversation_repository.get_by_id(
            conversation_id
        )
        if conversation is None:
            logger.warning(
                "Conversation not found conversation_id=%s",
                conversation_id,
            )
            raise ConversationNotFoundError(conversation_id)
        logger.debug(
            "Conversation found conversation_id=%s title=%r",
            conversation_id,
            conversation.title,
        )

        user_message = await self.message_repository.create(
            conversation_id=conversation_id,
            role=MessageRole.USER,
            content=content,
        )
        logger.info(
            "Saved user message message_id=%s conversation_id=%s",
            user_message.id,
            conversation_id,
        )

        messages = await self.message_repository.list_by_conversation(
            conversation_id
        )
        logger.info(
            "Loaded %d messages for conversation_id=%s",
            len(messages),
            conversation_id,
        )
        llm_messages = [
            {"role": message.role.value, "content": message.content}
            for message in messages
        ]
        logger.debug("Prepared LLM messages=%r", llm_messages)

        output = await self.agent_loop.run(llm_messages)
        logger.info(
            "Agent loop finished conversation_id=%s output_type=%s",
            conversation_id,
            output.type.value,
        )
        if output.type == LLMOutputType.ERROR or not output.content:
            error = output.error or "LLM returned an empty response"
            logger.error(
                "LLM generation failed conversation_id=%s error=%s",
                conversation_id,
                error,
            )
            raise LLMGenerationError(error)
        logger.debug("Assistant reply content=%r", output.content)

        assistant_message = await self.message_repository.create(
            conversation_id=conversation_id,
            role=MessageRole.ASSISTANT,
            content=output.content,
        )
        logger.info(
            "Saved assistant message message_id=%s conversation_id=%s",
            assistant_message.id,
            conversation_id,
        )
        return assistant_message
