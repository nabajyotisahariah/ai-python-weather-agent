import sys
import os
import asyncio
from dotenv import load_dotenv

sys.path.append(os.getcwd())
load_dotenv()

from app.tools.crewai.weather_faq_tool import search_faq

def test():
    query = "Does the Weather Demo provide an SLA?"
    print(f"--- Testing search_faq ---")
    try:
        result1 = asyncio.run(search_faq.func(query))
        print(f"Result 1:\n{result1}\n")
    except Exception as e:
        print(f"Error: {e}\n")

if __name__ == "__main__":
    test()