import asyncio
import json
import os
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from backend.app.config import DATA, DB_URL, ROOT


async def call(name, args):
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.server"],
        cwd=str(ROOT),
        env={
            "DATABASE_URL": DB_URL,
            "DATA_DIR": str(DATA),
            **{
                k: os.environ[k]
                for k in ("REFERENCE_DATE", "EMBEDDING_MODEL")
                if k in os.environ
            },
        },
    )
    async with (
        asyncio.timeout(45),
        stdio_client(params) as (reader, writer),
        ClientSession(reader, writer) as session,
    ):
        await session.initialize()
        names = [t.name for t in (await session.list_tools()).tools]
        if name not in names:
            raise ValueError("MCP tool unavailable")
        result = await session.call_tool(name, args)
        if result.isError:
            raise ValueError("MCP rejected tool arguments or execution")
        payload = result.structuredContent
        if payload is None:
            items = [json.loads(block.text) for block in result.content if block.type == "text"]
            payload = items[0] if name in ("calculate_customer_risk", "get_customer") else items
        return names, payload.get("result", payload) if isinstance(
            payload, dict
        ) else payload


if __name__ == "__main__":
    print(asyncio.run(call("calculate_customer_risk", {"customer_id": 1})))
