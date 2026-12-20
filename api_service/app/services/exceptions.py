from uuid import UUID


class ConversationNotFoundError(Exception):
    def __init__(self, conversation_id: UUID) -> None:
        self.conversation_id = conversation_id
        super().__init__(f"Conversation {conversation_id} not found")


class LLMGenerationError(Exception):
    def __init__(self, message: str = "LLM generation failed") -> None:
        self.message = message
        super().__init__(message)
