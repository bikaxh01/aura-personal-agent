from typing import Any
from uuid import uuid4

from app.tools.base import BaseTool


class ReminderTool(BaseTool):
    name: str = "create_reminder"
    description: str = "Create a reminder for a title and date-time (mocked)."
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "What the reminder is for.",
            },
            "remind_at": {
                "type": "string",
                "format": "date-time",
                "description": "ISO 8601 date-time for the reminder.",
            },
        },
        "required": ["title", "remind_at"],
        "additionalProperties": False,
    }

    async def execute(
        self,
        title: str,
        remind_at: str,
        **kwargs: Any,
    ) -> dict[str, Any]:
        # Mocked response until reminder persistence is wired in.
        return {
            "id": str(uuid4()),
            "title": title,
            "remind_at": remind_at,
            "status": "scheduled",
        }
