# OpenAPI MCP Tutorial - From Direct Tools to an API-Backed Server

## Table of Contents

1. [What You Are Building](#1-what-you-are-building)
2. [Why OpenAPI Changes the Mental Model](#2-why-openapi-changes-the-mental-model)
3. [How the Pieces Fit Together](#3-how-the-pieces-fit-together)
4. [Project Setup](#4-project-setup)
5. [Walking Through `server.py`](#5-walking-through-serverpy)
6. [How OpenAPI Operations Become MCP Tools](#6-how-openapi-operations-become-mcp-tools)
7. [The Mock HTTP API](#7-the-mock-http-api)
8. [Running and Inspecting the Server](#8-running-and-inspecting-the-server)
9. [What Happens During a Tool Call](#9-what-happens-during-a-tool-call)
10. [Comparing `using-fastmcp` and `openapi-mcp`](#10-comparing-using-fastmcp-and-openapi-mcp)
11. [Common Questions to Ask Next](#11-common-questions-to-ask-next)
12. [Next Experiments](#12-next-experiments)

---

## 1. What You Are Building

This directory contains an MCP server built from an OpenAPI document.

The original `using-fastmcp` example exposes calculator functions directly:

```python
@mcp.tool()
def add(a: float, b: float) -> float:
    return a + b
```

This `openapi-mcp` example exposes the same calculator behavior, but it starts
from an HTTP API description:

```python
mcp = FastMCP.from_openapi(
    openapi_spec=OPENAPI_SPEC,
    client=client,
    name="openapi-calculator",
)
```

That is the core idea:

```
OpenAPI spec + HTTP client
        │
        ▼
FastMCP.from_openapi(...)
        │
        ▼
MCP server with generated tools
```

The calculator API is mocked inside `server.py`, so you do not need to start a
separate web server. This keeps the example focused on the OpenAPI-to-MCP
translation.

---

## 2. Why OpenAPI Changes the Mental Model

With direct FastMCP, you design MCP tools first.

With OpenAPI-backed FastMCP, you usually start from an existing HTTP API:

- The API already has routes like `POST /add`
- The API already has request and response schemas
- The API may already have auth, headers, path parameters, query parameters, and errors
- FastMCP reads the OpenAPI document and creates MCP components from those routes

So the question changes from:

> "What Python functions should I expose as tools?"

to:

> "Which HTTP API operations should become MCP tools, resources, or be hidden?"

For this prototype, every OpenAPI route becomes an MCP tool. That is also
FastMCP's default behavior.

---

## 3. How the Pieces Fit Together

There are three layers in this example:

| Layer | File / Object | Responsibility |
|------|---------------|----------------|
| OpenAPI description | `OPENAPI_SPEC` | Describes the calculator HTTP API |
| HTTP client | `httpx.AsyncClient(...)` | Knows how to call that API |
| MCP server | `FastMCP.from_openapi(...)` | Converts OpenAPI operations into MCP tools |

The complete flow looks like this:

```
MCP client / Inspector
        │
        │ tools/list
        ▼
OpenAPI-generated MCP server
        │
        │ exposes tools from operationId values
        ▼
Tool list: add, subtract, multiply, divide


MCP client / Inspector
        │
        │ tools/call add { "a": 2, "b": 3 }
        ▼
OpenAPI-generated MCP tool
        │
        │ POST /add with JSON body
        ▼
Mock HTTP API
        │
        │ { "result": 5 }
        ▼
MCP response
```

The MCP client never talks to the OpenAPI spec directly. The spec is used at
server startup to generate MCP tools.

---

## 4. Project Setup

Current directory layout:

```text
openapi-mcp/
├── README.md
├── TUTORIAL.md
├── requirements.txt
└── server.py
```

Create and activate a virtual environment:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/openapi-mcp
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt` contains:

```text
fastmcp
```

This is intentional. The OpenAPI integration used here comes from the
standalone `fastmcp` package:

```python
from fastmcp import FastMCP
```

That differs from the original example, which imports from the official MCP SDK:

```python
from mcp.server.fastmcp import FastMCP
```

Both are useful to learn, but they are not exactly the same package path.

---

## 5. Walking Through `server.py`

### Imports

```python
from __future__ import annotations

import json
from urllib.parse import urlparse

import httpx
from fastmcp import FastMCP
```

Important pieces:

- `httpx` is the HTTP client library
- `FastMCP` is the MCP server framework
- `urlparse` and `json` are only used because this example mocks an HTTP API

In a real OpenAPI-backed server, you often would not write `handle_request(...)`
or `calculate(...)`. You would point `httpx.AsyncClient` at a real API instead.

### The OpenAPI Spec

```python
OPENAPI_SPEC = {
    "openapi": "3.1.0",
    "info": {
        "title": "Calculator API",
        "version": "1.0.0",
    },
    "servers": [{"url": "https://calculator.local"}],
    "paths": {
        "/add": {
            "post": {
                "operationId": "add",
                "summary": "Add two numbers.",
                "requestBody": {"$ref": "#/components/requestBodies/CalculationInput"},
                "responses": {"200": {"$ref": "#/components/responses/Calculation"}},
            }
        },
    },
}
```

OpenAPI describes an HTTP API, not an MCP server.

FastMCP reads this document and asks:

- What routes exist?
- What HTTP methods do they use?
- What is each operation called?
- What input schema does each operation expect?
- What description should the generated MCP tool have?

The most important field for MCP tool naming is `operationId`.

For example:

```json
{
  "operationId": "add",
  "summary": "Add two numbers."
}
```

becomes a generated MCP tool named something like:

```text
add
```

### Request Body Schema

The calculator operations all reuse one request body:

```python
"CalculationInput": {
    "required": True,
    "content": {
        "application/json": {
            "schema": {
                "type": "object",
                "properties": {
                    "a": {"type": "number"},
                    "b": {"type": "number"},
                },
                "required": ["a", "b"],
            }
        }
    },
}
```

This is the OpenAPI version of the direct function signature:

```python
def add(a: float, b: float) -> float:
```

The MCP tool arguments are inferred from the JSON schema. The model or MCP
client sees that `a` and `b` are required numbers.

### Response Schema

A successful calculation returns:

```json
{
  "result": 5
}
```

That shape is described in the OpenAPI spec:

```python
"Calculation": {
    "description": "Calculation result.",
    "content": {
        "application/json": {
            "schema": {
                "type": "object",
                "properties": {"result": {"type": "number"}},
                "required": ["result"],
            }
        }
    },
}
```

This schema is useful documentation for clients. The actual response still comes
from the HTTP API.

---

## 6. How OpenAPI Operations Become MCP Tools

The key line is:

```python
mcp = FastMCP.from_openapi(
    openapi_spec=OPENAPI_SPEC,
    client=client,
    name="openapi-calculator",
)
```

`FastMCP.from_openapi(...)` needs two major inputs:

| Argument | Meaning |
|----------|---------|
| `openapi_spec` | The OpenAPI document describing the HTTP API |
| `client` | An `httpx.AsyncClient` used to call the HTTP API |

The generated server uses the OpenAPI spec for tool definitions and the HTTP
client for runtime execution.

By default, FastMCP maps every OpenAPI endpoint to an MCP tool. In a larger API,
you can customize this with route maps:

```python
from fastmcp.server.openapi import MCPType, RouteMap

mcp = FastMCP.from_openapi(
    openapi_spec=spec,
    client=client,
    route_maps=[
        RouteMap(pattern=r"^/admin/.*", mcp_type=MCPType.EXCLUDE),
        RouteMap(methods=["GET"], pattern=r".*", mcp_type=MCPType.RESOURCE),
    ],
)
```

That is useful because not every HTTP endpoint is a good MCP tool. Some routes
are too low-level, too dangerous, too noisy, or better represented as resources.

For learning, this calculator keeps the default mapping because all four
operations are simple actions.

---

## 7. The Mock HTTP API

This example does not start a real HTTP server. Instead, it uses:

```python
client = httpx.AsyncClient(
    base_url="https://calculator.local",
    transport=httpx.MockTransport(handle_request),
)
```

`httpx.MockTransport` intercepts outgoing HTTP requests and sends them to a
local Python function:

```python
def handle_request(request: httpx.Request) -> httpx.Response:
    parsed = urlparse(str(request.url))

    try:
        payload = json.loads(request.content)
        a = float(payload["a"])
        b = float(payload["b"])
        result = calculate(parsed.path, a, b)
    except (KeyError, IndexError, ValueError) as exc:
        return httpx.Response(status_code=400, json={"error": str(exc)})

    return httpx.Response(status_code=200, content=json.dumps({"result": result}))
```

This gives you the same shape as a real API call:

```text
POST https://calculator.local/add
Content-Type: application/json

{ "a": 2, "b": 3 }
```

but without network setup.

The calculator logic is plain Python:

```python
def calculate(path: str, a: float, b: float) -> float:
    if path == "/add":
        return a + b
    if path == "/subtract":
        return a - b
    if path == "/multiply":
        return a * b
    if path == "/divide":
        if b == 0:
            raise ValueError("Cannot divide by zero.")
        return a / b
    raise ValueError(f"Unknown calculator operation: {path}")
```

In a real project, this function would probably live in your web API service,
not inside the MCP server.

---

## 8. Running and Inspecting the Server

### Run the server directly

```bash
python server.py
```

Like the first example, this starts a stdio MCP server. It waits for JSON-RPC
messages on stdin and writes responses to stdout.

Running it directly is useful as a smoke test, but it will appear to hang
because it is waiting for an MCP client.

### Run with MCP Inspector

From `openapi-mcp`:

```bash
npx @modelcontextprotocol/inspector venv/bin/python server.py
```

The inspector should show generated tools for:

- `add`
- `subtract`
- `multiply`
- `divide`

Try calling:

```json
{
  "a": 10,
  "b": 5
}
```

Expected results:

| Tool | Result |
|------|--------|
| `add` | `{ "result": 15 }` |
| `subtract` | `{ "result": 5 }` |
| `multiply` | `{ "result": 50 }` |
| `divide` | `{ "result": 2 }` |

Try `divide` with `b = 0` to see how an API error travels back through the MCP
tool call.

---

## 9. What Happens During a Tool Call

Imagine the inspector calls:

```json
{
  "name": "add",
  "arguments": {
    "a": 2,
    "b": 3
  }
}
```

The generated MCP server does roughly this:

1. Finds the OpenAPI operation with `operationId: "add"`
2. Validates or shapes the arguments using the OpenAPI request schema
3. Builds an HTTP request:

```text
POST /add
Content-Type: application/json

{ "a": 2, "b": 3 }
```

4. Sends that request through the configured `httpx.AsyncClient`
5. Receives:

```json
{
  "result": 5
}
```

6. Returns the HTTP response content to the MCP client

So OpenAPI-backed MCP is a bridge:

```text
MCP tool call -> HTTP API request -> HTTP API response -> MCP tool result
```

---

## 10. Comparing `using-fastmcp` and `openapi-mcp`

| Question | `using-fastmcp` | `openapi-mcp` |
|----------|-----------------|---------------|
| Where do tools come from? | Python functions decorated with `@mcp.tool()` | OpenAPI operations |
| What defines input schema? | Python type hints | OpenAPI JSON Schema |
| What defines tool descriptions? | Python docstrings | OpenAPI `summary` / `description` |
| What runs when a tool is called? | Your Python function | An HTTP request through `httpx` |
| Best for | Purpose-built MCP servers | Wrapping existing HTTP APIs |
| Main risk | You design too many custom tools manually | You expose too much of an API too mechanically |

The direct FastMCP style is often better when you are designing tools
specifically for an AI assistant.

The OpenAPI style is powerful when you already have an API and want to quickly
make it available through MCP.

For serious production use, do not blindly expose every API route. Curate the
surface area.

---

## 11. Common Questions to Ask Next

As you explore, good follow-up questions become more specific. Here are some
strong ones:

- How does FastMCP decide the generated MCP tool name?
- Should `GET` routes become MCP resources instead of tools?
- How do I hide dangerous routes like `DELETE /users/{id}`?
- How do I add authentication headers to the HTTP client?
- How are path parameters like `/users/{user_id}` represented in MCP tool inputs?
- How do query parameters differ from JSON request bodies?
- How do OpenAPI tags map to MCP tags or metadata?
- Can I rename generated tools to make them clearer for an LLM?
- Can I customize generated tool descriptions?
- When should I stop using auto-generated tools and write curated MCP tools manually?

These questions are the real work of OpenAPI-backed MCP design.

---

## 12. Next Experiments

### Experiment 1: Add a `power` Operation

Add this route to `OPENAPI_SPEC`:

```python
"/power": {
    "post": {
        "operationId": "power",
        "summary": "Raise a to the power of b.",
        "requestBody": {"$ref": "#/components/requestBodies/CalculationInput"},
        "responses": {"200": {"$ref": "#/components/responses/Calculation"}},
    }
}
```

Then update `calculate(...)`:

```python
if path == "/power":
    return a**b
```

Restart the inspector and check whether a new `power` tool appears.

### Experiment 2: Rename a Generated Tool

Try:

```python
mcp = FastMCP.from_openapi(
    openapi_spec=OPENAPI_SPEC,
    client=client,
    name="openapi-calculator",
    mcp_names={
        "subtract": "minus",
    },
)
```

Then inspect whether the generated tool name changes.

### Experiment 3: Exclude One Route

Try excluding division:

```python
from fastmcp.server.openapi import MCPType, RouteMap

mcp = FastMCP.from_openapi(
    openapi_spec=OPENAPI_SPEC,
    client=client,
    name="openapi-calculator",
    route_maps=[
        RouteMap(pattern=r"^/divide$", mcp_type=MCPType.EXCLUDE),
    ],
)
```

Restart the server and check whether `divide` disappears from the tool list.

### Experiment 4: Replace the Mock API with a Real API

Instead of:

```python
client = httpx.AsyncClient(
    base_url="https://calculator.local",
    transport=httpx.MockTransport(handle_request),
)
```

you would use:

```python
client = httpx.AsyncClient(base_url="https://your-api.example.com")
```

Then load the OpenAPI spec from a file or URL:

```python
import json
from pathlib import Path

OPENAPI_SPEC = json.loads(Path("openapi.json").read_text())
```

At that point, your MCP server becomes a real bridge to your HTTP API.

---

## Key Takeaway

Direct FastMCP teaches you how MCP tools work.

OpenAPI-backed FastMCP teaches you how to turn an existing HTTP API into an MCP
server.

The skill is not just converting everything. The skill is deciding what should
be exposed, how it should be named, how safe it is, and whether the generated
tool is actually useful for an AI assistant.
