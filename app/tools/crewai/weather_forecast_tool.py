import asyncio

from crewai.tools import tool

from app.guardrails.tool_guardrails import validate_tool_call
from app.services.weather_forecast_service import WeatherForecastService


weather_forecast_service = WeatherForecastService()


def _format_forecast_response(response: object) -> str:
    if not isinstance(response, dict):
        raise RuntimeError("Weather forecast service returned invalid data")

    data = response.get("data")
    if not isinstance(data, list):
        raise RuntimeError("Weather forecast service returned invalid data")

    forecasts = []
    for item in data:
        if not isinstance(item, dict):
            raise RuntimeError("Weather forecast service returned invalid data")

        condition = item.get("condition") or "Unknown"
        forecasts.append(
            f"Date: {item.get('date')}, "
            f"Max Temp: {item.get('max_temp_c')}°C, "
            f"Min Temp: {item.get('min_temp_c')}°C, "
            f"Condition: {condition}"
        )

    return "\n".join(forecasts)


@tool("get_weather_forecast")
def get_weather_forecast(city: str, days: int = 7) -> str:
    """
    Get the weather forecast information for a city for a given number of days.
    """

    validate_tool_call(
        "get_weather_forecast",
        {"city": city, "days": days},
    )
    response = asyncio.run(
        weather_forecast_service.get_weather_forecast(city, days)
    )
    return _format_forecast_response(response)
