from typing import Any

import pytest

from app.tools import BaseTool


class EchoTool(BaseTool):
    name: str = "echo"
    description: str = "Echoes the provided text."
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "text": {"type": "string", "description": "Text to echo."}
        },
        "required": ["text"],
    }

    async def execute(self, **kwargs: Any) -> Any:
        return kwargs["text"]


class IncompleteTool(BaseTool):
    name: str = "incomplete"
    description: str = "Missing execute implementation."
    parameters: dict[str, Any] = {"type": "object", "properties": {}}


def test_base_tool_is_abstract() -> None:
    with pytest.raises(TypeError):
        BaseTool(
            name="base",
            description="Base tool",
            parameters={"type": "object", "properties": {}},
        )

    with pytest.raises(TypeError):
        IncompleteTool()


def test_tool_exposes_metadata_and_executes() -> None:
    tool = EchoTool()

    assert tool.name == "echo"
    assert tool.description == "Echoes the provided text."
    assert tool.parameters["required"] == ["text"]


async def test_tool_execute() -> None:
    tool = EchoTool()

    assert await tool.execute(text="hello") == "hello"


def test_tool_get_definition() -> None:
    tool = EchoTool()
    expected = {
        "type": "function",
        "function": {
            "name": "echo",
            "description": "Echoes the provided text.",
            "parameters": tool.parameters,
        },
    }

    assert tool.get_definition() == expected
    assert tool.definition() == expected
