import asyncio

from crewai.tools import tool

from app.guardrails.tool_guardrails import validate_tool_call
from app.services.weather_service import WeatherService


weather_service = WeatherService()


def _format_weather_response(response: object) -> str:
    if not isinstance(response, dict):
        raise RuntimeError("Weather service returned invalid data")

    data = response.get("data")
    if not isinstance(data, dict):
        raise RuntimeError("Weather service returned invalid data")

    return (
        f"City: {data['city']}\n"
        f"Temperature: {data['temperature']}°C\n"
        f"Feels Like: {data['feels_like']}°C\n"
        f"Humidity: {data['humidity']}%\n"
        f"Weather: {data['description']}\n"
        f"Wind Speed: {data['wind_speed']} km/h"
    )


@tool("get_weather")
def get_weather(city: str) -> str:
    """
    Get the current weather information for a city.
    """

    validate_tool_call("get_weather", {"city": city})
    response = asyncio.run(weather_service.get_current_weather(city))
    return _format_weather_response(response)
