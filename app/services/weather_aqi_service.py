from urllib.parse import quote

import httpx

from app.config import settings


class WeatherAQIServiceError(RuntimeError):
    pass


class WeatherAQIService:
    async def get_weather_aqi(self, city: str) -> dict[str, object]:
        city = city.strip()
        if not city:
            raise WeatherAQIServiceError("City name is required")

        if not settings.waqi_api_token:
            raise WeatherAQIServiceError("WAQI_API_TOKEN is not configured")

        url = f"{settings.waqi_api_url.rstrip('/')}/feed/{quote(city, safe='')}/"
        try:
            async with httpx.AsyncClient(
                timeout=settings.weather_timeout_seconds
            ) as client:
                response = await client.get(
                    url,
                    params={"token": settings.waqi_api_token},
                )
            response.raise_for_status()
            result = response.json()
        except httpx.HTTPError as exc:
            raise WeatherAQIServiceError("WAQI provider request failed") from exc
        except ValueError as exc:
            raise WeatherAQIServiceError(
                "WAQI provider returned invalid JSON"
            ) from exc

        if not isinstance(result, dict) or result.get("status") != "ok":
            raise WeatherAQIServiceError(
                "WAQI provider did not return air-quality data"
            )

        data = result.get("data")
        if not isinstance(data, dict) or data.get("aqi") is None:
            raise WeatherAQIServiceError(
                "WAQI provider response is missing the AQI value"
            )

        city_data = data.get("city")
        city_name = (
            city_data.get("name")
            if isinstance(city_data, dict) and city_data.get("name")
            else city
        )
        pollutant_readings = {}
        iaqi = data.get("iaqi")
        if isinstance(iaqi, dict):
            for key, measurement in iaqi.items():
                if isinstance(measurement, dict) and measurement.get("v") is not None:
                    pollutant_readings[key] = measurement["v"]

        time_data = data.get("time")
        observed_at = (
            time_data.get("s")
            if isinstance(time_data, dict) and time_data.get("s")
            else None
        )

        return {
            "status": "success",
            "data": {
                "city": city_name,
                "aqi": data["aqi"],
                "dominant_pollutant": data.get("dominentpol"),
                "pollutant_readings": pollutant_readings,
                "observed_at": observed_at,
            },
            "isCached": False,
        }
