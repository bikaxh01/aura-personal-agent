from datetime import datetime
from uuid import UUID

import pytest

from app.tools import (
    CalculatorTool,
    CurrentTimeTool,
    ReminderTool,
    SaveNoteTool,
    SearchTool,
    create_tool_registry,
)


async def test_calculator_tool_evaluates_expression() -> None:
    tool = CalculatorTool()

    assert tool.name == "calculate"
    result = await tool.execute(expression="(2 + 3) * 4 - 6 / 2")

    assert result == {
        "expression": "(2 + 3) * 4 - 6 / 2",
        "result": 17.0,
    }


async def test_calculator_tool_rejects_unsupported_expression() -> None:
    tool = CalculatorTool()

    with pytest.raises(ValueError, match="Unsupported expression"):
        await tool.execute(expression="__import__('os').system('echo hi')")


async def test_current_time_tool_returns_utc_time() -> None:
    tool = CurrentTimeTool()

    assert tool.name == "get_current_time"
    result = await tool.execute()

    parsed = datetime.fromisoformat(result["iso"])
    assert parsed.tzinfo is not None
    assert result["timezone"] == "UTC"
    assert result["date"] == parsed.date().isoformat()


async def test_search_tool_returns_limited_mocked_results() -> None:
    tool = SearchTool()

    assert tool.name == "web_search"
    result = await tool.execute(query="lisbon weather", limit=2)

    assert result["query"] == "lisbon weather"
    assert len(result["results"]) == 2
    assert result["results"][0] == {
        "title": "Result 1: lisbon weather",
        "url": "https://example.com/search?q=lisbon+weather&result=1",
        "snippet": "Mock search result 1 for 'lisbon weather'.",
    }
    assert result["results"][1]["title"] == "Result 2: lisbon weather"

    capped = await tool.execute(query="lisbon", limit=10)
    assert len(capped["results"]) == 5


async def test_reminder_tool_returns_mocked_reminder() -> None:
    tool = ReminderTool()

    assert tool.name == "create_reminder"
    result = await tool.execute(
        title="Call mom",
        remind_at="2026-12-21T09:00:00Z",
    )

    UUID(result["id"])
    assert result | {"id": "ignored"} == {
        "id": "ignored",
        "title": "Call mom",
        "remind_at": "2026-12-21T09:00:00Z",
        "status": "scheduled",
    }


async def test_save_note_tool_returns_mocked_note() -> None:
    tool = SaveNoteTool()

    assert tool.name == "save_note"
    result = await tool.execute(title="Groceries", content="Milk and eggs")

    UUID(result["id"])
    assert result | {"id": "ignored"} == {
        "id": "ignored",
        "title": "Groceries",
        "content": "Milk and eggs",
        "status": "saved",
    }


def test_default_registry_contains_all_tools() -> None:
    registry = create_tool_registry()

    assert [
        definition["function"]["name"]
        for definition in registry.definitions()
    ] == [
        "get_weather",
        "calculate",
        "get_current_time",
        "web_search",
        "create_reminder",
        "save_note",
    ]
    for name in (
        "get_weather",
        "calculate",
        "get_current_time",
        "web_search",
        "create_reminder",
        "save_note",
    ):
        assert registry.get(name) is not None
