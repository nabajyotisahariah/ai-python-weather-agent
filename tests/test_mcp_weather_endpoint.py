import asyncio
import json
from unittest.mock import AsyncMock

from app.services.mcp_weather_service import MCPWeatherService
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


def test_semantic_hitl_mcp_uses_mcp_orchestrator(monkeypatch) -> None:
    async def run_test() -> None:
        service = WeatherAgentService()
        monkeypatch.setattr(
            service.crewai_orchestrator,
            "get_resolved_city",
            AsyncMock(side_effect=[None, "Delhi"]),
        )
        monkeypatch.setattr(
            service.crewai_orchestrator,
            "run_weather_orchestrator_hitl_mcp",
            AsyncMock(
                return_value=("Delhi is 25 C", "mcp-cache-key", False)
            ),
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
        service.crewai_orchestrator.run_weather_orchestrator_hitl_mcp.assert_awaited_once()

    asyncio.run(run_test())
