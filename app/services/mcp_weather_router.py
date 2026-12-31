import asyncio
import json
import logging
import re
from typing import Any

import httpx

from app.services.mcp_weather_service import (
    MCPWeatherServiceError,
    mcp_weather_service,
)


logger = logging.getLogger(__name__)


_LOCATION_PATTERN = re.compile(
    r"\b(?:in|at|near|for|of)\s+"
    r"([a-z][a-z.'-]*(?:\s+[a-z][a-z.'-]*)?)",
    re.IGNORECASE,
)
_CITY_BEFORE_WEATHER_PATTERN = re.compile(
    r"^(.{2,80}?)\s+(?:weather|temperature|temperatures|rain|rainy|"
    r"wind|windy|forecast|umbrella|jacket|aqi|air quality)\b",
    re.IGNORECASE,
)
_CITY_AFTER_CITY_PATTERN = re.compile(
    r"\b(?:city|place)\s+(?:of\s+)?([a-z][a-z.'-]*(?:\s+[a-z][a-z.'-]*)?)",
    re.IGNORECASE,
)
_FORECAST_PATTERN = re.compile(
    r"\b(?:forecast|tomorrow|tonight|coming days|upcoming days|this week|next week|"
    r"next\s+\d+\s*(?:days?|weeks?)|will\s+(?:it|there))\b",
    re.IGNORECASE,
)
_AQI_PATTERN = re.compile(
    r"\b(?:aqi|air quality|pollution|pollutant|smog|mask)\b",
    re.IGNORECASE,
)
_FAQ_PATTERN = re.compile(
    r"\b(?:faq|frequently asked|what can you do|how does this app|"
    r"how do i use|weather service|is this api free|api free|"
    r"api pricing|api cost|pricing|subscription)\b",
    re.IGNORECASE,
)
_CURRENT_PATTERN = re.compile(
    r"\b(?:weather|temperature|temperatures|rain(?:y|ing|fall)?|umbrella|"
    r"jacket|wind(?:y|s)?|sunny|hot|cold|snow(?:y|ing)?|storm(?:y|s)?|"
    r"cloud(?:y|s)?)\b",
    re.IGNORECASE,
)
_EXPLICIT_CURRENT_PATTERN = re.compile(
    r"\b(?:current(?:ly)?|now|today)\b",
    re.IGNORECASE,
)
_WEATHER_FORECAST_PHRASE_PATTERN = re.compile(
    r"\bweather\s+forecast\b",
    re.IGNORECASE,
)
_WEATHER_AND_FORECAST_PATTERN = re.compile(
    r"\bweather\s+(?:&|and)\s+forecast\b",
    re.IGNORECASE,
)
_WEATHER_FAQ_PATTERN = re.compile(
    r"\b(?:weather\s+faq|faq\s+weather)\b",
    re.IGNORECASE,
)
_DAYS_PATTERN = re.compile(
    r"\b(?:for\s+)?(\d+)\s*(?:days?|weeks?)\b",
    re.IGNORECASE,
)
_LOCATION_SUFFIXES = {
    "for",
    "days",
    "day",
    "weeks",
    "week",
    "weather",
    "forecast",
    "temperature",
    "temperatures",
    "right",
    "now",
    "today",
    "tomorrow",
    "tonight",
    "currently",
}


def _extract_city(query: str, resolved_city: str | None) -> str | None:
    match = _LOCATION_PATTERN.search(query)
    if match is not None:
        parts = match.group(1).split()
        while parts and parts[-1].casefold() in _LOCATION_SUFFIXES:
            parts.pop()
        if parts:
            return " ".join(parts)

    match = _CITY_BEFORE_WEATHER_PATTERN.search(query)
    if match is not None:
        city = match.group(1).strip(" ,.?!")
        first_word = city.casefold().split()[0] if city else ""
        if city and first_word not in {
            "what",
            "how",
            "is",
            "are",
            "will",
            "do",
            "does",
            "can",
            "should",
            "please",
        }:
            return city

    match = _CITY_AFTER_CITY_PATTERN.search(query)
    if match is not None:
        return match.group(1).strip()

    stripped = query.strip(" ,.?!")
    if re.fullmatch(r"[a-z][a-z.'-]*(?:\s+[a-z][a-z.'-]*)?", stripped, re.IGNORECASE):
        return stripped

    return resolved_city


def _extract_days(query: str) -> int:
    match = _DAYS_PATTERN.search(query)
    if match is None:
        return 3

    days = int(match.group(1))
    if "week" in match.group(0).casefold():
        days *= 7
    return max(1, min(days, 7))


def _format_current_weather(data: dict[str, Any]) -> str:
    city = data.get("city", "the requested city")
    parts = [
        f"Current weather in {city}",
        f"temperature {data.get('temperature', 'N/A')} C",
        f"feels like {data.get('feels_like', 'N/A')} C",
        f"humidity {data.get('humidity', 'N/A')}%",
        f"condition {data.get('description', 'N/A')}",
        f"wind speed {data.get('wind_speed', 'N/A')} km/h",
    ]
    return ", ".join(parts)


