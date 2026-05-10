# openapi-mcp

This example exposes the same calculator operations as the direct FastMCP
prototype, but it starts from an OpenAPI document.

Instead of writing four `@mcp.tool()` functions, `server.py` defines four
OpenAPI `POST` operations:

- `add`
- `subtract`
- `multiply`
- `divide`

`FastMCP.from_openapi(...)` reads that OpenAPI spec and generates MCP tools for
those operations. The `httpx.MockTransport` keeps the example self-contained, so
there is no separate HTTP API process to start while learning.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
python server.py
```

The server uses stdio transport, just like the original calculator prototype.
