from uuid import UUID

from loguru import logger

from app.agent import AgentLoop, ConversationContext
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
        logger.info(
            "Creating message conversation_id={}",
            conversation_id,
        )
        logger.debug("User message content={!r}", content)

        conversation = await self.conversation_repository.get_by_id(
            conversation_id
        )
        if conversation is None:
            logger.warning(
                "Conversation not found conversation_id={}",
                conversation_id,
            )
            raise ConversationNotFoundError(conversation_id)
        logger.debug(
            "Conversation found conversation_id={} title={!r}",
            conversation_id,
            conversation.title,
        )

        context = await ConversationContext.load(
            conversation_id=conversation_id,
            message_repository=self.message_repository,
        )
        logger.info(
            "Loaded {} messages for conversation_id={}",
            len(context.messages),
            conversation_id,
        )

        user_message = await context.add_user_message(content)
        if user_message is None:
            raise RuntimeError(
                "Message repository is required to persist messages"
            )
        logger.info(
            "Saved user message message_id={} conversation_id={}",
            user_message.id,
            conversation_id,
        )
        logger.debug("Prepared LLM messages={!r}", context.messages)

        output = await self.agent_loop.run(context)
        logger.info(
            "Agent loop finished conversation_id={} output_type={}",
            conversation_id,
            output.type.value,
        )
        if output.type == LLMOutputType.ERROR or not output.content:
            error = output.error or "LLM returned an empty response"
            logger.error(
                "LLM generation failed conversation_id={} error={}",
                conversation_id,
                error,
            )
            raise LLMGenerationError(error)
        logger.debug("Assistant reply content={!r}", output.content)

        assistant_message = await context.add_assistant_message(output.content)
        if assistant_message is None:
            raise RuntimeError(
                "Message repository is required to persist messages"
            )
        logger.info(
            "Saved assistant message message_id={} conversation_id={}",
            assistant_message.id,
            conversation_id,
        )
        return assistant_message
