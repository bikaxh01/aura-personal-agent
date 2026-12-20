from typing import Any

import pytest

from app.tools import BaseTool, ToolRegistry, WeatherTool


class EchoTool(BaseTool):
    name: str = "echo"
    description: str = "Echoes the provided text."
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {"text": {"type": "string"}},
        "required": ["text"],
    }

    async def execute(self, **kwargs: Any) -> Any:
        return kwargs["text"]


def test_register_and_get_tool() -> None:
    registry = ToolRegistry()
    weather = WeatherTool()

    registry.register(weather)

    assert registry.get("get_weather") is weather
    assert registry.get("missing") is None


def test_register_rejects_duplicate_tool_name() -> None:
    registry = ToolRegistry()
    first = WeatherTool()
    second = WeatherTool()
    registry.register(first)

    with pytest.raises(ValueError, match="get_weather"):
        registry.register(second)

    assert registry.get("get_weather") is first


def test_definitions_returns_all_registered_tools() -> None:
    registry = ToolRegistry()
    echo = EchoTool()
    weather = WeatherTool()
    registry.register(echo)
    registry.register(weather)

    assert registry.definitions() == [
        echo.get_definition(),
        weather.get_definition(),
    ]
