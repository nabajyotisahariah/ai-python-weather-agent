import asyncio
from unittest.mock import AsyncMock

import pytest

from app.agents.crewai.weather_aqi_agent import build_weather_aqi_crew
from app.config import settings
from app.orchestrator.crewai.agents import create_weather_orchestrator
from app.orchestrator.crewai import tools as crewai_tools
from app.services.weather_aqi_service import WeatherAQIServiceError
from app.tools.crewai import weather_aqi_tool


def test_waqi_tool_formats_provider_data(monkeypatch: pytest.MonkeyPatch) -> None:
    get_weather_aqi = AsyncMock(
        return_value={
            "status": "success",
            "data": {
                "city": "Delhi",
                "aqi": 82,
                "dominant_pollutant": "pm25",
                "pollutant_readings": {"pm25": 82.0, "pm10": 41},
                "observed_at": "2026-10-25 10:00:00",
            },
            "isCached": False,
        }
    )
    monkeypatch.setattr(
        weather_aqi_tool.weather_aqi_service,
        "get_weather_aqi",
        get_weather_aqi,
    )

    report = asyncio.run(weather_aqi_tool.fetch_air_quality("New Delhi"))

    assert report == (
        "City: Delhi\n"
        "Air Quality Index (AQI): 82\n"
        "Dominant pollutant: pm25\n"
        "PM2.5: 82.0\n"
        "PM10: 41\n"
        "Observed at: 2026-10-25 10:00:00"
    )
    get_weather_aqi.assert_awaited_once_with("New Delhi")


def test_waqi_tool_requires_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "waqi_api_token", None)

    with pytest.raises(RuntimeError, match="WAQI_API_TOKEN is not configured"):
        asyncio.run(weather_aqi_tool.fetch_air_quality("Delhi"))


def test_waqi_tool_rejects_provider_error(monkeypatch: pytest.MonkeyPatch) -> None:
    get_weather_aqi = AsyncMock(
        side_effect=WeatherAQIServiceError(
            "WAQI provider did not return air-quality data"
        )
    )
    monkeypatch.setattr(
        weather_aqi_tool.weather_aqi_service,
        "get_weather_aqi",
        get_weather_aqi,
    )

    with pytest.raises(RuntimeError, match="did not return air-quality data"):
        asyncio.run(weather_aqi_tool.fetch_air_quality("Delhi"))


def test_aqi_specialist_is_registered_with_agent_orchestrator() -> None:
    resolved_cities: list[str] = []
    orchestrator = create_weather_orchestrator(resolved_cities.append)
    aqi_crew = build_weather_aqi_crew("Delhi")

    assert "get_air_quality" in {tool.name for tool in orchestrator.tools}
    assert aqi_crew.tasks[0].agent.tools[0].name == "get_air_quality"


def test_hitl_aqi_tool_remembers_resolved_city(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    resolved_cities: list[str] = []
    monkeypatch.setattr(
        crewai_tools,
        "run_air_quality_agent",
        lambda city: f"AQI report for {city}",
    )

    result = crewai_tools._get_air_quality("Noida", resolved_cities.append)

    assert result == "AQI report for Noida"
    assert resolved_cities == ["Noida"]
