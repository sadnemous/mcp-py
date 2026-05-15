# openapi-mcp

This example exposes the same calculator operations as the direct FastMCP
prototype, but it starts from a real HTTP API and its OpenAPI document.

There are usually two processes:

1. `api_server.py` runs a FastAPI calculator API on `http://127.0.0.1:8000`
2. `server.py` loads `http://127.0.0.1:8000/openapi.json` and converts the API
   into an MCP server with `FastMCP.from_openapi(...)`

The MCP server can run with either stdio transport or Streamable HTTP transport.

The calculator HTTP routes keep their English paths, but the OpenAPI
`operation_id` values use Bengali arithmetic names. Those operation IDs become
the generated MCP tool names:

| Old operation | New MCP tool name |
|---------------|-------------------|
| `add` | `jog` |
| `subtract` | `biyog` |
| `multiply` | `customoperation` |
| `divide` | `bhag` |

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

## Setup with uv

If you prefer `uv`, create the virtual environment and install dependencies with:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
uv venv --python 3.14
source .venv/bin/activate
uv pip install -r requirements.txt
```

Then use `.venv/bin/python` in editor or MCP client configuration instead of
`venv/bin/python`.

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

## Run the MCP Server with stdio

In a second terminal:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
source venv/bin/activate
python server.py
```

The MCP server uses stdio transport, so running it directly will wait for an MCP
client.

## Run the MCP Server with Streamable HTTP

Keep the HTTP API running on port `8000`, then start the MCP server on a
different port:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
source venv/bin/activate
MCP_TRANSPORT=http MCP_HOST=127.0.0.1 MCP_PORT=9000 python server.py
```

FastMCP's `transport="http"` uses the Streamable HTTP MCP transport. The MCP
endpoint is:

```text
http://127.0.0.1:9000/mcp
```

Useful environment variables:

| Variable | Default | Meaning |
|----------|---------|---------|
| `CALCULATOR_API_BASE_URL` | `http://127.0.0.1:8000` | Real calculator API base URL |
| `MCP_TRANSPORT` | `stdio` | Use `stdio` or `http` |
| `MCP_HOST` | `127.0.0.1` | Host for Streamable HTTP MCP |
| `MCP_PORT` | `9000` | Port for Streamable HTTP MCP |

## Test with MCP Inspector

Keep the HTTP API running, then run:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
source venv/bin/activate
npx @modelcontextprotocol/inspector venv/bin/python server.py
```

Expected MCP components:

- Tools: `jog`, `biyog`, `customoperation`, `bhag`
- Resources: `get_health`, `list_operations`
- Excluded: `get_admin_stats`

## VS Code Configuration

If you connect this MCP server from VS Code, the real HTTP API must already be
running before VS Code starts the MCP server.

### stdio Example

Example `.vscode/mcp.json` for stdio:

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

### Streamable HTTP Example

Start both servers yourself:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
source venv/bin/activate
uvicorn api_server:app --port 8000
```

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
source venv/bin/activate
MCP_TRANSPORT=http MCP_PORT=9000 python server.py
```

Then configure VS Code to connect to the running MCP endpoint:

```json
{
  "servers": {
    "openapi-calculator-http": {
      "type": "http",
      "url": "http://127.0.0.1:9000/mcp"
    }
  }
}
```

Then start or reload the MCP server in VS Code.
