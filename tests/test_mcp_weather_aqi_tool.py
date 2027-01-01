import asyncio
from unittest.mock import AsyncMock

from app.tools.mcp import weather_tools


def test_get_weather_aqi_uses_weather_aqi_service(monkeypatch) -> None:
    get_weather_aqi = AsyncMock(
        return_value={
            "status": "success",
            "data": {
                "city": "Delhi",
                "aqi": 142,
                "dominant_pollutant": "pm25",
                "pollutant_readings": {"pm25": 62},
                "observed_at": "2026-12-30 21:00:00",
            },
            "isCached": False,
        }
    )
    monkeypatch.setattr(
        weather_tools.weather_aqi_service,
        "get_weather_aqi",
        get_weather_aqi,
    )

    report = asyncio.run(weather_tools.get_mcp_weather_aqi("Delhi"))

    assert report["data"]["aqi"] == 142
    get_weather_aqi.assert_awaited_once_with("Delhi")
