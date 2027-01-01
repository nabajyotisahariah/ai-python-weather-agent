from crewai.tools import tool

from app.guardrails.input_guardrails import validate_query
from app.guardrails.tool_guardrails import validate_tool_call
from app.services.weather_faq_service import WeatherFAQService

weather_faq_service = WeatherFAQService()


@tool("search_faq")
async def search_faq(query: str) -> str:
    """
    Searches the Weather FAQ knowledge base using RAG and
    returns a concise answer based only on retrieved FAQ content.
    """

    validate_tool_call("search_faq", {"query": query})
    query = validate_query(query)
    return await weather_faq_service.get_weather_faq(query)

