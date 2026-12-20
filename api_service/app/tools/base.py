from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel, Field


class BaseTool(BaseModel, ABC):
    """Base class for all agent tools."""

    name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    parameters: dict[str, Any]

    def get_definition(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def definition(self) -> dict[str, Any]:
        return self.get_definition()

    @abstractmethod
    async def execute(self, **kwargs: Any) -> Any:
        """Run the tool with the provided arguments."""
        raise NotImplementedError
