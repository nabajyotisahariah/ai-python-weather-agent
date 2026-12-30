import json
import logging
from threading import RLock
from typing import Any

import httpx

from app.config import settings
from app.guardrails.tool_guardrails import validate_tool_call


logger = logging.getLogger(__name__)


class MCPWeatherServiceError(RuntimeError):
    pass


class MCPWeatherService:
    def __init__(self) -> None:
        self.url = settings.mcp_server_url
        self.timeout = settings.weather_timeout_seconds
        self._request_id = 0
        self._session_id: str | None = None
        self._lock = RLock()

    def _headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": "2025-06-18",
        }
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        return headers

    def _next_request_id(self) -> int:
        self._request_id += 1
        return self._request_id

    @staticmethod
    def _parse_response(response: httpx.Response) -> dict[str, Any]:
        content_type = response.headers.get("content-type", "")
        if "text/event-stream" in content_type:
            for line in response.text.splitlines():
                if line.startswith("data:"):
                    payload = line[len("data:"):].strip()
                    if payload:
                        return json.loads(payload)
            raise MCPWeatherServiceError("MCP returned an empty SSE response")

        return response.json()

    def _post(self, client: httpx.Client, payload: dict[str, Any]) -> dict[str, Any]:
        response = client.post(
            self.url,
            headers=self._headers(),
            json=payload,
        )
        response.raise_for_status()

        session_id = response.headers.get("mcp-session-id")
        if session_id:
            self._session_id = session_id

        result = self._parse_response(response)
        if "error" in result:
            raise MCPWeatherServiceError(str(result["error"]))
        return result

    def initialize(self) -> None:
        with self._lock:
            with httpx.Client(timeout=self.timeout) as client:
                self._post(
                    client,
                    {
                        "jsonrpc": "2.0",
                        "id": self._next_request_id(),
                        "method": "initialize",
                        "params": {
                            "protocolVersion": "2025-06-18",
                            "capabilities": {},
                            "clientInfo": {
                                "name": "weather-agent-api",
                                "version": "1.0.0",
                            },
                        },
                    },
                )

    def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        with self._lock:
            with httpx.Client(timeout=self.timeout) as client:
                if self._request_id == 0:
                    self.initialize()

                response = self._post(
                    client,
                    {
                        "jsonrpc": "2.0",
                        "id": self._next_request_id(),
                        "method": "tools/call",
                        "params": {
                            "name": name,
                            "arguments": arguments,
                        },
                    },
                )

        result = response.get("result", {})
        if result.get("isError"):
            content = result.get("content", [])
            if content:
                raise MCPWeatherServiceError(str(content[0].get("text", "MCP tool failed")))
            raise MCPWeatherServiceError("MCP tool failed")

        if "structuredContent" in result:
            return result["structuredContent"]

        content = result.get("content", [])
        if content:
            return content[0].get("text")
        return result


mcp_weather_service = MCPWeatherService()
