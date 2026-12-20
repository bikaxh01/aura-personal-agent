from typing import Any

from app.tools.base import BaseTool


class WeatherTool(BaseTool):
    name: str = "get_weather"
    description: str = "Get the current weather for a city."
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "city": {
                "type": "string",
                "description": "City name, for example 'London' or 'Lisbon'.",
            }
        },
        "required": ["city"],
        "additionalProperties": False,
    }

    async def execute(self, city: str, **kwargs: Any) -> dict[str, Any]:
        # Mocked response until a real weather provider is wired in.
        return {
            "city": city,
            "temperature_c": 22,
            "condition": "Sunny",
            "humidity_percent": 45,
            "wind_kph": 10,
        }


w_tool = WeatherTool()
print(w_tool.get_definition())