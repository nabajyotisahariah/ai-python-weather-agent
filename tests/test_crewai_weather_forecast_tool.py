from unittest.mock import AsyncMock

from app.tools.crewai import weather_forecast_tool


def test_get_weather_forecast_uses_weather_forecast_service(monkeypatch) -> None:
    get_weather_forecast = AsyncMock(
        return_value={
            "status": "success",
            "data": [
                {
                    "date": "2026-12-29",
                    "max_temp_c": "28",
                    "min_temp_c": "18",
                    "condition": "Sunny",
                }
            ],
            "isCached": False,
        }
    )
    monkeypatch.setattr(
        weather_forecast_tool.weather_forecast_service,
        "get_weather_forecast",
        get_weather_forecast,
    )

    report = weather_forecast_tool.get_weather_forecast.run(
        city="Delhi",
        days=3,
    )

    assert report == (
        "Date: 2026-12-29, Max Temp: 28°C, "
        "Min Temp: 18°C, Condition: Sunny"
    )
    get_weather_forecast.assert_awaited_once_with("Delhi", 3)
