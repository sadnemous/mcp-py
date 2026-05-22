# AWS-Style OpenAPI MCP Tutorial

## Table of Contents

1. [What You Are Building](#1-what-you-are-building)
2. [How It Works](#2-how-it-works)
3. [Configuration](#3-configuration)
4. [OpenAPI Loading](#4-openapi-loading)
5. [Route Mapping](#5-route-mapping)
6. [Tag Filtering](#6-tag-filtering)
7. [Authentication](#7-authentication)
8. [Run the Demo](#8-run-the-demo)
9. [Wrap Another API](#9-wrap-another-api)
10. [Test with MCP Inspector](#10-test-with-mcp-inspector)
11. [VS Code Setup](#11-vs-code-setup)
12. [Where This Differs from AWS Labs](#12-where-this-differs-from-aws-labs)

---

## 1. What You Are Building

This project turns an OpenAPI document into an MCP server. The same pattern is
used by the AWS Labs OpenAPI MCP Server: the OpenAPI spec is the source of
truth, and FastMCP generates MCP components from it.

The bundled calculator API exposes:

```text
GET  /health
GET  /operations
POST /add
POST /subtract
POST /multiply
POST /divide
GET  /admin/stats
```

FastAPI publishes the spec at:

```text
http://127.0.0.1:8000/openapi.json
```

`server.py` reads that spec and creates MCP tools/resources. The calculator
operation IDs become the generated MCP tool names:

| HTTP operation | MCP name |
|----------------|----------|
| `POST /add` | `jog` |
| `POST /subtract` | `biyog` |
| `POST /multiply` | `customoperation` |
| `POST /divide` | `bhag` |

The same `server.py` can also point at a remote or local OpenAPI spec for a
different API.

---

## 2. How It Works

There are two runtime roles:

```text
Real HTTP API
  api_server.py or an external service
  exposes an OpenAPI document

MCP server
  server.py
  loads the OpenAPI document
  creates a FastMCP server with FastMCP.from_openapi(...)
```

When an MCP client calls a generated tool, FastMCP makes an HTTP request to the
real API through an `httpx.AsyncClient`.

```text
MCP client
  -> tool call: jog { "a": 2, "b": 3 }
  -> generated MCP tool
  -> POST http://127.0.0.1:8000/add
  -> { "result": 5 }
```

The important design idea is that MCP is not replacing your API. It is a bridge
that exposes a curated OpenAPI surface to AI clients.

---

## 3. Configuration

`server.py` accepts both command-line flags and environment variables. This is
the same operational style as the AWS Labs server and makes the file easy to
run from desktop MCP clients.

Common options:

| CLI flag | Environment variable | Purpose |
|----------|----------------------|---------|
| `--api-name` | `API_NAME` | MCP server name |
| `--api-url` | `API_BASE_URL` | Base URL used for generated API calls |
| `--spec-url` | `API_SPEC_URL` | Remote OpenAPI spec |
| `--spec-path` | `API_SPEC_PATH` | Local OpenAPI spec |
| `--include-tags` | `INCLUDE_TAGS` | Only expose matching tags |
| `--exclude-tags` | `EXCLUDE_TAGS` | Hide matching tags |
| `--transport` | `MCP_TRANSPORT` | `stdio` or `http` |
| `--host` | `MCP_HOST` | Streamable HTTP host |
| `--port` | `MCP_PORT` | Streamable HTTP port |

Defaults target the local calculator API:

```text
API_NAME=openapi-calculator
API_BASE_URL=http://127.0.0.1:8000
API_SPEC_URL=http://127.0.0.1:8000/openapi.json
EXCLUDE_TAGS=admin
MCP_TRANSPORT=stdio
```

`CALCULATOR_API_BASE_URL` is still accepted as a backward-compatible alias for
the demo API URL.

---

## 4. OpenAPI Loading

Use a remote JSON spec:

```bash
python server.py \
  --api-name petstore \
  --api-url https://petstore3.swagger.io/api/v3 \
  --spec-url https://petstore3.swagger.io/api/v3/openapi.json
```

Use a local JSON or YAML spec:

```bash
python server.py \
  --api-name myapi \
  --api-url https://api.example.com \
  --spec-path ./openapi.yaml
```

YAML support comes from `pyyaml`, which is included in `requirements.txt`.

If neither a readable local file nor a reachable URL exists, the server exits
with a message explaining which spec it tried to load.

---

## 5. Route Mapping

FastMCP can map OpenAPI routes to tools, resources, or exclusions. This example
uses a curated mapping:

```python
route_maps = [RouteMap(pattern=r"^/admin/.*", mcp_type=MCPType.EXCLUDE)]

for path in get_queryless_get_paths(spec):
    route_maps.append(
        RouteMap(methods=["GET"], pattern=regex_for_openapi_path(path), mcp_type=MCPType.RESOURCE)
    )
```

The behavior is:

| Route shape | MCP mapping |
|-------------|-------------|
| `/admin/*` | Excluded |
| `GET` without query parameters | Resource |
| `GET` with query parameters | Tool |
| `POST`, `PUT`, `PATCH`, `DELETE` | Tool |

The query-parameter rule matters. Endpoints such as
`GET /products?category=books&limit=10` are often searches or filters. Exposing
them as tools gives the model a clearer input schema than a static resource.

For the calculator demo:

| HTTP route | MCP mapping |
|------------|-------------|
| `GET /health` | Resource |
| `GET /operations` | Resource |
| `POST /add` | Tool named `jog` |
| `POST /subtract` | Tool named `biyog` |
| `POST /multiply` | Tool named `customoperation` |
| `POST /divide` | Tool named `bhag` |
| `GET /admin/stats` | Excluded |

---

## 6. Tag Filtering

OpenAPI tags are a good way to curate the MCP surface area.

Expose only selected tags:

```bash
INCLUDE_TAGS=calculator python server.py
```

Hide selected tags:

```bash
EXCLUDE_TAGS=admin,internal python server.py
```

Filtering happens before FastMCP creates tools and resources. Removed
operations are not visible to the MCP client.

The default exclude tag is `admin`, matching the bundled API's internal
`GET /admin/stats` endpoint.

---

## 7. Authentication

Authentication is configured on the `httpx.AsyncClient` used by generated MCP
operations.

Basic auth:

```bash
python server.py \
  --api-url https://api.example.com \
  --spec-url https://api.example.com/openapi.json \
  --auth-type basic \
  --auth-username "$AUTH_USERNAME" \
  --auth-password "$AUTH_PASSWORD"
```

Bearer token:

```bash
python server.py \
  --api-url https://api.example.com \
  --spec-url https://api.example.com/openapi.json \
  --auth-type bearer \
  --auth-token "$AUTH_TOKEN"
```

API key in a header:

```bash
python server.py \
  --api-url https://api.example.com \
  --spec-url https://api.example.com/openapi.json \
  --auth-type api_key \
  --auth-api-key "$AUTH_API_KEY" \
  --auth-api-key-name X-API-Key \
  --auth-api-key-in header
```

`--auth-api-key-in` can be `header`, `query`, or `cookie`.

---

## 8. Run the Demo

Install dependencies:

```bash
cd /Users/soumen-macmini/work/ai/mcp-py/aws-openapi-mcp
python3.14 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Terminal 1: start the HTTP API.

```bash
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

Terminal 2: start the MCP server with stdio.

```bash
python server.py
```

For Streamable HTTP:

```bash
MCP_TRANSPORT=http MCP_HOST=127.0.0.1 MCP_PORT=9000 python server.py
```

The MCP endpoint is:

```text
http://127.0.0.1:9000/mcp
```

---

## 9. Wrap Another API

The calculator API is only a convenient default. For a custom API:

```bash
python server.py \
  --api-name myapi \
  --api-url https://api.example.com \
  --spec-url https://api.example.com/openapi.json \
  --exclude-tags admin,internal
```

With environment variables:

```bash
export API_NAME=myapi
export API_BASE_URL=https://api.example.com
export API_SPEC_URL=https://api.example.com/openapi.json
export EXCLUDE_TAGS=admin,internal
python server.py
```

Use `--spec-path` or `API_SPEC_PATH` when the spec is checked into your repo or
generated locally.

---

## 10. Test with MCP Inspector

Keep the HTTP API running, then run:

```bash
npx @modelcontextprotocol/inspector venv/bin/python server.py
```

Expected calculator tools:

- `jog`
- `biyog`
- `customoperation`
- `bhag`

Expected resources:

- `get_health`
- `list_operations`

Excluded operation:

- `get_admin_stats`

Try calling `jog` with:

```json
{
  "a": 2,
  "b": 3
}
```

---

## 11. VS Code Setup

For stdio, start the demo API first:

```bash
uvicorn api_server:app --port 8000
```

Then configure the MCP server:

```json
{
  "servers": {
    "aws-openapi-calculator": {
      "type": "stdio",
      "command": "/Users/soumen-macmini/work/ai/mcp-py/aws-openapi-mcp/venv/bin/python",
      "args": [
        "/Users/soumen-macmini/work/ai/mcp-py/aws-openapi-mcp/server.py"
      ],
      "env": {
        "API_NAME": "openapi-calculator",
        "API_BASE_URL": "http://127.0.0.1:8000",
        "API_SPEC_URL": "http://127.0.0.1:8000/openapi.json",
        "EXCLUDE_TAGS": "admin"
      }
    }
  }
}
```

For Streamable HTTP, start both the API and MCP server yourself:

```bash
MCP_TRANSPORT=http MCP_PORT=9000 python server.py
```

Then configure:

```json
{
  "servers": {
    "aws-openapi-calculator-http": {
      "type": "http",
      "url": "http://127.0.0.1:9000/mcp"
    }
  }
}
```

---

## 12. Where This Differs from AWS Labs

The AWS Labs OpenAPI MCP Server is a packaged production-oriented server with
more operational features. This folder is a learning-sized version that keeps
the core workflow easy to read.

Included here:

- Dynamic OpenAPI-to-MCP generation.
- Route mapping for resources, tools, and excluded admin paths.
- Tag filtering.
- JSON/YAML spec loading.
- Basic, bearer, and API key auth.
- stdio and Streamable HTTP transports.

Not included here:

- PyPI packaging.
- Prometheus metrics.
- Docker deployment assets.
- Cognito authentication.
- Multi-spec composition.
- Full AWS resilience and observability helpers.

That tradeoff keeps the example small enough to inspect while still matching
the practical AWS-style workflow: point at an OpenAPI spec, curate the exposed
surface, and let MCP clients use the resulting tools and resources.
