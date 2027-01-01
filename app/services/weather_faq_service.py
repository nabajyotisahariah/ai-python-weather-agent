import logging
from pathlib import Path

import httpx
from langchain_community.vectorstores import FAISS
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from app.cache.redis_cache import AsyncRedisCache
from app.config import settings


logger = logging.getLogger(__name__)


class WeatherFAQService:
    def __init__(self, cache: AsyncRedisCache | None = None) -> None:
        self.cache = cache or AsyncRedisCache()

    async def get_weather_faq(self, query: str) -> str:
        logger.info(">>>> SEARCH FAQ CALLED WITH query=%s", query)

        cache_key = f"weather:faq:{query.strip().casefold()}"
        cached_data = await self.cache.get(cache_key)
        if cached_data and "answer" in cached_data:
            logger.info("Returning cached FAQ answer.")
            return cached_data["answer"]

        try:
            embeddings = OpenAIEmbeddings(
                model="text-embedding-3-small",
                openai_api_key=settings.openai_api_key,
                http_client=httpx.Client(timeout=settings.weather_timeout_seconds),
            )

            save_path = Path(settings.data_dir) / "faiss_index"
            if not save_path.exists():
                return "FAQ Knowledge base is currently unavailable."

            vectorstore = FAISS.load_local(
                str(save_path),
                embeddings,
                allow_dangerous_deserialization=True,
            )

            results = vectorstore.similarity_search_with_score(query, k=3)
            for i, (doc, score) in enumerate(results, start=1):
                logger.info(
                    "FAQ Result %s: score=%.4f, content=%s",
                    i,
                    score,
                    doc.page_content[:200],
                )

            docs = [doc for doc, score in results if score < 0.8]
            if not docs:
                answer = "No relevant information found in the FAQ knowledge base."
                await self.cache.set(cache_key, {"answer": answer})
                return answer

            context = "\n\n".join(
                f"--- FAQ Excerpt {i + 1} ---\n{doc.page_content}"
                for i, doc in enumerate(docs)
            )

            llm = ChatOpenAI(
                model="gpt-4o-mini",
                temperature=0,
                openai_api_key=settings.openai_api_key,
                http_async_client=httpx.AsyncClient(
                    timeout=settings.weather_timeout_seconds
                ),
            )

            prompt = f"""
            You are a Weather FAQ assistant.

            Answer the user's question using ONLY the information
            provided in the FAQ context below.

            If the answer cannot be found in the context, say:
            "I couldn't find this information in the Weather FAQ."

            Do not invent or assume information.

            Keep the answer concise and within 100 words.

            User Question:
            {query}

            FAQ Context:
            {context}
            """

            response = await llm.ainvoke(prompt)
            answer = response.content.strip()
            await self.cache.set(cache_key, {"answer": answer})
            return answer

        except Exception as exc:
            logger.error("Error searching FAQ: %s", exc, exc_info=True)
            return f"Error searching FAQ knowledge base: {exc}"

    async def get_mcp_faq(self, query: str) -> str:
        return await self.get_weather_faq(query)


weather_faq_service = WeatherFAQService()
