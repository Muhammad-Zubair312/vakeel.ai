import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings
from neo4j import AsyncGraphDatabase

async def main():
    settings = get_settings()
    driver = AsyncGraphDatabase.driver(
        settings.NEO4J_URI,
        auth=(settings.NEO4J_USERNAME, settings.NEO4J_PASSWORD)
    )
    async with driver.session() as session:
        result = await session.run(
            "MATCH (n)-[r:SUPERSEDED_BY|OVERTURNS]->(m) RETURN n.name as src, type(r) as rel, m.name as dst"
        )
        records = [dict(record) async for record in result]
        print(records)
    await driver.close()

if __name__ == "__main__":
    asyncio.run(main())
