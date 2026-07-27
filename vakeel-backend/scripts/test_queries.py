import asyncio
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings
from neo4j import AsyncGraphDatabase
import chromadb
from app.agents.runtime import run_research_agent

async def test_queries():
    settings = get_settings()
    neo4j_driver = AsyncGraphDatabase.driver(
        settings.NEO4J_URI,
        auth=(settings.NEO4J_USERNAME, settings.NEO4J_PASSWORD)
    )
    chroma_client = await chromadb.AsyncHttpClient(host=settings.CHROMA_HOST, port=settings.CHROMA_PORT)
    
    queries = [
        "Can family ties meet the requirements of a particular social group for asylum?",
        "Who bears the burden of proof for safe third country removals involving juveniles?",
        "What are the requirements for piercing the corporate veil in Delaware?",
    ]
    
    for q in queries:
        try:
            print(f"\n--- Query: {q} ---")
            state = await run_research_agent(
                query=q,
                firm_id="global",
                user_id=str(uuid.uuid4()),
                session_id=str(uuid.uuid4()),
                visa_category=None,
                neo4j_driver=neo4j_driver,
                chroma_client=chroma_client,
                settings=settings,
            )
            print(f"Confidence: {state.get('confidence')}")
            print(f"Query Type: {state.get('query_type')}")
            print(f"Integrity Notes: {state.get('freshness_warnings')}")
            print(f"Answer: {state.get('final_answer')[:100]}...")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_queries())
