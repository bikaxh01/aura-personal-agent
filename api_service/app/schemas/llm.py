from enum import StrEnum

from pydantic import BaseModel


class LLMOutputType(StrEnum):
    MESSAGE = "message"
    COMPLETED = "completed"
    TOOL_CALL = "tool_call"
    ERROR = "error"


class LLMOutput(BaseModel):
    type: LLMOutputType
    content: str | None = None
    error: str | None = None
