from datetime import UTC, datetime
from typing import Any

from app.tools.base import BaseTool


class CurrentTimeTool(BaseTool):
    name: str = "get_current_time"
    description: str = "Get the current UTC date and time."
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {},
        "required": [],
        "additionalProperties": False,
    }

    async def execute(self, **kwargs: Any) -> dict[str, Any]:
        now = datetime.now(UTC)
        return {
            "timezone": "UTC",
            "iso": now.isoformat(),
            "date": now.date().isoformat(),
            "time": now.time().isoformat(),
        }
