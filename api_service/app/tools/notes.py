from typing import Any
from uuid import uuid4

from app.tools.base import BaseTool


class SaveNoteTool(BaseTool):
    name: str = "save_note"
    description: str = "Save a note with a title and content (mocked)."
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "Short note title.",
            },
            "content": {
                "type": "string",
                "description": "Text content of the note.",
            },
        },
        "required": ["title", "content"],
        "additionalProperties": False,
    }

    async def execute(
        self,
        title: str,
        content: str,
        **kwargs: Any,
    ) -> dict[str, Any]:
        # Mocked response until note persistence is wired in.
        return {
            "id": str(uuid4()),
            "title": title,
            "content": content,
            "status": "saved",
        }
