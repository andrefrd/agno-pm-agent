import asyncio
from mcp.client.streamable_http import streamable_http_client
from mcp.client.session import ClientSession
from app.core.settings import settings
import json

async def main():
    async with streamable_http_client(url=settings.linear_mcp_url, headers={"Authorization": f"Bearer {settings.linear_api_key}"}) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            for t in tools.tools:
                if t.name == "save_issue":
                    print(json.dumps(t.inputSchema, indent=2))
                    break

asyncio.run(main())
