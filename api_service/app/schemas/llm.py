from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class LLMOutputType(StrEnum):
    MESSAGE = "message"
    COMPLETED = "completed"
    TOOL_CALL = "tool_call"
    ERROR = "error"


class ToolCall(BaseModel):
    id: str
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class LLMOutput(BaseModel):
    type: LLMOutputType
    content: str | None = None
    error: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
