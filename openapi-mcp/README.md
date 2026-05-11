# openapi-mcp

This example exposes the same calculator operations as the direct FastMCP
prototype, but it starts from a real HTTP API and its OpenAPI document.

There are two processes:

1. `api_server.py` runs a FastAPI calculator API on `http://127.0.0.1:8000`
2. `server.py` loads `http://127.0.0.1:8000/openapi.json` and converts the API
   into an MCP server with `FastMCP.from_openapi(...)`

## What This Demonstrates

`api_server.py` exposes:

- `GET /health`
- `GET /operations`
- `POST /add`
- `POST /subtract`
- `POST /multiply`
- `POST /divide`
- `GET /admin/stats`

`server.py` uses route maps:

```python
route_maps=[
    RouteMap(pattern=r"^/admin/.*", mcp_type=MCPType.EXCLUDE),
    RouteMap(methods=["GET"], pattern=r".*", mcp_type=MCPType.RESOURCE),
]
```

That means:

- `/admin/stats` is excluded from MCP entirely
- `GET` routes become MCP resources
- `POST` routes fall through to FastMCP's default mapping and become MCP tools

## Setup

Use Python 3.10 or newer. On this machine, `python3` may point to Apple's
Python 3.9, so `python3.14` is a safer choice if available.

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
python3.14 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Run the HTTP API

Start the real API in one terminal:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
source venv/bin/activate
uvicorn api_server:app --reload --port 8000
```

Check the OpenAPI document:

```bash
curl http://127.0.0.1:8000/openapi.json
```

Open the API docs in a browser:

```text
http://127.0.0.1:8000/docs
```

## Run the MCP Server

In a second terminal:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
source venv/bin/activate
python server.py
```

The MCP server uses stdio transport, so running it directly will wait for an MCP
client.

## Test with MCP Inspector

Keep the HTTP API running, then run:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
source venv/bin/activate
npx @modelcontextprotocol/inspector venv/bin/python server.py
```

Expected MCP components:

- Tools: `add`, `subtract`, `multiply`, `divide`
- Resources: `get_health`, `list_operations`
- Excluded: `get_admin_stats`

## VS Code Configuration

If you connect this MCP server from VS Code, the real HTTP API must already be
running before VS Code starts the MCP server.

Example `.vscode/mcp.json`:

```json
{
  "servers": {
    "openapi-calculator": {
      "type": "stdio",
      "command": "/Users/soumen-macmini/work/ai/mcp-py/openapi-mcp/venv/bin/python",
      "args": [
        "/Users/soumen-macmini/work/ai/mcp-py/openapi-mcp/server.py"
      ],
      "env": {
        "CALCULATOR_API_BASE_URL": "http://127.0.0.1:8000"
      }
    }
  }
}
```

Start the API first:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
source venv/bin/activate
uvicorn api_server:app --port 8000
```

Then start or reload the MCP server in VS Code.
