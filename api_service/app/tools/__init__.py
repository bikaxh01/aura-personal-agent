from app.tools.base import BaseTool
from app.tools.calculator import CalculatorTool
from app.tools.current_time import CurrentTimeTool
from app.tools.notes import SaveNoteTool
from app.tools.registry import ToolRegistry
from app.tools.reminder import ReminderTool
from app.tools.search import SearchTool
from app.tools.weather import WeatherTool


def create_tool_registry() -> ToolRegistry:
    registry = ToolRegistry()
    for tool in (
        WeatherTool(),
        CalculatorTool(),
        CurrentTimeTool(),
        SearchTool(),
        ReminderTool(),
        SaveNoteTool(),
    ):
        registry.register(tool)
    return registry


__all__ = [
    "BaseTool",
    "CalculatorTool",
    "CurrentTimeTool",
    "ReminderTool",
    "SaveNoteTool",
    "SearchTool",
    "ToolRegistry",
    "WeatherTool",
    "create_tool_registry",
]
