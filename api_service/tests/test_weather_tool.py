from app.tools import WeatherTool


def test_weather_tool_definition() -> None:
    tool = WeatherTool()

    assert tool.name == "get_weather"
    assert tool.get_definition() == {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get the current weather for a city.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": (
                            "City name, for example 'London' or 'Lisbon'."
                        ),
                    }
                },
                "required": ["city"],
                "additionalProperties": False,
            },
        },
    }


async def test_weather_tool_returns_mocked_weather() -> None:
    tool = WeatherTool()

    result = await tool.execute(city="Lisbon")

    assert result == {
        "city": "Lisbon",
        "temperature_c": 22,
        "condition": "Sunny",
        "humidity_percent": 45,
        "wind_kph": 10,
    }
