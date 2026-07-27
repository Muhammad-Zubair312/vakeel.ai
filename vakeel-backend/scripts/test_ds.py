import asyncio
import sys
from pathlib import Path
from openai import AsyncOpenAI

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.config import get_settings

async def test():
    c = AsyncOpenAI(api_key=get_settings().DEEPSEEK_API_KEY, base_url='https://api.deepseek.com')
    print(await c.chat.completions.create(model='deepseek-chat', messages=[{'role': 'user', 'content': 'hi'}]))

asyncio.run(test())
