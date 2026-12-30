from unittest.mock import AsyncMock

from app.tools.crewai import weather_tool


def test_get_weather_uses_weather_service(monkeypatch) -> None:
    get_current_weather = AsyncMock(
        return_value={
            "status": "success",
            "data": {
                "city": "Delhi",
                "temperature": "25",
                "feels_like": "27",
                "humidity": "60",
                "description": "Sunny",
                "wind_speed": "10",
            },
            "isCached": False,
        }
    )
    monkeypatch.setattr(
        weather_tool.weather_service,
        "get_current_weather",
        get_current_weather,
    )

    report = weather_tool.get_weather.run(city="Delhi")

    assert report == (
        "City: Delhi\n"
        "Temperature: 25°C\n"
        "Feels Like: 27°C\n"
        "Humidity: 60%\n"
        "Weather: Sunny\n"
        "Wind Speed: 10 km/h"
    )
    get_current_weather.assert_awaited_once_with("Delhi")
