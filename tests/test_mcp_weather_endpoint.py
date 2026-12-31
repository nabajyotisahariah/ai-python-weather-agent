import asyncio
import json
from unittest.mock import AsyncMock

from app.services.mcp_weather_service import (
    MCPWeatherService,
    MCPWeatherServiceError,
)
from app.services.mcp_weather_router import (
    MCPWeatherRouter,
    _format_mcp_result,
)
from app.services.weather_agent_service import WeatherAgentService


def test_mcp_weather_service_parses_structured_tool_result(
    monkeypatch,
) -> None:
    service = MCPWeatherService()

    class FakeResponse:
        headers = {"content-type": "application/json"}
        text = ""

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "jsonrpc": "2.0",
                "id": 2,
                "result": {
                    "structuredContent": {
                        "status": "success",
                        "data": {"city": "Delhi"},
                    }
                },
            }

    monkeypatch.setattr(
        service,
        "_post",
        lambda client, payload: FakeResponse().json(),
    )
    monkeypatch.setattr(service, "_request_id", 1)

    assert service.call_tool("get_weather", {"city": "Delhi"}) == {
        "status": "success",
        "data": {"city": "Delhi"},
    }


def test_format_mcp_result_unwraps_structured_result() -> None:
    result = {
        "result": "No relevant information found in the FAQ knowledge base."
    }

    assert _format_mcp_result(result) == (
        "No relevant information found in the FAQ knowledge base."
    )


def test_semantic_hitl_mcp_uses_direct_mcp_router(monkeypatch) -> None:
    async def run_test() -> None:
        service = WeatherAgentService()
        monkeypatch.setattr(
            service.crewai_orchestrator,
            "get_resolved_city",
            AsyncMock(side_effect=[None, "Delhi"]),
        )
        monkeypatch.setattr(
            service.mcp_weather_router,
            "route",
            AsyncMock(return_value="Delhi is 25 C"),
        )
        monkeypatch.setattr(
            service.crewai_orchestrator,
            "set_user_hitl",
            AsyncMock(),
        )
        monkeypatch.setattr(
            service,
            "_initialize_semantic_cache",
            AsyncMock(),
        )

        response = await service.process_weather_hitl_semantic_mcp(
            "What is temperature of Delhi?",
            session_id="weather-session-1234",
            user_id="default_user",
        )

        assert response.message == "Delhi is 25 C"
        service.mcp_weather_router.route.assert_awaited_once()

    asyncio.run(run_test())


def test_mcp_router_uses_mcp_tool_names(monkeypatch) -> None:
    async def run_test() -> None:
        router = MCPWeatherRouter()
        calls = []

        def fake_call_tool(name, arguments):
            calls.append((name, arguments))
            return {"message": "ok"}

        monkeypatch.setattr(
            "app.services.mcp_weather_router.mcp_weather_service.call_tool",
            fake_call_tool,
        )

        assert await router.route("What is the weather in Delhi?", None) == "ok"
        assert await router.route("Forecast for Delhi for 5 days?", None) == "ok"
        assert await router.route("AQI in Delhi?", None) == "ok"
        assert await router.route("What is the weather FAQ?", None) == "ok"

        assert [call[0] for call in calls] == [
            "get_mcp_weather",
            "get_mcp_weather_forecast",
            "get_mcp_weather_aqi",
            "get_mcp_faq",
        ]

    asyncio.run(run_test())


def test_mcp_router_calls_multiple_tools(monkeypatch) -> None:
    async def run_test() -> None:
        router = MCPWeatherRouter()
        calls = []

        def fake_call_tool(name, arguments):
            calls.append((name, arguments))
            return {"message": name}

        monkeypatch.setattr(
            "app.services.mcp_weather_router.mcp_weather_service.call_tool",
            fake_call_tool,
        )

        response = await router.route(
            "What is the current weather & AQI of Delhi, "
            "and what is the forecast for the upcoming days? "
            "Is this API free?",
            None,
        )

        assert [call[0] for call in calls] == [
            "get_mcp_weather",
            "get_mcp_weather_aqi",
            "get_mcp_weather_forecast",
            "get_mcp_faq",
        ]
        assert response == (
            "get_mcp_weather\n\nget_mcp_weather_aqi\n\n"
            "get_mcp_weather_forecast\n\nget_mcp_faq"
        )

    asyncio.run(run_test())


def test_mcp_router_skips_failed_tool_and_continues(monkeypatch) -> None:
    async def run_test() -> None:
        router = MCPWeatherRouter()
        calls = []

        def fake_call_tool(name, arguments):
            calls.append((name, arguments))
            if name == "get_mcp_weather_aqi":
                raise MCPWeatherServiceError(
                    "WAQI provider did not return air-quality data"
                )
            return {"message": name}

        monkeypatch.setattr(
            "app.services.mcp_weather_router.mcp_weather_service.call_tool",
            fake_call_tool,
        )

        response = await router.route(
            "What is the current weather, AQI, and forecast in Goa?",
            None,
        )

        assert [call[0] for call in calls] == [
            "get_mcp_weather",
            "get_mcp_weather_aqi",
            "get_mcp_weather_forecast",
        ]
        assert response == (
            "get_mcp_weather\n\nget_mcp_weather_forecast"
        )

    asyncio.run(run_test())


def test_mcp_router_formats_structured_current_weather(monkeypatch) -> None:
    async def run_test() -> None:
        router = MCPWeatherRouter()

        monkeypatch.setattr(
            "app.services.mcp_weather_router.mcp_weather_service.call_tool",
            lambda name, arguments: {
                "status": "success",
                "message": None,
                "data": {
                    "city": "Noida",
                    "temperature": 14.0,
                    "feels_like": 10.0,
                    "humidity": 49.0,
                    "description": "Smoky haze",
                    "wind_speed": 10.0,
                },
                "isCached": False,
            },
        )

        response = await router.route(
            "What is the temperature for Noida?",
            None,
        )

        assert response == (
            "Current weather in Noida, temperature 14.0 C, "
            "feels like 10.0 C, humidity 49.0%, condition Smoky haze, "
            "wind speed 10.0 km/h"
        )
        assert '\\"' not in response

    asyncio.run(run_test())


def test_mcp_router_parses_json_text_current_weather(monkeypatch) -> None:
    async def run_test() -> None:
        router = MCPWeatherRouter()
        json_text = (
            '{"status": "success", "message": null, "data": '
            '{"city": "Noida", "temperature": 14.0, '
            '"feels_like": 10.0, "humidity": 49.0, '
            '"description": "Smoky haze", "wind_speed": 10.0, '
            '"unavailable_fields": []}, "isCached": false, '
            '"cacheKey": null, "isSemanticCached": false}'
        )

        monkeypatch.setattr(
            "app.services.mcp_weather_router.mcp_weather_service.call_tool",
            lambda name, arguments: json_text,
        )

        response = await router.route(
            "What is the temperature for Noida?",
            None,
        )

        assert response == (
            "Current weather in Noida, temperature 14.0 C, "
            "feels like 10.0 C, humidity 49.0%, condition Smoky haze, "
            "wind speed 10.0 km/h"
        )
        assert '\\"' not in response

    asyncio.run(run_test())
