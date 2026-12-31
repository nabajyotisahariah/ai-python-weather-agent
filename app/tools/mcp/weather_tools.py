import logging

from app.services.weather_service import WeatherService
from app.services.weather_forecast_service import WeatherForecastService
from app.services.weather_aqi_service import WeatherAQIService
from app.services.weather_faq_service import WeatherFAQService
from app.guardrails.input_guardrails import validate_query
from app.guardrails.tool_guardrails import validate_tool_call
from app.schema.weather import AgentResponse

logger = logging.getLogger(__name__)

weather_service = WeatherService()
weather_forecast_service = WeatherForecastService()
weather_aqi_service = WeatherAQIService()
weather_faq_service = WeatherFAQService()

async def get_mcp_weather(city: str) -> AgentResponse:
    """
    Get current weather information for a city.

    Args:
        city: City name such as London, Delhi, New York or Tokyo.

    Returns:
        Current weather information.
    """

    logger.info(f"get_mcp_weather called with city={city}")

    validate_tool_call("get_weather", {"city": city})
    city = city.strip()

    if not city:
        raise ValueError("City is required")

    return await weather_service.get_current_weather(city)

async def get_mcp_weather_forecast(
    city: str,
    days: int = 3,
) -> AgentResponse:
    """
    Get weather forecast for a city.

    Args:
        city: City name such as London, Delhi, New York or Tokyo.
        days: Number of forecast days, from 1 to 7.

    Returns:
        Weather forecast information.
    """

    logger.info(f"get_mcp_weather_forecast called with city={city}, days={days}")

    validate_tool_call(
        "get_weather_forecast",
        {"city": city, "days": days},
    )
    city = city.strip()

    if not city:
        raise ValueError("City is required")

    if days < 1 or days > 7:
        raise ValueError("days must be between 1 and 7")

   
    return await weather_forecast_service.get_weather_forecast(city, days)

async def get_mcp_weather_aqi(city: str) -> AgentResponse:
    """
    Get the current air quality index and pollutant readings for a city.

    Args:
        city: City name such as London, Delhi, New York or Tokyo.

    Returns:
        Current air quality information.
    """

    logger.info(f"get_mcp_weather_aqi called with city={city}")

    validate_tool_call("get_weather_aqi", {"city": city})
    city = city.strip()

    if not city:
        raise ValueError("City is required")

    return await weather_aqi_service.get_weather_aqi(city)

async def get_mcp_faq(query: str) -> str:
    """
    Searches the Weather FAQ knowledge base using RAG and
    returns a concise answer based only on retrieved FAQ content.

    Args:
        query: The user's question about weather services or FAQs.

    Returns:
        A concise answer based on the FAQ content.
    """

    logger.info(f"get_mcp_faq called with query={query}")

    validate_tool_call("search_faq", {"query": query})
    query = validate_query(query)
    return await weather_faq_service.get_weather_faq(query)
