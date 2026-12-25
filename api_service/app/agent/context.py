import json
from typing import Any
from uuid import UUID

from openai.types.chat import ChatCompletionMessageParam

from app.models import Message, MessageRole
from app.repositories.message_repository import MessageRepository
from app.schemas.llm import ToolCall


class ConversationContext:
    """Holds and persists the chat messages for an agent conversation."""

    def __init__(
        self,
        messages: list[ChatCompletionMessageParam] | None = None,
        *,
        message_repository: MessageRepository | None = None,
        conversation_id: UUID | None = None,
    ) -> None:
        if (message_repository is None) != (conversation_id is None):
            raise ValueError(
                "message_repository and conversation_id must be provided together"
            )
        self.messages: list[dict[str, Any]] = [
            dict(message) for message in (messages or [])
        ]
        self.message_repository = message_repository
        self.conversation_id = conversation_id

    @classmethod
    async def load(
        cls,
        *,
        conversation_id: UUID,
        message_repository: MessageRepository,
    ) -> "ConversationContext":
        stored_messages = await message_repository.list_by_conversation(
            conversation_id
        )
        context = cls(
            message_repository=message_repository,
            conversation_id=conversation_id,
        )
        for message in stored_messages:
            context._append_stored_message(message)
        return context

    async def add_user_message(self, content: str) -> Message | None:
        persisted = await self._persist(MessageRole.USER, content)
        self._append_user_message(content)
        return persisted

    async def add_assistant_message(self, content: str) -> Message | None:
        persisted = await self._persist(MessageRole.ASSISTANT, content)
        self._append_assistant_message(content)
        return persisted

    async def add_tool_request_message(
        self,
        tool_calls: list[ToolCall],
        content: str | None = None,
    ) -> Message | None:
        payload = {
            "content": content,
            "tool_calls": [
                tool_call.model_dump() for tool_call in tool_calls
            ],
        }
        persisted = await self._persist(MessageRole.TOOL_REQUEST, payload)
        self._append_tool_request_message(tool_calls=tool_calls, content=content)
        return persisted

    async def add_tool_result_message(
        self,
        tool_call_id: str,
        content: str,
    ) -> Message | None:
        payload = {"tool_call_id": tool_call_id, "content": content}
        persisted = await self._persist(MessageRole.TOOL_RESPONSE, payload)
        self._append_tool_result_message(
            tool_call_id=tool_call_id,
            content=content,
        )
        return persisted

    async def _persist(
        self,
        role: MessageRole,
        content: Any,
    ) -> Message | None:
        if self.message_repository is None or self.conversation_id is None:
            return None

        persisted_content = content
        if role in (MessageRole.TOOL_REQUEST, MessageRole.TOOL_RESPONSE):
            persisted_content = (
                content
                if isinstance(content, str)
                else json.dumps(content, default=str)
            )

        return await self.message_repository.create(
            conversation_id=self.conversation_id,
            role=role,
            content=persisted_content,
        )

    def _append_user_message(self, content: str) -> None:
        self.messages.append({"role": "user", "content": content})

    def _append_assistant_message(self, content: str) -> None:
        self.messages.append({"role": "assistant", "content": content})

    def _append_tool_request_message(
        self,
        tool_calls: list[ToolCall],
        content: str | None = None,
    ) -> None:
        self.messages.append(
            {
                "role": "assistant",
                "content": content,
                "tool_calls": [
                    {
                        "id": tool_call.id,
                        "type": "function",
                        "function": {
                            "name": tool_call.name,
                            "arguments": json.dumps(tool_call.arguments),
                        },
                    }
                    for tool_call in tool_calls
                ],
            }
        )

    def _append_tool_result_message(
        self,
        tool_call_id: str,
        content: str,
    ) -> None:
        self.messages.append(
            {
                "role": "tool",
                "tool_call_id": tool_call_id,
                "content": content,
            }
        )

    def _append_stored_message(self, message: Message) -> None:
        if message.role == MessageRole.USER:
            self._append_user_message(message.content)
            return
        if message.role == MessageRole.ASSISTANT:
            self._append_assistant_message(message.content)
            return
        if message.role == MessageRole.TOOL_REQUEST:
            payload = json.loads(message.content)
            tool_calls = [
                ToolCall.model_validate(tool_call)
                for tool_call in payload.get("tool_calls", [])
            ]
            self._append_tool_request_message(
                tool_calls=tool_calls,
                content=payload.get("content"),
            )
            return
        if message.role == MessageRole.TOOL_RESPONSE:
            payload = json.loads(message.content)
            self._append_tool_result_message(
                tool_call_id=payload["tool_call_id"],
                content=payload["content"],
            )
            return
        raise ValueError(f"Unsupported message role: {message.role}")