def _format_aqi(data: dict[str, Any]) -> str:
    city = data.get("city", "the requested city")
    parts = [
        f"AQI in {city}",
        f"AQI {data.get('aqi', 'N/A')}",
        f"dominant pollutant {data.get('dominant_pollutant', 'N/A')}",
    ]
    observed_at = data.get("observed_at")
    if observed_at:
        parts.append(f"observed at {observed_at}")
    return ", ".join(parts)


def _format_forecast(data: list[Any], city: str | None) -> str:
    location = city or "the requested city"
    days = []
    for item in data:
        if not isinstance(item, dict):
            continue
        days.append(
            "{}: max {} C, min {} C, condition {}, chance of rain {}%".format(
                item.get("date", "N/A"),
                item.get("max_temp_c", "N/A"),
                item.get("min_temp_c", "N/A"),
                item.get("condition", "N/A"),
                item.get("chance_of_rain", "N/A"),
            )
        )
    return f"Weather forecast for {location}: " + "; ".join(days)


def _format_mcp_result(result: Any, city: str | None = None) -> str:
    if isinstance(result, str):
        try:
            parsed = json.loads(result)
        except json.JSONDecodeError:
            return result
        return _format_mcp_result(parsed, city)
    if isinstance(result, dict):
        if "result" in result:
            return _format_mcp_result(result["result"], city)

        message = result.get("message")
        if isinstance(message, str):
            return message

        data = result.get("data")
        if isinstance(data, dict):
            if "temperature" in data:
                return _format_current_weather(data)
            if "aqi" in data:
                return _format_aqi(data)
            return ", ".join(
                f"{key}: {value}" for key, value in data.items()
            )
        if isinstance(data, list):
            return _format_forecast(data, city)

    return json.dumps(result, ensure_ascii=False)


class MCPWeatherRouter:
    @staticmethod
    def has_multiple_intents(query: str) -> bool:
        return len(MCPWeatherRouter.detect_intents(query)) > 1

    @staticmethod
    def detect_intents(query: str) -> set[str]:
        intents: set[str] = set()
        has_forecast = _FORECAST_PATTERN.search(query) is not None
        has_explicit_current = _EXPLICIT_CURRENT_PATTERN.search(query) is not None
        has_current = _CURRENT_PATTERN.search(query) is not None

        if has_current:
            if (
                _WEATHER_FAQ_PATTERN.search(query)
                and not has_explicit_current
                and not re.search(
                    r"\b(?:temperature|rain|umbrella|jacket|wind|sunny|hot|cold)\b",
                    query,
                    re.IGNORECASE,
                )
            ):
                has_current = False
            if (
                has_forecast
                and not has_explicit_current
                and _WEATHER_FORECAST_PHRASE_PATTERN.search(query)
                and not _WEATHER_AND_FORECAST_PATTERN.search(query)
            ):
                has_current = False
            if has_current:
                intents.add("current_weather")

        if _AQI_PATTERN.search(query):
            intents.add("air_quality")
        if has_forecast:
            intents.add("forecast")
        if _FAQ_PATTERN.search(query):
            intents.add("faq")

        if not intents:
            intents.add("current_weather")
        return intents

    @staticmethod
    def _faq_query(query: str) -> str:
        for segment in re.split(r"\?|(?<=\.)\s+", query):
            if _FAQ_PATTERN.search(segment):
                return segment.strip()
        return query

    async def route(
        self,
        query: str,
        resolved_city: str | None,
    ) -> str:
        city = _extract_city(query, resolved_city)
        intents = self.detect_intents(query)
        weather_intents = intents - {"faq"}

        logger.info(f"Detected intents: {intents}, resolved city: {resolved_city}, weather_intents: {weather_intents}, extracted city: {city}")   

        if weather_intents and not city:
            raise ValueError("City is required")

        calls: list[tuple[str, dict[str, Any]]] = []
        if "current_weather" in intents:
            calls.append(("get_mcp_weather", {"city": city}))
        if "air_quality" in intents:
            calls.append(("get_mcp_weather_aqi", {"city": city}))
        if "forecast" in intents:
            calls.append(
                (
                    "get_mcp_weather_forecast",
                    {"city": city, "days": _extract_days(query)},
                )
            )
        if "faq" in intents:
            calls.append(
                ("get_mcp_faq", {"query": self._faq_query(query)})
            )
        logger.info(f"Prepared calls: {calls}")

        responses = []
        successful_tools = []
        for tool_name, arguments in calls:
            try:
                result = await asyncio.to_thread(
                    mcp_weather_service.call_tool,
                    tool_name,
                    arguments,
                )
                logger.info(f"Result from {tool_name}: {result}")
                responses.append(_format_mcp_result(result, city))
                successful_tools.append(tool_name)
            except (
                MCPWeatherServiceError,
                httpx.HTTPError,
                json.JSONDecodeError,
            ) as exc:
                logger.warning(
                    "Skipping failed MCP tool %s: %s",
                    tool_name,
                    exc,
                )

        if not successful_tools:
            raise MCPWeatherServiceError(
                "All requested MCP weather tools failed"
            )

        return "\n\n".join(responses)
