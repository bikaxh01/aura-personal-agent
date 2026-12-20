from typing import Any
from urllib.parse import quote_plus

from app.tools.base import BaseTool


class SearchTool(BaseTool):
    name: str = "web_search"
    description: str = "Search the web for a query and return mocked results."
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Search query.",
            },
            "limit": {
                "type": "integer",
                "description": "Maximum number of results to return (1-5).",
                "minimum": 1,
                "maximum": 5,
                "default": 3,
            },
        },
        "required": ["query"],
        "additionalProperties": False,
    }

    async def execute(
        self,
        query: str,
        limit: int = 3,
        **kwargs: Any,
    ) -> dict[str, Any]:
        # Mocked response until a real search provider is wired in.
        capped_limit = max(1, min(limit, 5))
        encoded_query = quote_plus(query)
        results = [
            {
                "title": f"Result {index}: {query}",
                "url": (
                    f"https://example.com/search?q={encoded_query}"
                    f"&result={index}"
                ),
                "snippet": f"Mock search result {index} for '{query}'.",
            }
            for index in range(1, 6)
        ]
        return {
            "query": query,
            "results": results[:capped_limit],
        }
