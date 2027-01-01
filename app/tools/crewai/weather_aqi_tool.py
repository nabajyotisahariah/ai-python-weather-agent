from crewai.tools import tool

from app.guardrails.input_guardrails import validate_query
from app.guardrails.tool_guardrails import validate_tool_call
from app.services.weather_aqi_service import (
    WeatherAQIService,
    WeatherAQIServiceError,
)

weather_aqi_service = WeatherAQIService()


async def fetch_air_quality(city: str) -> str:
    city = validate_query(city)
    validate_tool_call("get_air_quality", {"city": city})

    result = await weather_aqi_service.get_weather_aqi(city)
    data = result.get("data")
    if not isinstance(data, dict):
        raise WeatherAQIServiceError(
            "AQI service response is missing the data object"
        )

    city_name = data.get("city", city)
    report = [
        f"City: {city_name}",
        f"Air Quality Index (AQI): {data['aqi']}",
    ]

    dominant_pollutant = data.get("dominant_pollutant")
    if dominant_pollutant:
        report.append(f"Dominant pollutant: {dominant_pollutant}")

    pollutant_readings = data.get("pollutant_readings")
    if isinstance(pollutant_readings, dict):
        pollutant_names = {
            "pm25": "PM2.5",
            "pm10": "PM10",
            "o3": "Ozone",
            "no2": "Nitrogen dioxide",
            "so2": "Sulfur dioxide",
            "co": "Carbon monoxide",
        }
        for key, label in pollutant_names.items():
            reading = pollutant_readings.get(key)
            if reading is not None:
                report.append(f"{label}: {reading}")

    observed_at = data.get("observed_at")
    if observed_at:
        report.append(f"Observed at: {observed_at}")

    return "\n".join(report)


@tool("get_air_quality")
def get_air_quality(city: str) -> str:
    """Get the current air quality index and available pollutant readings for a city."""
    return fetch_air_quality(city)
