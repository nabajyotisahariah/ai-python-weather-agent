import asyncio
import json
import re
from typing import Any

from app.services.mcp_weather_service import mcp_weather_service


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
    r"\b(?:forecast|tomorrow|tonight|coming days|this week|next week|"
    r"next\s+\d+\s*(?:days?|weeks?)|will\s+(?:it|there))\b",
    re.IGNORECASE,
)
_AQI_PATTERN = re.compile(
    r"\b(?:aqi|air quality|pollution|pollutant|smog|mask)\b",
    re.IGNORECASE,
)
_FAQ_PATTERN = re.compile(
    r"\b(?:faq|frequently asked|what can you do|how does this app|"
    r"how do i use|weather service)\b",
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


def _format_mcp_result(result: Any) -> str:
    if isinstance(result, str):
        return result
    if isinstance(result, dict) and isinstance(result.get("message"), str):
        return result["message"]
    return json.dumps(result, ensure_ascii=False)


class MCPWeatherRouter:
    async def route(
        self,
        query: str,
        resolved_city: str | None,
    ) -> str:
        city = _extract_city(query, resolved_city)

        if _FAQ_PATTERN.search(query):
            tool_name = "get_mcp_faq"
            arguments = {"query": query}
        elif _AQI_PATTERN.search(query):
            tool_name = "get_mcp_weather_aqi"
            arguments = {"city": city}
        elif _FORECAST_PATTERN.search(query):
            tool_name = "get_mcp_weather_forecast"
            arguments = {"city": city, "days": _extract_days(query)}
        else:
            tool_name = "get_mcp_weather"
            arguments = {"city": city}

        if tool_name != "get_mcp_faq" and not city:
            raise ValueError("City is required")

        result = await asyncio.to_thread(
            mcp_weather_service.call_tool,
            tool_name,
            arguments,
        )
        return _format_mcp_result(result)
