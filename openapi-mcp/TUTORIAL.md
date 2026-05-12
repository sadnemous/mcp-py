# OpenAPI MCP Tutorial - Real HTTP API to MCP Server

## Table of Contents

1. [What You Are Building](#1-what-you-are-building)
2. [The Big Idea](#2-the-big-idea)
3. [Project Files](#3-project-files)
4. [Build the Real HTTP API](#4-build-the-real-http-api)
5. [Convert OpenAPI to MCP](#5-convert-openapi-to-mcp)
6. [Route Maps](#6-route-maps)
7. [Run Everything](#7-run-everything)
8. [Test with MCP Inspector](#8-test-with-mcp-inspector)
9. [Run with Streamable HTTP](#9-run-with-streamable-http)
10. [VS Code Setup](#10-vs-code-setup)
11. [Compare with Direct FastMCP](#11-compare-with-direct-fastmcp)
12. [Questions to Explore Next](#12-questions-to-explore-next)

---

## 1. What You Are Building

This example turns a real HTTP API into an MCP server.

The direct FastMCP example in `using-fastmcp` starts with Python functions:

```python
@mcp.tool()
def add(a: float, b: float) -> float:
    return a + b
```

This OpenAPI example starts with an HTTP API:

```text
POST /add
POST /subtract
POST /multiply
POST /divide
GET  /health
GET  /operations
GET  /admin/stats
```

FastAPI automatically publishes an OpenAPI spec at:

```text
http://127.0.0.1:8000/openapi.json
```

Then `server.py` loads that OpenAPI spec and asks FastMCP to generate MCP
components from it.

The HTTP paths stay in English, but the OpenAPI operation IDs use Bengali
arithmetic names. Those operation IDs become the MCP tool names:

| Old operation | New MCP tool name |
|---------------|-------------------|
| `add` | `jog` |
| `subtract` | `biyog` |
| `multiply` | `customoperation` |
| `divide` | `bhag` |

---

## 2. The Big Idea

The architecture has two processes:

```text
Process 1: FastAPI HTTP API
  api_server.py
  http://127.0.0.1:8000
  /openapi.json

Process 2: MCP server
  server.py
  stdio or Streamable HTTP transport
  FastMCP.from_openapi(...)
```

The MCP server is a bridge:

```text
MCP client
   |
   | tools/call jog { "a": 2, "b": 3 }
   v
FastMCP-generated MCP tool
   |
   | POST http://127.0.0.1:8000/add
   v
FastAPI calculator API
   |
   | { "result": 5 }
   v
MCP client
```

With this style, the source of truth for available operations is the HTTP API's
OpenAPI document.

There are two different HTTP ideas in this example:

| HTTP Piece | Port | Purpose |
|------------|------|---------|
| Calculator API | `8000` | The real FastAPI service with `/openapi.json` |
| MCP Streamable HTTP server | `9000` | The MCP endpoint clients connect to at `/mcp` |

The MCP server reads the calculator API's OpenAPI spec, then serves MCP over
either stdio or Streamable HTTP.

---

## 3. Project Files

```text
openapi-mcp/
├── api_server.py      # Real FastAPI HTTP API
├── server.py          # MCP server generated from OpenAPI
├── requirements.txt   # Dependencies
├── README.md          # Quick start and VS Code config
└── TUTORIAL.md        # This tutorial
```

Install dependencies:

Use Python 3.10 or newer. On this machine, `python3.14` is available and works
with the current `fastmcp` package.

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
python3.14 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Or use `uv`:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
uv venv --python 3.14
source .venv/bin/activate
uv pip install -r requirements.txt
```

`requirements.txt` contains:

```text
fastapi
fastmcp
httpx
uvicorn
```

---

## 4. Build the Real HTTP API

`api_server.py` creates a normal FastAPI app:

```python
app = FastAPI(
    title="Calculator API",
    version="1.0.0",
    description="A small real HTTP API used to demonstrate OpenAPI-backed MCP.",
)
```

The request model is:

```python
class CalculationInput(BaseModel):
    a: float = Field(description="The first number.")
    b: float = Field(description="The second number.")
```

That model becomes JSON Schema in OpenAPI. FastMCP later uses that schema to
understand MCP tool input.

The calculator endpoints are ordinary HTTP routes:

```python
@app.post("/add", tags=["calculator"], operation_id="jog")
def add(input: CalculationInput) -> CalculationResult:
    """Add two numbers."""
    return CalculationResult(result=input.a + input.b)
```

Important details:

- The route is `POST /add`
- The OpenAPI operation id is `jog`
- The request body is `CalculationInput`
- The response body is `CalculationResult`

FastMCP uses the OpenAPI operation id as the default MCP component name.

The API also includes metadata routes:

```python
@app.get("/health", tags=["metadata"], operation_id="get_health")
def get_health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/operations", tags=["metadata"], operation_id="list_operations")
def list_operations() -> list[Operation]:
    return OPERATIONS
```

These are `GET` routes, so this example maps them to MCP resources.

Finally, the API includes an internal admin route:

```python
@app.get("/admin/stats", tags=["admin"], operation_id="get_admin_stats")
def get_admin_stats() -> AdminStats:
    return AdminStats(request_count=42, status="internal")
```

This route exists in the HTTP API, but we intentionally exclude it from MCP.

---

## 5. Convert OpenAPI to MCP

`server.py` first decides where the API is running:

```python
API_BASE_URL = os.getenv("CALCULATOR_API_BASE_URL", "http://127.0.0.1:8000")
```

Then it loads the OpenAPI document:

```python
def load_openapi_spec(base_url: str) -> dict:
    response = httpx.get(f"{base_url}/openapi.json", timeout=5.0)
    response.raise_for_status()
    return response.json()
```

This means the HTTP API must already be running before the MCP server starts.

Next it creates an HTTP client:

```python
client = httpx.AsyncClient(base_url=API_BASE_URL)
```

That client is what generated MCP tools and resources use at runtime.

Finally, FastMCP creates the server:

```python
mcp = FastMCP.from_openapi(
    openapi_spec=openapi_spec,
    client=client,
    name="openapi-calculator",
    route_maps=[
        RouteMap(pattern=r"^/admin/.*", mcp_type=MCPType.EXCLUDE),
        RouteMap(methods=["GET"], pattern=r".*", mcp_type=MCPType.RESOURCE),
    ],
)
```

The MCP server can run in two transport modes:

```python
MCP_TRANSPORT = os.getenv("MCP_TRANSPORT", "stdio")
MCP_HOST = os.getenv("MCP_HOST", "127.0.0.1")
MCP_PORT = int(os.getenv("MCP_PORT", "9000"))
```

```python
if MCP_TRANSPORT == "http":
    mcp.run(transport="http", host=MCP_HOST, port=MCP_PORT)
elif MCP_TRANSPORT == "stdio":
    mcp.run(transport="stdio")
```

In FastMCP, `transport="http"` means Streamable HTTP. It starts a long-running
HTTP MCP server, usually reachable at `/mcp`.

---

## 6. Route Maps

By default, FastMCP converts every OpenAPI endpoint into an MCP tool.

Route maps let you change that.

This example uses:

```python
route_maps=[
    RouteMap(pattern=r"^/admin/.*", mcp_type=MCPType.EXCLUDE),
    RouteMap(methods=["GET"], pattern=r".*", mcp_type=MCPType.RESOURCE),
]
```

FastMCP checks route maps in order.

### Rule 1: Exclude Admin Routes

```python
RouteMap(pattern=r"^/admin/.*", mcp_type=MCPType.EXCLUDE)
```

This matches:

```text
/admin/stats
```

The route is not exposed through MCP at all. It should not appear as a tool,
resource, or resource template.

This is useful for:

- internal endpoints
- dangerous admin operations
- routes not meant for LLM use
- implementation details

### Rule 2: Convert GET Routes to Resources

```python
RouteMap(methods=["GET"], pattern=r".*", mcp_type=MCPType.RESOURCE)
```

This matches:

```text
GET /health
GET /operations
```

Those routes become MCP resources instead of tools.

Conceptually:

- Tools are actions
- Resources are readable context

So this split feels natural:

| HTTP Route | MCP Mapping |
|------------|-------------|
| `GET /health` | Resource |
| `GET /operations` | Resource |
| `POST /add` | Tool named `jog` |
| `POST /subtract` | Tool named `biyog` |
| `POST /multiply` | Tool named `customoperation` |
| `POST /divide` | Tool named `bhag` |
| `GET /admin/stats` | Excluded |

### Why POST Routes Still Become Tools

There is no custom route map for `POST`.

After your custom maps run, FastMCP applies its default mapping:

```python
RouteMap(mcp_type=MCPType.TOOL)
```

So the calculator `POST` routes become tools.

---

## 7. Run Everything

Terminal 1: start the HTTP API.

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
source venv/bin/activate
uvicorn api_server:app --reload --port 8000
```

Check the API:

```bash
curl http://127.0.0.1:8000/health
```

Expected:

```json
{"status":"ok"}
```

Try a calculator call:

```bash
curl -X POST http://127.0.0.1:8000/add \
  -H "Content-Type: application/json" \
  -d '{"a":2,"b":3}'
```

Expected:

```json
{"result":5}
```

Terminal 2: start the MCP server with stdio.

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
source venv/bin/activate
python server.py
```

It will wait for MCP JSON-RPC messages on stdin.

For Streamable HTTP, keep the calculator API running and start the MCP server on
another port:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
source venv/bin/activate
MCP_TRANSPORT=http MCP_HOST=127.0.0.1 MCP_PORT=9000 python server.py
```

The MCP endpoint is:

```text
http://127.0.0.1:9000/mcp
```

---

## 8. Test with MCP Inspector

Keep the HTTP API running.

Then start Inspector:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
source venv/bin/activate
npx @modelcontextprotocol/inspector venv/bin/python server.py
```

Expected MCP tools:

- `jog`
- `biyog`
- `customoperation`
- `bhag`

Expected MCP resources:

- `get_health`
- `list_operations`

Expected excluded operation:

- `get_admin_stats`

Try calling the `jog` tool with the same direct JSON body used by the HTTP API:

```json
{
  "a": 2,
  "b": 3
}
```

---

## 9. Run with Streamable HTTP

Streamable HTTP is useful when you want the MCP server to be a long-running web
service instead of a process launched by each client.

Start the calculator API:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
source venv/bin/activate
uvicorn api_server:app --port 8000
```

Start the MCP server:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
source venv/bin/activate
MCP_TRANSPORT=http MCP_PORT=9000 python server.py
```

You now have:

```text
Calculator API:  http://127.0.0.1:8000
OpenAPI spec:    http://127.0.0.1:8000/openapi.json
MCP endpoint:    http://127.0.0.1:9000/mcp
```

You can connect a Streamable HTTP MCP client to:

```text
http://127.0.0.1:9000/mcp
```

This is different from stdio:

| Transport | Who starts the MCP server? | Best for |
|-----------|-----------------------------|----------|
| stdio | The MCP client starts `python server.py` | local desktop clients |
| Streamable HTTP | You start `server.py` as a web service | network clients and shared services |

---

## 10. VS Code Setup

VS Code can start the MCP server, but it will not automatically start this
example's HTTP API unless you configure a separate task or run it yourself.

Start the API first:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
source venv/bin/activate
uvicorn api_server:app --port 8000
```

Then use a VS Code MCP config for stdio:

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

For Streamable HTTP, start both servers yourself:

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

Then configure VS Code to connect to the running endpoint:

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

If the API is not running, `server.py` exits with a clear error that it could
not load `/openapi.json`.

---

## 11. Compare with Direct FastMCP

| Question | `using-fastmcp` | `openapi-mcp` |
|----------|-----------------|---------------|
| Source of truth | Python tool functions | HTTP API and OpenAPI spec |
| Input schema | Python type hints | OpenAPI JSON Schema |
| Tool descriptions | Python docstrings | OpenAPI summary/description |
| Runtime execution | Python function call | HTTP request |
| Good for | Purpose-built MCP tools | Wrapping existing APIs |
| Main design risk | Too much custom MCP glue | Exposing too much API surface |

OpenAPI-backed MCP is powerful, but it should still be curated. You usually do
not want to expose every production API endpoint to an LLM client.

---

## 12. Questions to Explore Next

Good next questions:

- How do I turn `GET /items/{id}` into a resource template instead of a resource?
- Should all `POST` routes become tools, or only selected ones?
- How do I exclude routes by OpenAPI tag instead of URL path?
- How do I add authentication headers to `httpx.AsyncClient`?
- How do I rename generated MCP components with `mcp_names`?
- Can I add LLM-specific guidance to generated component descriptions?
- Should the MCP server start the HTTP API, or should they remain separate?
- How would this change for a real API hosted somewhere else?
- When should I use stdio versus Streamable HTTP for MCP?
- How should I secure a Streamable HTTP MCP endpoint?

The deeper lesson: OpenAPI can generate an MCP server quickly, but good MCP
design still means choosing the right surface area for an AI assistant.
