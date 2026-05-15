from __future__ import annotations

import os
import sys

import httpx
from fastmcp import FastMCP
from fastmcp.server.providers.openapi import MCPType, RouteMap


API_BASE_URL = os.getenv("CALCULATOR_API_BASE_URL", "http://127.0.0.1:8000")
MCP_TRANSPORT = os.getenv("MCP_TRANSPORT", "stdio")
MCP_HOST = os.getenv("MCP_HOST", "127.0.0.1")
MCP_PORT = int(os.getenv("MCP_PORT", "9000"))


def load_openapi_spec(base_url: str) -> dict:
    try:
        response = httpx.get(f"{base_url}/openapi.json", timeout=5.0)
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as exc:
        print(
            "Could not load the calculator OpenAPI spec.\n"
            f"Expected the HTTP API to be running at: {base_url}\n"
            "Start it with: uvicorn api_server:app --reload --port 8000\n"
            f"Original error: {exc}",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc


client = httpx.AsyncClient(base_url=API_BASE_URL)
openapi_spec = load_openapi_spec(API_BASE_URL)

mcp = FastMCP.from_openapi(
    openapi_spec=openapi_spec,
    client=client,
    name="openapi-calculator",
    route_maps=[
        RouteMap(pattern=r"^/admin/.*", mcp_type=MCPType.EXCLUDE),
        RouteMap(methods=["GET"], pattern=r".*", mcp_type=MCPType.RESOURCE),
    ],
)


if __name__ == "__main__":
    if MCP_TRANSPORT == "http":
        mcp.run(transport="http", host=MCP_HOST, port=MCP_PORT)
    elif MCP_TRANSPORT == "stdio":
        mcp.run(transport="stdio")
    else:
        print(
            "Unsupported MCP_TRANSPORT value. Use 'stdio' or 'http'.",
            file=sys.stderr,
        )
        raise SystemExit(1)
